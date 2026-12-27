from django.utils import timezone
from rest_framework import serializers

from apps.courses.models import Enrollment
from .models import (
    Assessment,
    AssessmentAnswer,
    AssessmentAttempt,
    AssessmentRequest,
    Question,
)


class QuestionInstructorSerializer(serializers.ModelSerializer):
    """Full question representation ONLY for instructors and admins."""

    topic_name = serializers.CharField(source="topic.name", read_only=True)
    reviewed_by_name = serializers.CharField(source="reviewed_by.full_name", read_only=True, default="")

    class Meta:
        model = Question
        fields = [
            "id",
            "assessment",
            "topic",
            "topic_name",
            "question_text",
            "option_a",
            "option_b",
            "option_c",
            "option_d",
            "correct_option",
            "explanation",
            "difficulty",
            "marks",
            "source",
            "review_status",
            "reviewed_by",
            "reviewed_by_name",
            "reviewed_at",
            "edited_by_instructor",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "reviewed_by", "reviewed_at", "edited_by_instructor", "created_at", "updated_at"]

    def validate(self, attrs):
        assessment = attrs.get("assessment") or getattr(self.instance, "assessment", None)
        topic = attrs.get("topic") or getattr(self.instance, "topic", None)
        if assessment and topic and topic.course_id != assessment.course_id:
            raise serializers.ValidationError({"topic": "Question topic must belong to the assessment's course."})
        return attrs


class QuestionStudentExamSerializer(serializers.ModelSerializer):
    """
    SECURITY CRITICAL: Never expose correct_option, explanation, or review metadata
    during active or unreleased attempts.
    """

    topic_name = serializers.CharField(source="topic.name", read_only=True)

    class Meta:
        model = Question
        fields = [
            "id",
            "topic",
            "topic_name",
            "question_text",
            "option_a",
            "option_b",
            "option_c",
            "option_d",
            "difficulty",
            "marks",
        ]


class AssessmentInstructorSerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source="course.code", read_only=True)
    course_title = serializers.CharField(source="course.title", read_only=True)
    topic_name = serializers.CharField(source="topic.name", read_only=True, default="")
    draft_count = serializers.IntegerField(read_only=True, default=0)
    approved_count = serializers.IntegerField(read_only=True, default=0)
    rejected_count = serializers.IntegerField(read_only=True, default=0)
    attempt_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Assessment
        fields = [
            "id",
            "course",
            "course_code",
            "course_title",
            "topic",
            "topic_name",
            "source_request",
            "title",
            "description",
            "difficulty",
            "duration_minutes",
            "total_marks",
            "passing_marks",
            "status",
            "release_mode",
            "results_released",
            "shuffle_questions",
            "due_at",
            "published_at",
            "draft_count",
            "approved_count",
            "rejected_count",
            "attempt_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "total_marks", "published_at", "source_request", "created_at", "updated_at"]

    def validate(self, attrs):
        course = attrs.get("course") or getattr(self.instance, "course", None)
        topic = attrs.get("topic")
        if topic and course and topic.course_id != course.id:
            raise serializers.ValidationError({"topic": "Topic does not belong to this course."})
        return attrs


class AssessmentStudentListSerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source="course.code", read_only=True)
    course_title = serializers.CharField(source="course.title", read_only=True)
    topic_name = serializers.CharField(source="topic.name", read_only=True, default="")
    question_count = serializers.IntegerField(read_only=True, default=0)
    my_attempt = serializers.SerializerMethodField()

    class Meta:
        model = Assessment
        fields = [
            "id",
            "course",
            "course_code",
            "course_title",
            "topic",
            "topic_name",
            "title",
            "description",
            "difficulty",
            "duration_minutes",
            "total_marks",
            "passing_marks",
            "release_mode",
            "results_released",
            "due_at",
            "published_at",
            "question_count",
            "my_attempt",
        ]

    def get_my_attempt(self, obj):
        attempt_map = self.context.get("attempt_map", {})
        attempt = attempt_map.get(obj.id)
        if not attempt:
            return None
        visible = attempt.is_result_visible
        return {
            "id": str(attempt.id),
            "status": attempt.status,
            "started_at": attempt.started_at,
            "expires_at": attempt.expires_at,
            "submitted_at": attempt.submitted_at,
            "results_visible": visible,
            "obtained_marks": float(attempt.obtained_marks) if visible and attempt.obtained_marks is not None else None,
            "total_marks": float(attempt.total_marks) if visible and attempt.total_marks is not None else None,
            "percentage": float(attempt.percentage) if visible and attempt.percentage is not None else None,
            "is_passed": attempt.is_passed if visible else None,
        }


class AssessmentRequestSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source="student.full_name", read_only=True)
    student_email = serializers.CharField(source="student.email", read_only=True)
    course_code = serializers.CharField(source="course.code", read_only=True)
    course_title = serializers.CharField(source="course.title", read_only=True)
    topic_name = serializers.CharField(source="topic.name", read_only=True)
    generated_assessment_id = serializers.SerializerMethodField()

    class Meta:
        model = AssessmentRequest
        fields = [
            "id",
            "student",
            "student_name",
            "student_email",
            "course",
            "course_code",
            "course_title",
            "topic",
            "topic_name",
            "difficulty",
            "question_count",
            "duration_minutes",
            "notes",
            "status",
            "rejection_reason",
            "ai_error",
            "generated_assessment_id",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "student",
            "status",
            "rejection_reason",
            "ai_error",
            "created_at",
            "updated_at",
        ]

    def get_generated_assessment_id(self, obj):
        assessment = getattr(obj, "generated_assessment", None)
        return str(assessment.id) if assessment else None

    def validate(self, attrs):
        request = self.context.get("request")
        course = attrs.get("course")
        topic = attrs.get("topic")
        if course and topic and topic.course_id != course.id:
            raise serializers.ValidationError({"topic": "Topic must belong to the selected course."})
        if request and request.user.role == "STUDENT" and course:
            is_enrolled = Enrollment.objects.filter(
                student=request.user, course=course, status=Enrollment.Status.ACTIVE
            ).exists()
            if not is_enrolled:
                raise serializers.ValidationError(
                    {"course": "You can only request assessments for your enrolled courses."}
                )
        return attrs


class AttemptSummarySerializer(serializers.ModelSerializer):
    assessment_title = serializers.CharField(source="assessment.title", read_only=True)
    course_code = serializers.CharField(source="assessment.course.code", read_only=True)
    course_title = serializers.CharField(source="assessment.course.title", read_only=True)
    topic_name = serializers.CharField(source="assessment.topic.name", read_only=True, default="")
    release_mode = serializers.CharField(source="assessment.release_mode", read_only=True)
    results_visible = serializers.BooleanField(source="is_result_visible", read_only=True)
    passing_marks = serializers.DecimalField(source="assessment.passing_marks", max_digits=6, decimal_places=2, read_only=True)

    class Meta:
        model = AssessmentAttempt
        fields = [
            "id",
            "assessment",
            "assessment_title",
            "course_code",
            "course_title",
            "topic_name",
            "status",
            "release_mode",
            "results_visible",
            "started_at",
            "expires_at",
            "submitted_at",
            "passing_marks",
            "obtained_marks",
            "total_marks",
            "percentage",
            "is_passed",
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # SECURITY: Hide score fields if results are not released yet (e.g. MANUAL mode)
        if not instance.is_result_visible:
            data["obtained_marks"] = None
            data["total_marks"] = None
            data["percentage"] = None
            data["is_passed"] = None
        return data


def build_active_attempt_payload(attempt: AssessmentAttempt) -> dict:
    """Payload for starting or resuming an active exam. NEVER includes answers."""
    questions_qs = Question.objects.filter(
        assessment=attempt.assessment,
        review_status=Question.ReviewStatus.APPROVED,
    ).select_related("topic")
    q_map = {str(q.id): q for q in questions_qs}
    ordered_questions = [q_map[str(qid)] for qid in attempt.question_order if str(qid) in q_map]
    if not ordered_questions:
        ordered_questions = list(questions_qs)

    saved_answers = {
        str(ans.question_id): ans.selected_option
        for ans in AssessmentAnswer.objects.filter(attempt=attempt)
    }

    return {
        "attempt_id": str(attempt.id),
        "assessment_id": str(attempt.assessment_id),
        "assessment_title": attempt.assessment.title,
        "course_code": attempt.assessment.course.code,
        "course_title": attempt.assessment.course.title,
        "duration_minutes": attempt.assessment.duration_minutes,
        "status": attempt.status,
        "started_at": attempt.started_at.isoformat(),
        "expires_at": attempt.expires_at.isoformat(),
        "server_time": timezone.now().isoformat(),
        "questions": QuestionStudentExamSerializer(ordered_questions, many=True).data,
        "saved_answers": saved_answers,
    }


def build_result_detail_payload(attempt: AssessmentAttempt) -> dict:
    """Returns full question review with correct answers ONLY when results are released."""
    visible = attempt.is_result_visible
    base = {
        "attempt_id": str(attempt.id),
        "assessment_id": str(attempt.assessment_id),
        "assessment_title": attempt.assessment.title,
        "course_code": attempt.assessment.course.code,
        "course_title": attempt.assessment.course.title,
        "status": attempt.status,
        "release_mode": attempt.assessment.release_mode,
        "results_visible": visible,
        "started_at": attempt.started_at.isoformat(),
        "submitted_at": attempt.submitted_at.isoformat() if attempt.submitted_at else None,
    }

    if not visible:
        base.update(
            {
                "message": "Your attempt has been recorded. Results and answer explanations will appear once your instructor releases them.",
                "obtained_marks": None,
                "total_marks": None,
                "passing_marks": None,
                "percentage": None,
                "is_passed": None,
                "topic_breakdown": [],
                "questions": [],
            }
        )
        return base

    answers_map = {
        str(ans.question_id): ans
        for ans in attempt.answers.select_related("question", "question__topic")
    }
    questions_map = {
        str(q.id): q
        for q in Question.objects.filter(
            assessment=attempt.assessment, review_status=Question.ReviewStatus.APPROVED
        ).select_related("topic")
    }
    ordered_questions = [
        questions_map[str(qid)] for qid in attempt.question_order if str(qid) in questions_map
    ] or list(questions_map.values())

    topic_stats = {}
    review_items = []
    for q in ordered_questions:
        ans = answers_map.get(str(q.id))
        selected = ans.selected_option if ans else None
        is_correct = bool(ans.is_correct) if ans else False
        marks_awarded = float(ans.marks_awarded) if ans and ans.marks_awarded is not None else 0.0

        t_entry = topic_stats.setdefault(
            str(q.topic_id),
            {"topic_id": str(q.topic_id), "topic_name": q.topic.name, "correct": 0, "total": 0},
        )
        t_entry["total"] += 1
        if is_correct:
            t_entry["correct"] += 1

        review_items.append(
            {
                "id": str(q.id),
                "topic_name": q.topic.name,
                "question_text": q.question_text,
                "option_a": q.option_a,
                "option_b": q.option_b,
                "option_c": q.option_c,
                "option_d": q.option_d,
                "selected_option": selected,
                "correct_option": q.correct_option,
                "is_correct": is_correct,
                "marks": float(q.marks),
                "marks_awarded": marks_awarded,
                "explanation": q.explanation,
            }
        )

    topic_breakdown = [
        {
            **t,
            "percentage": round((t["correct"] / t["total"]) * 100, 2) if t["total"] else 0.0,
            "needs_attention": (t["correct"] / t["total"]) < 0.5 if t["total"] else False,
        }
        for t in topic_stats.values()
    ]

    base.update(
        {
            "obtained_marks": float(attempt.obtained_marks or 0),
            "total_marks": float(attempt.total_marks or 0),
            "passing_marks": float(attempt.assessment.passing_marks or 0),
            "percentage": float(attempt.percentage or 0),
            "is_passed": bool(attempt.is_passed),
            "topic_breakdown": topic_breakdown,
            "questions": review_items,
        }
    )
    return base
