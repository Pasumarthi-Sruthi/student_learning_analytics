from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.analytics.recommender import sync_recommendations_for_attempt
from .models import AssessmentAnswer, AssessmentAttempt, Question


class AlreadySubmittedError(Exception):
    def __init__(self, attempt):
        self.attempt = attempt
        super().__init__("This assessment attempt has already been submitted.")


def is_attempt_expired(attempt: AssessmentAttempt, include_grace: bool = False) -> bool:
    now = timezone.now()
    cutoff = attempt.expires_at
    if include_grace:
        cutoff = cutoff + timedelta(seconds=settings.ASSESSMENT_GRACE_SECONDS)
    return now > cutoff


def grade_and_finalize_attempt(
    attempt_id,
    *,
    auto_submitted: bool = False,
    allow_already_submitted: bool = False,
) -> AssessmentAttempt:
    """
    Atomically locks the AssessmentAttempt row (SELECT FOR UPDATE), grades all
    approved questions on the backend, prevents duplicate submissions, and triggers
    personalized <50% topic recommendations.
    """
    with transaction.atomic():
        attempt = (
            AssessmentAttempt.objects.select_for_update()
            .select_related("assessment", "assessment__course", "student")
            .get(id=attempt_id)
        )
        if attempt.status != AssessmentAttempt.Status.IN_PROGRESS:
            if allow_already_submitted:
                return attempt
            raise AlreadySubmittedError(attempt)

        question_ids = [str(qid) for qid in (attempt.question_order or [])]
        questions = {
            str(q.id): q
            for q in Question.objects.filter(
                assessment=attempt.assessment,
                review_status=Question.ReviewStatus.APPROVED,
            )
        }
        ordered_questions = [questions[qid] for qid in question_ids if qid in questions]
        if not ordered_questions:
            ordered_questions = list(questions.values())

        existing_answers = {
            str(ans.question_id): ans
            for ans in AssessmentAnswer.objects.filter(attempt=attempt)
        }

        obtained = Decimal("0.00")
        total = Decimal("0.00")
        to_update = []
        to_create = []

        for q in ordered_questions:
            total += q.marks
            ans = existing_answers.get(str(q.id))
            if ans:
                is_correct = bool(ans.selected_option and ans.selected_option == q.correct_option)
                marks_awarded = q.marks if is_correct else Decimal("0.00")
                ans.is_correct = is_correct
                ans.marks_awarded = marks_awarded
                to_update.append(ans)
            else:
                is_correct = False
                marks_awarded = Decimal("0.00")
                to_create.append(
                    AssessmentAnswer(
                        attempt=attempt,
                        question=q,
                        selected_option=None,
                        is_correct=False,
                        marks_awarded=Decimal("0.00"),
                    )
                )
            obtained += marks_awarded

        if to_update:
            AssessmentAnswer.objects.bulk_update(to_update, ["is_correct", "marks_awarded"])
        if to_create:
            AssessmentAnswer.objects.bulk_create(to_create)

        percentage = round((obtained / total) * Decimal("100.00"), 2) if total > 0 else Decimal("0.00")
        now = timezone.now()

        attempt.obtained_marks = obtained
        attempt.total_marks = total
        attempt.percentage = percentage
        attempt.is_passed = obtained >= attempt.assessment.passing_marks
        attempt.submitted_at = now
        attempt.status = (
            AssessmentAttempt.Status.AUTO_SUBMITTED
            if auto_submitted
            else AssessmentAttempt.Status.SUBMITTED
        )
        attempt.save(
            update_fields=[
                "obtained_marks",
                "total_marks",
                "percentage",
                "is_passed",
                "submitted_at",
                "status",
                "updated_at",
            ]
        )

        # Generate or resolve <50% topic recommendations based on actual graded answers
        sync_recommendations_for_attempt(attempt)

        return attempt


def ensure_not_expired_or_finalize(attempt: AssessmentAttempt) -> AssessmentAttempt:
    """Lazy server-side expiration check when a student fetches/saves an attempt."""
    if attempt.status == AssessmentAttempt.Status.IN_PROGRESS and is_attempt_expired(attempt, include_grace=True):
        return grade_and_finalize_attempt(attempt.id, auto_submitted=True, allow_already_submitted=True)
    return attempt
