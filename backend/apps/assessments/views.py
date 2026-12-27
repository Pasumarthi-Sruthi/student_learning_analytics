import random
from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.ai_engine.generator import generate_questions_for_assessment
from apps.ai_engine.models import AIGenerationLog
from apps.ai_engine.providers import LLMProviderError
from apps.common.permissions import IsInstructor, IsStudent
from apps.courses.models import Enrollment, Topic
from .grading import (
    AlreadySubmittedError,
    ensure_not_expired_or_finalize,
    grade_and_finalize_attempt,
    is_attempt_expired,
)
from .models import (
    Assessment,
    AssessmentAnswer,
    AssessmentAttempt,
    AssessmentRequest,
    Question,
)
from .serializers import (
    AssessmentInstructorSerializer,
    AssessmentRequestSerializer,
    AssessmentStudentListSerializer,
    AttemptSummarySerializer,
    QuestionInstructorSerializer,
    build_active_attempt_payload,
    build_result_detail_payload,
)


def _annotated_assessments(qs):
    return qs.select_related("course", "topic").annotate(
        draft_count=Count("questions", filter=Q(questions__review_status=Question.ReviewStatus.DRAFT), distinct=True),
        approved_count=Count("questions", filter=Q(questions__review_status=Question.ReviewStatus.APPROVED), distinct=True),
        rejected_count=Count("questions", filter=Q(questions__review_status=Question.ReviewStatus.REJECTED), distinct=True),
        attempt_count=Count("attempts", filter=Q(attempts__status__in=["SUBMITTED", "AUTO_SUBMITTED"]), distinct=True),
    )


# ---------------------------------------------------------------------------
# INSTRUCTOR: Requests, Assessments, AI Generation, Review & Publish
# ---------------------------------------------------------------------------

class InstructorRequestViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AssessmentRequestSerializer
    permission_classes = [IsInstructor]
    filterset_fields = ["status", "course", "topic", "difficulty"]
    search_fields = ["student__full_name", "student__email", "topic__name", "course__code"]

    def get_queryset(self):
        return AssessmentRequest.objects.filter(
            course__instructor=self.request.user
        ).select_related("student", "course", "topic", "generated_assessment")

    @action(detail=True, methods=["post"], url_path="generate")
    def generate(self, request, pk=None):
        req_obj = self.get_object()
        if req_obj.status == AssessmentRequest.Status.PUBLISHED:
            return Response({"detail": "This request has already been published."}, status=status.HTTP_400_BAD_REQUEST)

        assessment = getattr(req_obj, "generated_assessment", None)
        if not assessment:
            assessment = Assessment.objects.create(
                course=req_obj.course,
                topic=req_obj.topic,
                created_by=request.user,
                source_request=req_obj,
                title=f"{req_obj.topic.name} ({req_obj.difficulty.title()} Practice)",
                description=f"AI-generated assessment requested by {req_obj.student.full_name}.",
                difficulty=req_obj.difficulty,
                duration_minutes=req_obj.duration_minutes,
                passing_marks=Decimal(str(round(req_obj.question_count * 0.5, 2))),
                status=Assessment.Status.PENDING_REVIEW,
            )

        try:
            questions, log = generate_questions_for_assessment(
                assessment=assessment,
                topic=req_obj.topic,
                difficulty=req_obj.difficulty,
                question_count=req_obj.question_count,
                triggered_by=request.user,
                source_request=req_obj,
                extra_notes=req_obj.notes,
            )
        except LLMProviderError as exc:
            req_obj.status = AssessmentRequest.Status.GENERATION_FAILED
            req_obj.ai_error = str(exc)
            req_obj.save(update_fields=["status", "ai_error", "updated_at"])
            return Response(
                {"detail": f"AI generation failed: {exc}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        return Response(
            {
                "detail": f"Generated {len(questions)} draft question(s) for review.",
                "assessment_id": str(assessment.id),
                "provider": log.provider,
                "model_name": log.model_name,
                "parsed_count": log.parsed_count,
                "request_status": req_obj.status,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, pk=None):
        req_obj = self.get_object()
        reason = str(request.data.get("reason", "")).strip() or "Rejected by instructor."
        req_obj.status = AssessmentRequest.Status.REJECTED
        req_obj.rejection_reason = reason
        req_obj.reviewed_by = request.user
        req_obj.save(update_fields=["status", "rejection_reason", "reviewed_by", "updated_at"])
        return Response(AssessmentRequestSerializer(req_obj).data)


class InstructorAssessmentViewSet(viewsets.ModelViewSet):
    serializer_class = AssessmentInstructorSerializer
    permission_classes = [IsInstructor]
    filterset_fields = ["course", "topic", "status", "difficulty", "release_mode"]
    search_fields = ["title", "description", "course__code", "topic__name"]
    ordering_fields = ["created_at", "published_at", "title", "status"]

    def get_queryset(self):
        return _annotated_assessments(Assessment.objects.filter(course__instructor=self.request.user))

    def perform_create(self, serializer):
        course = serializer.validated_data["course"]
        if course.instructor_id != self.request.user.id:
            raise PermissionDenied("You can only create assessments for your assigned courses.")
        serializer.save(created_by=self.request.user)

    @action(detail=True, methods=["post"], url_path="generate-ai", throttle_classes=[ScopedRateThrottle])
    def generate_ai(self, request, pk=None):
        self.throttle_scope = "ai_generation"
        assessment = self.get_object()
        topic_id = request.data.get("topic") or (str(assessment.topic_id) if assessment.topic_id else None)
        if not topic_id:
            return Response({"detail": "Please select a topic for AI question generation."}, status=status.HTTP_400_BAD_REQUEST)
        topic = get_object_or_404(Topic, id=topic_id, course=assessment.course)

        difficulty = str(request.data.get("difficulty") or assessment.difficulty).upper()
        if difficulty not in ("EASY", "MEDIUM", "HARD"):
            difficulty = assessment.difficulty

        try:
            count = int(request.data.get("question_count", 5))
        except (TypeError, ValueError):
            count = 5
        count = max(1, min(count, 20))
        extra_notes = str(request.data.get("notes", ""))

        try:
            questions, log = generate_questions_for_assessment(
                assessment=assessment,
                topic=topic,
                difficulty=difficulty,
                question_count=count,
                triggered_by=request.user,
                source_request=assessment.source_request,
                extra_notes=extra_notes,
            )
        except LLMProviderError as exc:
            return Response(
                {"detail": f"AI question generation failed: {exc}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        return Response(
            {
                "detail": f"Generated {len(questions)} draft question(s). Review and approve before publishing.",
                "provider": log.provider,
                "model_name": log.model_name,
                "latency_ms": log.latency_ms,
                "questions": QuestionInstructorSerializer(questions, many=True).data,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["get"], url_path="questions")
    def questions(self, request, pk=None):
        assessment = self.get_object()
        qs = assessment.questions.select_related("topic", "reviewed_by").order_by("created_at")
        review_status = request.query_params.get("review_status")
        if review_status:
            qs = qs.filter(review_status=review_status.upper())
        return Response(QuestionInstructorSerializer(qs, many=True).data)

    @action(detail=True, methods=["post"], url_path="bulk-review")
    def bulk_review(self, request, pk=None):
        assessment = self.get_object()
        action_type = str(request.data.get("action", "")).upper()
        if action_type not in ("APPROVE", "REJECT"):
            return Response({"detail": "action must be 'APPROVE' or 'REJECT'."}, status=status.HTTP_400_BAD_REQUEST)
        question_ids = request.data.get("question_ids")
        qs = assessment.questions.all()
        if question_ids:
            qs = qs.filter(id__in=question_ids)
        else:
            qs = qs.filter(review_status=Question.ReviewStatus.DRAFT)

        new_status = (
            Question.ReviewStatus.APPROVED if action_type == "APPROVE" else Question.ReviewStatus.REJECTED
        )
        updated = qs.update(
            review_status=new_status,
            reviewed_by=request.user,
            reviewed_at=timezone.now(),
        )
        assessment.recalculate_total_marks()
        return Response(
            {
                "detail": f"{updated} question(s) marked as {new_status}.",
                "total_marks": float(assessment.total_marks),
            }
        )

    @action(detail=True, methods=["post"], url_path="publish")
    def publish(self, request, pk=None):
        assessment = self.get_object()
        draft_count = assessment.questions.filter(review_status=Question.ReviewStatus.DRAFT).count()
        approved_count = assessment.questions.filter(review_status=Question.ReviewStatus.APPROVED).count()

        if approved_count == 0:
            return Response(
                {"detail": "Cannot publish: at least 1 question must be APPROVED by the instructor."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if draft_count > 0:
            return Response(
                {
                    "detail": f"Cannot publish: {draft_count} draft question(s) still await instructor review (approve or reject them first)."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        assessment.recalculate_total_marks(save=False)
        passing = request.data.get("passing_marks")
        if passing is not None:
            try:
                p_dec = Decimal(str(passing))
                if p_dec < 0 or p_dec > assessment.total_marks:
                    return Response(
                        {"detail": f"Passing marks must be between 0 and {assessment.total_marks}."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                assessment.passing_marks = p_dec
            except Exception:
                return Response({"detail": "Invalid passing_marks value."}, status=status.HTTP_400_BAD_REQUEST)

        duration = request.data.get("duration_minutes")
        if duration is not None:
            try:
                assessment.duration_minutes = max(1, min(int(duration), 240))
            except (TypeError, ValueError):
                return Response({"detail": "Invalid duration_minutes value."}, status=status.HTTP_400_BAD_REQUEST)

        release_mode = request.data.get("release_mode")
        if release_mode in (Assessment.ReleaseMode.IMMEDIATE, Assessment.ReleaseMode.MANUAL):
            assessment.release_mode = release_mode

        assessment.status = Assessment.Status.PUBLISHED
        assessment.published_at = timezone.now()
        assessment.save()

        if assessment.source_request:
            assessment.source_request.status = AssessmentRequest.Status.PUBLISHED
            assessment.source_request.reviewed_by = request.user
            assessment.source_request.save(update_fields=["status", "reviewed_by", "updated_at"])

        return Response(
            {
                "detail": "Assessment published successfully and is now visible to enrolled students.",
                "assessment": AssessmentInstructorSerializer(_annotated_assessments(Assessment.objects.filter(id=assessment.id)).first()).data,
            }
        )

    @action(detail=True, methods=["post"], url_path="release-results")
    def release_results(self, request, pk=None):
        assessment = self.get_object()
        released = bool(request.data.get("released", True))
        assessment.results_released = released
        assessment.save(update_fields=["results_released", "updated_at"])
        msg = "Results and answer explanations released to students." if released else "Results hidden from students."
        return Response({"detail": msg, "results_released": assessment.results_released})

    @action(detail=True, methods=["get"], url_path="attempts")
    def attempts(self, request, pk=None):
        assessment = self.get_object()
        qs = assessment.attempts.select_related("student").order_by("-submitted_at", "-started_at")
        data = [
            {
                "id": str(a.id),
                "student_id": str(a.student_id),
                "student_name": a.student.full_name,
                "student_email": a.student.email,
                "roll_number": a.student.roll_number,
                "status": a.status,
                "started_at": a.started_at,
                "submitted_at": a.submitted_at,
                "obtained_marks": float(a.obtained_marks) if a.obtained_marks is not None else None,
                "total_marks": float(a.total_marks) if a.total_marks is not None else None,
                "percentage": float(a.percentage) if a.percentage is not None else None,
                "is_passed": a.is_passed,
            }
            for a in qs
        ]
        return Response(data)


class InstructorQuestionViewSet(viewsets.ModelViewSet):
    serializer_class = QuestionInstructorSerializer
    permission_classes = [IsInstructor]

    def get_queryset(self):
        return Question.objects.filter(
            assessment__course__instructor=self.request.user
        ).select_related("assessment", "topic", "reviewed_by")

    def perform_create(self, serializer):
        assessment = serializer.validated_data["assessment"]
        if assessment.course.instructor_id != self.request.user.id:
            raise PermissionDenied("You can only add questions to your own course assessments.")
        # Manual instructor-authored questions default to APPROVED unless specified
        review_status = serializer.validated_data.get("review_status", Question.ReviewStatus.APPROVED)
        source = serializer.validated_data.get("source", Question.Source.MANUAL)
        q = serializer.save(
            source=source,
            review_status=review_status,
            reviewed_by=self.request.user if review_status == Question.ReviewStatus.APPROVED else None,
            reviewed_at=timezone.now() if review_status == Question.ReviewStatus.APPROVED else None,
        )
        q.assessment.recalculate_total_marks()

    def perform_update(self, serializer):
        instance = serializer.save(edited_by_instructor=True)
        instance.assessment.recalculate_total_marks()

    def perform_destroy(self, instance):
        assessment = instance.assessment
        instance.delete()
        assessment.recalculate_total_marks()

    @action(detail=True, methods=["post"], url_path="review")
    def review(self, request, pk=None):
        question = self.get_object()
        action_type = str(request.data.get("action", "")).upper()
        if action_type not in ("APPROVE", "REJECT", "DRAFT"):
            return Response(
                {"detail": "action must be 'APPROVE', 'REJECT', or 'DRAFT'."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        status_map = {
            "APPROVE": Question.ReviewStatus.APPROVED,
            "REJECT": Question.ReviewStatus.REJECTED,
            "DRAFT": Question.ReviewStatus.DRAFT,
        }
        question.review_status = status_map[action_type]
        question.reviewed_by = request.user
        question.reviewed_at = timezone.now()
        question.save(update_fields=["review_status", "reviewed_by", "reviewed_at", "updated_at"])
        question.assessment.recalculate_total_marks()
        return Response(QuestionInstructorSerializer(question).data)


# ---------------------------------------------------------------------------
# STUDENT: Request Assessment, Take Exam (Timer + Autosave), Submit & Results
# ---------------------------------------------------------------------------

class StudentRequestViewSet(viewsets.ModelViewSet):
    serializer_class = AssessmentRequestSerializer
    permission_classes = [IsStudent]
    http_method_names = ["get", "post", "head", "options"]
    filterset_fields = ["status", "course", "topic", "difficulty"]

    def get_queryset(self):
        return AssessmentRequest.objects.filter(
            student=self.request.user
        ).select_related("student", "course", "topic", "generated_assessment")

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req_obj = serializer.save(
            student=request.user,
            status=AssessmentRequest.Status.PENDING_AI,
        )

        # Immediately generate AI draft questions into instructor review queue
        assessment = Assessment.objects.create(
            course=req_obj.course,
            topic=req_obj.topic,
            created_by=req_obj.course.instructor,
            source_request=req_obj,
            title=f"{req_obj.topic.name} ({req_obj.difficulty.title()} Test)",
            description=f"Requested by {request.user.full_name} — awaiting instructor review before publication.",
            difficulty=req_obj.difficulty,
            duration_minutes=req_obj.duration_minutes,
            passing_marks=Decimal(str(round(req_obj.question_count * 0.5, 2))),
            status=Assessment.Status.PENDING_REVIEW,
        )

        ai_warning = None
        try:
            generate_questions_for_assessment(
                assessment=assessment,
                topic=req_obj.topic,
                difficulty=req_obj.difficulty,
                question_count=req_obj.question_count,
                triggered_by=request.user,
                source_request=req_obj,
                extra_notes=req_obj.notes,
            )
            req_obj.refresh_from_db()
        except LLMProviderError as exc:
            req_obj.status = AssessmentRequest.Status.GENERATION_FAILED
            req_obj.ai_error = str(exc)
            req_obj.save(update_fields=["status", "ai_error", "updated_at"])
            ai_warning = (
                "Your request was saved, but AI draft generation encountered an issue. "
                "Your instructor has been notified and can retry generation."
            )

        data = self.get_serializer(req_obj).data
        if ai_warning:
            data["warning"] = ai_warning
        return Response(data, status=status.HTTP_201_CREATED)


class StudentAssessmentListView(viewsets.ReadOnlyModelViewSet):
    serializer_class = AssessmentStudentListSerializer
    permission_classes = [IsStudent]
    filterset_fields = ["course", "topic", "difficulty"]
    search_fields = ["title", "description", "course__code", "topic__name"]

    def get_queryset(self):
        enrolled_course_ids = Enrollment.objects.filter(
            student=self.request.user, status=Enrollment.Status.ACTIVE
        ).values_list("course_id", flat=True)

        return (
            Assessment.objects.filter(
                course_id__in=enrolled_course_ids,
                status=Assessment.Status.PUBLISHED,
            )
            .select_related("course", "topic")
            .annotate(
                question_count=Count(
                    "questions",
                    filter=Q(questions__review_status=Question.ReviewStatus.APPROVED),
                    distinct=True,
                )
            )
        )

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        attempts = AssessmentAttempt.objects.filter(student=self.request.user).select_related("assessment")
        ctx["attempt_map"] = {a.assessment_id: a for a in attempts}
        return ctx

    @action(detail=True, methods=["post"], url_path="start")
    def start(self, request, pk=None):
        assessment = self.get_object()
        approved_ids = list(
            assessment.questions.filter(review_status=Question.ReviewStatus.APPROVED).values_list("id", flat=True)
        )
        if not approved_ids:
            return Response(
                {"detail": "This assessment currently has no approved questions."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            with transaction.atomic():
                existing = AssessmentAttempt.objects.filter(
                    assessment=assessment, student=request.user
                ).first()
                if existing:
                    existing = ensure_not_expired_or_finalize(existing)
                    if existing.status != AssessmentAttempt.Status.IN_PROGRESS:
                        return Response(
                            {
                                "detail": "You have already completed this assessment. Duplicate attempts are not allowed.",
                                "attempt_id": str(existing.id),
                                "status": existing.status,
                            },
                            status=status.HTTP_409_CONFLICT,
                        )
                    return Response(build_active_attempt_payload(existing), status=status.HTTP_200_OK)

                order = [str(qid) for qid in approved_ids]
                if assessment.shuffle_questions:
                    random.shuffle(order)

                now = timezone.now()
                attempt = AssessmentAttempt.objects.create(
                    assessment=assessment,
                    student=request.user,
                    status=AssessmentAttempt.Status.IN_PROGRESS,
                    question_order=order,
                    started_at=now,
                    expires_at=now + timedelta(minutes=assessment.duration_minutes),
                )
        except IntegrityError:
            existing = AssessmentAttempt.objects.get(assessment=assessment, student=request.user)
            if existing.status != AssessmentAttempt.Status.IN_PROGRESS:
                return Response(
                    {"detail": "You have already completed this assessment."},
                    status=status.HTTP_409_CONFLICT,
                )
            return Response(build_active_attempt_payload(existing), status=status.HTTP_200_OK)

        return Response(build_active_attempt_payload(attempt), status=status.HTTP_201_CREATED)


class StudentAttemptDetailView(APIView):
    permission_classes = [IsStudent]

    def get(self, request, attempt_id):
        attempt = get_object_or_404(
            AssessmentAttempt.objects.select_related("assessment", "assessment__course"),
            id=attempt_id,
            student=request.user,
        )
        attempt = ensure_not_expired_or_finalize(attempt)
        if attempt.status != AssessmentAttempt.Status.IN_PROGRESS:
            return Response(
                {
                    "status": attempt.status,
                    "expired_or_submitted": True,
                    "attempt_id": str(attempt.id),
                    "detail": "This attempt has already been submitted or expired.",
                },
                status=status.HTTP_200_OK,
            )
        return Response(build_active_attempt_payload(attempt))


class StudentSaveAnswersView(APIView):
    permission_classes = [IsStudent]

    def patch(self, request, attempt_id):
        attempt = get_object_or_404(
            AssessmentAttempt.objects.select_related("assessment"),
            id=attempt_id,
            student=request.user,
        )
        attempt = ensure_not_expired_or_finalize(attempt)
        if attempt.status != AssessmentAttempt.Status.IN_PROGRESS:
            return Response(
                {"detail": "Cannot save answers: assessment has been submitted or time expired.", "status": attempt.status},
                status=status.HTTP_409_CONFLICT,
            )

        answers_payload = request.data.get("answers")
        if isinstance(answers_payload, dict):
            pairs = list(answers_payload.items())
        elif "question_id" in request.data:
            pairs = [(request.data["question_id"], request.data.get("selected_option"))]
        else:
            return Response(
                {"detail": "Provide 'answers' mapping or 'question_id' and 'selected_option'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        allowed_qids = {str(qid) for qid in attempt.question_order}
        saved_count = 0
        for qid, opt in pairs:
            if str(qid) not in allowed_qids:
                continue
            normalized_opt = str(opt).strip().upper() if opt else None
            if normalized_opt not in (None, "A", "B", "C", "D"):
                continue
            AssessmentAnswer.objects.update_or_create(
                attempt=attempt,
                question_id=qid,
                defaults={"selected_option": normalized_opt},
            )
            saved_count += 1

        return Response(
            {
                "saved_count": saved_count,
                "server_time": timezone.now().isoformat(),
                "expires_at": attempt.expires_at.isoformat(),
            }
        )


class StudentSubmitAttemptView(APIView):
    permission_classes = [IsStudent]

    def post(self, request, attempt_id):
        attempt = get_object_or_404(
            AssessmentAttempt.objects.select_related("assessment", "assessment__course"),
            id=attempt_id,
            student=request.user,
        )
        expired = is_attempt_expired(attempt, include_grace=True)

        # Save any final answer payload if within grace period and still in progress
        if attempt.status == AssessmentAttempt.Status.IN_PROGRESS and not expired:
            final_answers = request.data.get("answers")
            if isinstance(final_answers, dict):
                allowed_qids = {str(qid) for qid in attempt.question_order}
                for qid, opt in final_answers.items():
                    if str(qid) in allowed_qids:
                        norm = str(opt).strip().upper() if opt else None
                        if norm in (None, "A", "B", "C", "D"):
                            AssessmentAnswer.objects.update_or_create(
                                attempt=attempt,
                                question_id=qid,
                                defaults={"selected_option": norm},
                            )

        try:
            graded = grade_and_finalize_attempt(attempt.id, auto_submitted=expired)
        except AlreadySubmittedError as exc:
            return Response(
                {
                    "detail": "Duplicate submission blocked. This assessment was already submitted.",
                    "attempt_id": str(exc.attempt.id),
                    "status": exc.attempt.status,
                },
                status=status.HTTP_409_CONFLICT,
            )

        return Response(build_result_detail_payload(graded), status=status.HTTP_200_OK)


class StudentResultsListView(viewsets.ReadOnlyModelViewSet):
    serializer_class = AttemptSummarySerializer
    permission_classes = [IsStudent]

    def get_queryset(self):
        return AssessmentAttempt.objects.filter(
            student=self.request.user,
            status__in=[AssessmentAttempt.Status.SUBMITTED, AssessmentAttempt.Status.AUTO_SUBMITTED],
        ).select_related("assessment", "assessment__course", "assessment__topic")

    def retrieve(self, request, *args, **kwargs):
        attempt = self.get_object()
        return Response(build_result_detail_payload(attempt))


class InstructorAILogsView(APIView):
    permission_classes = [IsInstructor]

    def get(self, request):
        logs = AIGenerationLog.objects.filter(
            assessment__course__instructor=request.user
        ).select_related("assessment")[:30]
        return Response(
            [
                {
                    "id": str(l.id),
                    "assessment_title": l.assessment.title if l.assessment else "",
                    "provider": l.provider,
                    "model_name": l.model_name,
                    "parsed_count": l.parsed_count,
                    "status": l.status,
                    "latency_ms": l.latency_ms,
                    "error_message": l.error_message,
                    "created_at": l.created_at,
                }
                for l in logs
            ]
        )
