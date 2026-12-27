import logging
import time
from decimal import Decimal

from django.db import transaction
from pydantic import ValidationError

from apps.assessments.models import Assessment, AssessmentRequest, Question
from apps.courses.models import LearningMaterial
from .models import AIGenerationLog
from .prompts import build_mcq_prompt
from .providers import LLMProviderError, extract_json_payload, get_llm_provider
from .schemas import GeneratedMCQBatch

logger = logging.getLogger(__name__)


def collect_material_context(course, topic, max_chars: int = 7000) -> str:
    """Prefer topic-specific uploaded material text, then fall back to course-level materials."""
    topic_materials = list(
        LearningMaterial.objects.filter(course=course, topic=topic)
        .exclude(extracted_text="")
        .order_by("-created_at")[:5]
    )
    materials = topic_materials or list(
        LearningMaterial.objects.filter(course=course)
        .exclude(extracted_text="")
        .order_by("-created_at")[:3]
    )

    chunks = []
    remaining = max_chars
    for mat in materials:
        if remaining <= 100:
            break
        header = f"--- Source: {mat.title} ---\n"
        body = (mat.extracted_text or "").strip()[: remaining - len(header)]
        if body:
            chunks.append(header + body)
            remaining -= len(header) + len(body) + 2
    return "\n\n".join(chunks)


def generate_questions_for_assessment(
    *,
    assessment: Assessment,
    topic,
    difficulty: str,
    question_count: int,
    triggered_by,
    source_request: AssessmentRequest | None = None,
    extra_notes: str = "",
) -> tuple[list[Question], AIGenerationLog]:
    """
    Calls configured LLM provider with retry-once semantics, validates JSON strictly,
    saves DRAFT questions (requiring instructor approval before publication), and logs execution.
    """
    provider = get_llm_provider()
    material_text = collect_material_context(assessment.course, topic)
    system_instruction, user_prompt = build_mcq_prompt(
        course_title=assessment.course.title,
        course_code=assessment.course.code,
        topic_name=topic.name,
        topic_description=topic.description,
        difficulty=difficulty,
        question_count=question_count,
        material_text=material_text,
        extra_notes=extra_notes,
    )

    start = time.monotonic()
    raw_text = ""
    last_error = ""
    valid_mcqs = []

    for attempt in range(2):  # Retry once on transient failure / malformed output
        try:
            raw_text = provider.generate_json(system_instruction, user_prompt)
            payload = extract_json_payload(raw_text)
            batch = GeneratedMCQBatch.model_validate(payload)
            valid_mcqs = [q for q in batch.questions if q.has_distinct_options()]
            if not valid_mcqs:
                raise LLMProviderError("No valid MCQs with 4 distinct options were produced.")
            last_error = ""
            break
        except (LLMProviderError, ValidationError, ValueError) as exc:
            last_error = str(exc)
            logger.warning("AI generation attempt %s failed (%s): %s", attempt + 1, provider.provider_name, exc)

    latency_ms = int((time.monotonic() - start) * 1000)

    if last_error:
        log = AIGenerationLog.objects.create(
            assessment=assessment,
            request=source_request,
            triggered_by=triggered_by,
            provider=provider.provider_name,
            model_name=provider.model_name,
            prompt_snapshot=user_prompt[:4000],
            raw_response=raw_text[:4000],
            parsed_count=0,
            status=AIGenerationLog.Status.FAILED,
            error_message=last_error,
            latency_ms=latency_ms,
        )
        raise LLMProviderError(last_error)

    with transaction.atomic():
        created_questions = [
            Question(
                assessment=assessment,
                topic=topic,
                question_text=q.question_text.strip(),
                option_a=q.option_a.strip(),
                option_b=q.option_b.strip(),
                option_c=q.option_c.strip(),
                option_d=q.option_d.strip(),
                correct_option=q.correct_option,
                explanation=q.explanation.strip(),
                difficulty=difficulty,
                marks=Decimal("1.00"),
                source=Question.Source.AI,
                review_status=Question.ReviewStatus.DRAFT,  # MANDATORY: never auto-approved!
            )
            for q in valid_mcqs[:question_count]
        ]
        Question.objects.bulk_create(created_questions)

        if assessment.status == Assessment.Status.DRAFT:
            assessment.status = Assessment.Status.PENDING_REVIEW
            assessment.save(update_fields=["status", "updated_at"])

        if source_request:
            source_request.status = AssessmentRequest.Status.PENDING_REVIEW
            source_request.ai_error = ""
            source_request.save(update_fields=["status", "ai_error", "updated_at"])

        status_flag = (
            AIGenerationLog.Status.SUCCESS
            if len(created_questions) >= question_count
            else AIGenerationLog.Status.PARTIAL
        )
        log = AIGenerationLog.objects.create(
            assessment=assessment,
            request=source_request,
            triggered_by=triggered_by,
            provider=provider.provider_name,
            model_name=provider.model_name,
            prompt_snapshot=user_prompt[:4000],
            raw_response=raw_text[:4000],
            parsed_count=len(created_questions),
            status=status_flag,
            latency_ms=latency_ms,
        )

    return created_questions, log
