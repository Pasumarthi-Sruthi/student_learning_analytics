from decimal import Decimal

from apps.courses.models import LearningMaterial
from .models import LearningRecommendation


def sync_recommendations_for_attempt(attempt) -> list[LearningRecommendation]:
    """
    Evaluate topic-wise accuracy for a graded attempt:
    - Score < 50% in any topic creates/updates OPEN recommendation linked to real course material.
    - Score >= 50% automatically resolves prior OPEN recommendations for that topic.
    """
    topic_totals = {}
    answers = attempt.answers.select_related("question__topic")
    for ans in answers:
        topic = ans.question.topic
        entry = topic_totals.setdefault(
            topic.id,
            {"topic": topic, "correct": 0, "total": 0},
        )
        entry["total"] += 1
        if ans.is_correct:
            entry["correct"] += 1

    touched = []
    for entry in topic_totals.values():
        topic = entry["topic"]
        total = entry["total"]
        if total == 0:
            continue
        pct = round((Decimal(entry["correct"]) / Decimal(total)) * Decimal("100.00"), 2)

        if pct < Decimal("50.00"):
            priority = (
                LearningRecommendation.Priority.HIGH
                if pct < Decimal("30.00")
                else LearningRecommendation.Priority.MEDIUM
            )
            material = (
                LearningMaterial.objects.filter(course=attempt.assessment.course, topic=topic)
                .order_by("-created_at")
                .first()
                or LearningMaterial.objects.filter(course=attempt.assessment.course)
                .order_by("-created_at")
                .first()
            )
            reason = (
                f"Scored {pct}% ({entry['correct']}/{total}) on '{topic.name}' "
                f"in '{attempt.assessment.title}' (below the 50% mastery threshold)."
            )
            if material:
                action_text = (
                    f"Review '{material.title}' in {attempt.assessment.course.code}, summarize core concepts of "
                    f"{topic.name}, then request an EASY practice assessment to confirm mastery."
                )
            else:
                action_text = (
                    f"Revisit the fundamentals of '{topic.name}' in {attempt.assessment.course.code}, "
                    f"practice core definitions and edge cases, then request an EASY practice test."
                )

            existing = LearningRecommendation.objects.filter(
                student=attempt.student,
                topic=topic,
                status=LearningRecommendation.Status.OPEN,
            ).first()
            if existing:
                existing.source_attempt = attempt
                existing.material = material
                existing.topic_score_percentage = pct
                existing.reason = reason
                existing.action_text = action_text
                existing.priority = priority
                existing.save()
                touched.append(existing)
            else:
                rec = LearningRecommendation.objects.create(
                    student=attempt.student,
                    course=attempt.assessment.course,
                    topic=topic,
                    source_attempt=attempt,
                    material=material,
                    topic_score_percentage=pct,
                    reason=reason,
                    action_text=action_text,
                    priority=priority,
                    status=LearningRecommendation.Status.OPEN,
                )
                touched.append(rec)
        else:
            LearningRecommendation.objects.filter(
                student=attempt.student,
                topic=topic,
                status=LearningRecommendation.Status.OPEN,
            ).update(status=LearningRecommendation.Status.RESOLVED)

    return touched
