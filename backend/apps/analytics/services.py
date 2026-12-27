from django.db.models import Avg, Case, Count, F, FloatField, Q, When

from apps.accounts.models import User
from apps.assessments.models import Assessment, AssessmentAnswer, AssessmentAttempt, AssessmentRequest, Question
from apps.courses.models import Course, Enrollment
from .models import LearningRecommendation


def get_admin_overview():
    total_students = User.objects.filter(role=User.Role.STUDENT, is_active=True).count()
    total_instructors = User.objects.filter(role=User.Role.INSTRUCTOR, is_active=True).count()
    total_courses = Course.objects.filter(is_active=True).count()
    published_assessments = Assessment.objects.filter(status=Assessment.Status.PUBLISHED).count()

    completed_attempts = AssessmentAttempt.objects.filter(
        status__in=[AssessmentAttempt.Status.SUBMITTED, AssessmentAttempt.Status.AUTO_SUBMITTED]
    )
    attempt_agg = completed_attempts.aggregate(
        total_attempts=Count("id"),
        avg_score=Avg("percentage"),
        passed_count=Count("id", filter=Q(is_passed=True)),
        failed_count=Count("id", filter=Q(is_passed=False)),
    )

    course_enrollments = list(
        Course.objects.filter(is_active=True)
        .annotate(
            students=Count("enrollments", filter=Q(enrollments__status=Enrollment.Status.ACTIVE), distinct=True),
            assessments_count=Count(
                "assessments", filter=Q(assessments__status=Assessment.Status.PUBLISHED), distinct=True
            ),
            avg_score=Avg(
                "assessments__attempts__percentage",
                filter=Q(assessments__attempts__status__in=["SUBMITTED", "AUTO_SUBMITTED"]),
            ),
        )
        .values("id", "code", "title", "students", "assessments_count", "avg_score")
        .order_by("-students")[:10]
    )
    for row in course_enrollments:
        row["id"] = str(row["id"])
        row["assessments"] = row.pop("assessments_count")
        row["avg_score"] = round(float(row["avg_score"]), 2) if row["avg_score"] is not None else 0.0

    topic_performance = list(
        AssessmentAnswer.objects.filter(
            attempt__status__in=["SUBMITTED", "AUTO_SUBMITTED"],
            is_correct__isnull=False,
        )
        .values(
            topic_id=F("question__topic_id"),
            topic_name=F("question__topic__name"),
            course_code=F("question__topic__course__code"),
        )
        .annotate(
            total_answers=Count("id"),
            correct_answers=Count("id", filter=Q(is_correct=True)),
        )
        .order_by("topic_name")
    )
    topic_chart = []
    for t in topic_performance:
        acc = round((t["correct_answers"] / t["total_answers"]) * 100, 2) if t["total_answers"] else 0.0
        topic_chart.append(
            {
                "topic_id": str(t["topic_id"]),
                "topic_name": t["topic_name"],
                "course_code": t["course_code"],
                "accuracy": acc,
                "total_answers": t["total_answers"],
            }
        )
    topic_chart.sort(key=lambda x: x["accuracy"])

    return {
        "kpis": {
            "total_students": total_students,
            "total_instructors": total_instructors,
            "total_courses": total_courses,
            "published_assessments": published_assessments,
            "total_attempts": attempt_agg["total_attempts"] or 0,
            "average_score": round(float(attempt_agg["avg_score"]), 2) if attempt_agg["avg_score"] is not None else 0.0,
            "open_recommendations": LearningRecommendation.objects.filter(status="OPEN").count(),
            "pending_ai_reviews": Question.objects.filter(review_status="DRAFT").count(),
        },
        "pass_fail": [
            {"name": "Passed", "value": attempt_agg["passed_count"] or 0},
            {"name": "Failed", "value": attempt_agg["failed_count"] or 0},
        ],
        "course_breakdown": course_enrollments,
        "topic_accuracy": topic_chart[:10],
    }


def get_instructor_overview(instructor_user):
    courses = Course.objects.filter(instructor=instructor_user)
    course_ids = list(courses.values_list("id", flat=True))

    enrolled_students = (
        Enrollment.objects.filter(course_id__in=course_ids, status=Enrollment.Status.ACTIVE)
        .values("student_id")
        .distinct()
        .count()
    )
    assessments = Assessment.objects.filter(course_id__in=course_ids)
    pending_requests = AssessmentRequest.objects.filter(
        course_id__in=course_ids,
        status__in=["PENDING_AI", "PENDING_REVIEW", "IN_REVIEW", "GENERATION_FAILED"],
    ).count()
    pending_questions = Question.objects.filter(
        assessment__course_id__in=course_ids,
        review_status=Question.ReviewStatus.DRAFT,
    ).count()

    completed_attempts = AssessmentAttempt.objects.filter(
        assessment__course_id__in=course_ids,
        status__in=["SUBMITTED", "AUTO_SUBMITTED"],
    )
    agg = completed_attempts.aggregate(
        total=Count("id"),
        avg_score=Avg("percentage"),
        passed=Count("id", filter=Q(is_passed=True)),
        failed=Count("id", filter=Q(is_passed=False)),
    )

    topic_rows = (
        AssessmentAnswer.objects.filter(
            attempt__assessment__course_id__in=course_ids,
            attempt__status__in=["SUBMITTED", "AUTO_SUBMITTED"],
            is_correct__isnull=False,
        )
        .values(
            topic_id=F("question__topic_id"),
            topic_name=F("question__topic__name"),
            course_code=F("question__topic__course__code"),
        )
        .annotate(
            total_answers=Count("id"),
            correct_answers=Count("id", filter=Q(is_correct=True)),
        )
    )
    topic_chart = []
    for row in topic_rows:
        acc = round((row["correct_answers"] / row["total_answers"]) * 100, 2) if row["total_answers"] else 0.0
        topic_chart.append(
            {
                "topic_id": str(row["topic_id"]),
                "topic_name": row["topic_name"],
                "course_code": row["course_code"],
                "accuracy": acc,
                "total_answers": row["total_answers"],
                "below_threshold": acc < 50.0,
            }
        )
    topic_chart.sort(key=lambda x: x["accuracy"])

    assessment_stats = list(
        assessments.filter(status=Assessment.Status.PUBLISHED)
        .annotate(
            attempts_count=Count(
                "attempts",
                filter=Q(attempts__status__in=["SUBMITTED", "AUTO_SUBMITTED"]),
                distinct=True,
            ),
            avg_score=Avg(
                "attempts__percentage",
                filter=Q(attempts__status__in=["SUBMITTED", "AUTO_SUBMITTED"]),
            ),
        )
        .values("id", "title", "course__code", "attempts_count", "avg_score")
        .order_by("-created_at")[:8]
    )
    for a in assessment_stats:
        a["id"] = str(a["id"])
        a["avg_score"] = round(float(a["avg_score"]), 2) if a["avg_score"] is not None else 0.0

    at_risk_recs = list(
        LearningRecommendation.objects.filter(course_id__in=course_ids, status="OPEN")
        .select_related("student", "course", "topic")
        .order_by("topic_score_percentage")[:10]
    )
    at_risk = [
        {
            "id": str(r.id),
            "student_name": r.student.full_name,
            "student_email": r.student.email,
            "course_code": r.course.code,
            "topic_name": r.topic.name,
            "topic_score_percentage": float(r.topic_score_percentage),
            "priority": r.priority,
        }
        for r in at_risk_recs
    ]

    return {
        "kpis": {
            "total_courses": len(course_ids),
            "enrolled_students": enrolled_students,
            "published_assessments": assessments.filter(status="PUBLISHED").count(),
            "pending_requests": pending_requests,
            "pending_draft_questions": pending_questions,
            "total_attempts": agg["total"] or 0,
            "average_score": round(float(agg["avg_score"]), 2) if agg["avg_score"] is not None else 0.0,
        },
        "pass_fail": [
            {"name": "Passed", "value": agg["passed"] or 0},
            {"name": "Failed", "value": agg["failed"] or 0},
        ],
        "topic_performance": topic_chart,
        "assessment_performance": assessment_stats,
        "at_risk_students": at_risk,
    }


def get_student_overview(student_user):
    enrolled_courses = Enrollment.objects.filter(
        student=student_user, status=Enrollment.Status.ACTIVE
    ).values_list("course_id", flat=True)

    # Include only released results in student analytics so unreleased scores never leak!
    completed = AssessmentAttempt.objects.filter(
        student=student_user,
        status__in=["SUBMITTED", "AUTO_SUBMITTED"],
    ).select_related("assessment", "assessment__course")

    released_attempts = [a for a in completed if a.is_result_visible]
    released_ids = [a.id for a in released_attempts]

    scores = [float(a.percentage) for a in released_attempts if a.percentage is not None]
    avg_score = round(sum(scores) / len(scores), 2) if scores else 0.0
    passed = sum(1 for a in released_attempts if a.is_passed)

    score_trend = [
        {
            "attempt_id": str(a.id),
            "assessment": a.assessment.title[:24],
            "course_code": a.assessment.course.code,
            "date": a.submitted_at.strftime("%b %d") if a.submitted_at else "",
            "percentage": float(a.percentage or 0),
        }
        for a in sorted(released_attempts, key=lambda x: x.submitted_at or x.started_at)
    ]

    topic_rows = (
        AssessmentAnswer.objects.filter(attempt_id__in=released_ids, is_correct__isnull=False)
        .values(
            topic_id=F("question__topic_id"),
            topic_name=F("question__topic__name"),
            course_code=F("question__topic__course__code"),
        )
        .annotate(
            total=Count("id"),
            correct=Count("id", filter=Q(is_correct=True)),
        )
    )
    topic_accuracy = []
    for row in topic_rows:
        acc = round((row["correct"] / row["total"]) * 100, 2) if row["total"] else 0.0
        topic_accuracy.append(
            {
                "topic_id": str(row["topic_id"]),
                "topic_name": row["topic_name"],
                "course_code": row["course_code"],
                "correct": row["correct"],
                "total": row["total"],
                "accuracy": acc,
                "weak": acc < 50.0,
            }
        )
    topic_accuracy.sort(key=lambda x: x["accuracy"])

    available_assessments = Assessment.objects.filter(
        course_id__in=enrolled_courses, status=Assessment.Status.PUBLISHED
    ).count()
    open_recs = LearningRecommendation.objects.filter(
        student=student_user, status=LearningRecommendation.Status.OPEN
    ).count()

    return {
        "kpis": {
            "enrolled_courses": len(list(enrolled_courses)),
            "available_assessments": available_assessments,
            "completed_attempts": completed.count(),
            "released_results": len(released_attempts),
            "average_score": avg_score,
            "passed_count": passed,
            "open_recommendations": open_recs,
            "weak_topics": sum(1 for t in topic_accuracy if t["weak"]),
        },
        "score_trend": score_trend,
        "topic_accuracy": topic_accuracy,
    }
