from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.analytics.models import LearningRecommendation
from apps.assessments.models import Assessment, AssessmentAttempt, Question
from apps.courses.models import Course, Enrollment, LearningMaterial, Topic


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def sample_env(db):
    admin = User.objects.create_user("admin@test.edu", "Admin", "StrongPass@123", role="ADMIN", is_staff=True)
    instructor = User.objects.create_user("inst@test.edu", "Dr. Inst", "StrongPass@123", role="INSTRUCTOR")
    other_inst = User.objects.create_user("other@test.edu", "Dr. Other", "StrongPass@123", role="INSTRUCTOR")
    student = User.objects.create_user("stud@test.edu", "Student A", "StrongPass@123", role="STUDENT")
    outsider = User.objects.create_user("out@test.edu", "Student B", "StrongPass@123", role="STUDENT")

    course = Course.objects.create(code="CS101", title="Algorithms", instructor=instructor)
    secret_course = Course.objects.create(code="CS999", title="Secret Course", instructor=other_inst)
    Enrollment.objects.create(student=student, course=course, status="ACTIVE")

    topic = Topic.objects.create(course=course, name="Sorting", description="Merge & Quick sort")
    secret_topic = Topic.objects.create(course=secret_course, name="Hidden", description="Hidden")
    LearningMaterial.objects.create(
        course=course,
        topic=topic,
        uploaded_by=instructor,
        title="Sorting Notes",
        material_type="LINK",
        external_url="https://example.com/sorting",
        extracted_text="Merge sort uses divide and conquer with O(n log n) guaranteed worst-case complexity.",
    )
    return {
        "admin": admin,
        "instructor": instructor,
        "other_inst": other_inst,
        "student": student,
        "outsider": outsider,
        "course": course,
        "secret_course": secret_course,
        "topic": topic,
        "secret_topic": secret_topic,
    }


def _auth(client, user):
    client.force_authenticate(user=user)
    return client


@pytest.mark.django_db
def test_student_can_only_access_enrolled_courses(api_client, sample_env):
    _auth(api_client, sample_env["student"])
    resp = api_client.get("/api/v1/student/courses/")
    assert resp.status_code == 200
    codes = [c["code"] for c in resp.data["results"]]
    assert "CS101" in codes
    assert "CS999" not in codes

    # Direct access to non-enrolled course is blocked (404)
    resp_forbidden = api_client.get(f"/api/v1/student/courses/{sample_env['secret_course'].id}/")
    assert resp_forbidden.status_code == 404


@pytest.mark.django_db
def test_rbac_blocks_student_from_admin_and_instructor_routes(api_client, sample_env):
    _auth(api_client, sample_env["student"])
    assert api_client.get("/api/v1/admin/users/").status_code == 403
    assert api_client.get("/api/v1/instructor/assessments/").status_code == 403
    assert api_client.get("/api/v1/admin/analytics/overview/").status_code == 403


@pytest.mark.django_db
def test_ai_request_review_and_publish_gate(api_client, sample_env, settings):
    # Keep unit tests deterministic and offline without consuming live LLM quota
    settings.LLM_PROVIDER = "mock"
    settings.GEMINI_API_KEY = ""
    settings.GROQ_API_KEY = ""
    settings.LLM_ALLOW_FALLBACK = True

    # 1. Student requests an assessment -> AI creates DRAFT questions awaiting review
    _auth(api_client, sample_env["student"])
    req_resp = api_client.post(
        "/api/v1/student/requests/",
        {
            "course": str(sample_env["course"].id),
            "topic": str(sample_env["topic"].id),
            "difficulty": "MEDIUM",
            "question_count": 3,
            "duration_minutes": 10,
        },
        format="json",
    )
    assert req_resp.status_code == 201
    assert req_resp.data["status"] == "PENDING_REVIEW"
    asm_id = req_resp.data["generated_assessment_id"]
    assert asm_id is not None

    # 2. Student must NOT see the unapproved assessment yet
    list_resp = api_client.get("/api/v1/student/assessments/")
    assert list_resp.status_code == 200
    assert len(list_resp.data["results"]) == 0

    # 3. Instructor cannot publish while DRAFT questions remain
    _auth(api_client, sample_env["instructor"])
    pub_blocked = api_client.post(f"/api/v1/instructor/assessments/{asm_id}/publish/")
    assert pub_blocked.status_code == 400
    assert "draft" in pub_blocked.data["detail"].lower() or "approved" in pub_blocked.data["detail"].lower()

    # 4. Instructor approves all draft questions, then publishes
    bulk_resp = api_client.post(
        f"/api/v1/instructor/assessments/{asm_id}/bulk-review/",
        {"action": "APPROVE"},
        format="json",
    )
    assert bulk_resp.status_code == 200
    pub_ok = api_client.post(f"/api/v1/instructor/assessments/{asm_id}/publish/")
    assert pub_ok.status_code == 200

    # 5. Now enrolled student can see it; non-enrolled student CANNOT
    _auth(api_client, sample_env["student"])
    assert len(api_client.get("/api/v1/student/assessments/").data["results"]) == 1
    _auth(api_client, sample_env["outsider"])
    assert len(api_client.get("/api/v1/student/assessments/").data["results"]) == 0


@pytest.mark.django_db
def test_hidden_answers_timer_persistence_no_duplicate_submit_and_recommendations(api_client, sample_env):
    asm = Assessment.objects.create(
        course=sample_env["course"],
        topic=sample_env["topic"],
        created_by=sample_env["instructor"],
        title="Sorting Final",
        difficulty="EASY",
        duration_minutes=10,
        passing_marks=Decimal("1.00"),
        status="PUBLISHED",
        release_mode="MANUAL",
        results_released=False,
    )
    q1 = Question.objects.create(
        assessment=asm,
        topic=sample_env["topic"],
        question_text="Worst case of Merge Sort?",
        option_a="O(n log n)",
        option_b="O(n^2)",
        option_c="O(1)",
        option_d="O(n)",
        correct_option="A",
        explanation="Always splits in half.",
        marks=Decimal("1.00"),
        review_status="APPROVED",
    )
    q2 = Question.objects.create(
        assessment=asm,
        topic=sample_env["topic"],
        question_text="Best case of Quick Sort?",
        option_a="O(n^3)",
        option_b="O(n log n)",
        option_c="O(1)",
        option_d="O(2^n)",
        correct_option="B",
        explanation="Balanced partitions.",
        marks=Decimal("1.00"),
        review_status="APPROVED",
    )

    _auth(api_client, sample_env["student"])
    start_resp = api_client.post(f"/api/v1/student/assessments/{asm.id}/start/")
    assert start_resp.status_code == 201
    attempt_id = start_resp.data["attempt_id"]
    expires_at = start_resp.data["expires_at"]

    # Answers must NEVER leak during active attempt
    for q in start_resp.data["questions"]:
        assert "correct_option" not in q
        assert "explanation" not in q

    # Simulate page refresh -> timer stays anchored to identical server expires_at
    resume_resp = api_client.get(f"/api/v1/student/attempts/{attempt_id}/")
    assert resume_resp.status_code == 200
    assert resume_resp.data["expires_at"] == expires_at

    # Submit wrong answers (0% < 50% -> triggers recommendation)
    sub_resp = api_client.post(
        f"/api/v1/student/attempts/{attempt_id}/submit/",
        {"answers": {str(q1.id): "C", str(q2.id): "D"}},
        format="json",
    )
    assert sub_resp.status_code == 200
    # MANUAL release mode: score & answers must remain HIDDEN until instructor releases!
    assert sub_resp.data["results_visible"] is False
    assert sub_resp.data["obtained_marks"] is None
    assert sub_resp.data["questions"] == []
    # Recommendation from unreleased attempt must NOT leak either
    assert len(api_client.get("/api/v1/student/recommendations/").data["results"]) == 0

    # Duplicate submission must return 409 Conflict
    dup_resp = api_client.post(f"/api/v1/student/attempts/{attempt_id}/submit/")
    assert dup_resp.status_code == 409

    # Instructor releases results -> now student sees score, correct answers, and <50% recommendation!
    _auth(api_client, sample_env["instructor"])
    rel = api_client.post(f"/api/v1/instructor/assessments/{asm.id}/release-results/", {"released": True}, format="json")
    assert rel.status_code == 200

    _auth(api_client, sample_env["student"])
    res_resp = api_client.get(f"/api/v1/student/results/{attempt_id}/")
    assert res_resp.status_code == 200
    assert res_resp.data["results_visible"] is True
    assert res_resp.data["obtained_marks"] == 0.0
    assert res_resp.data["is_passed"] is False
    assert res_resp.data["questions"][0]["correct_option"] in ("A", "B")

    recs = api_client.get("/api/v1/student/recommendations/").data["results"]
    assert len(recs) == 1
    assert recs[0]["priority"] == "HIGH"
    assert recs[0]["material_title"] == "Sorting Notes"


@pytest.mark.django_db
def test_expired_attempt_auto_submits_on_access(api_client, sample_env):
    asm = Assessment.objects.create(
        course=sample_env["course"],
        topic=sample_env["topic"],
        created_by=sample_env["instructor"],
        title="Timed Quiz",
        difficulty="EASY",
        duration_minutes=5,
        passing_marks=Decimal("1.00"),
        status="PUBLISHED",
        release_mode="IMMEDIATE",
    )
    Question.objects.create(
        assessment=asm,
        topic=sample_env["topic"],
        question_text="2 + 2 equals?",
        option_a="3",
        option_b="4",
        option_c="5",
        option_d="6",
        correct_option="B",
        marks=Decimal("1.00"),
        review_status="APPROVED",
    )
    past = timezone.now() - timedelta(minutes=20)
    attempt = AssessmentAttempt.objects.create(
        assessment=asm,
        student=sample_env["student"],
        status="IN_PROGRESS",
        started_at=past,
        expires_at=past + timedelta(minutes=5),
    )

    _auth(api_client, sample_env["student"])
    resp = api_client.get(f"/api/v1/student/attempts/{attempt.id}/")
    assert resp.status_code == 200
    assert resp.data["status"] == "AUTO_SUBMITTED"
    attempt.refresh_from_db()
    assert attempt.status == "AUTO_SUBMITTED"
    assert LearningRecommendation.objects.filter(student=sample_env["student"]).exists()


@pytest.mark.django_db
def test_all_three_role_analytics_endpoints_return_200(api_client, sample_env):
    _auth(api_client, sample_env["admin"])
    admin_resp = api_client.get("/api/v1/admin/analytics/overview/")
    assert admin_resp.status_code == 200
    assert "kpis" in admin_resp.data

    _auth(api_client, sample_env["instructor"])
    inst_resp = api_client.get("/api/v1/instructor/analytics/overview/")
    assert inst_resp.status_code == 200
    assert "kpis" in inst_resp.data

    _auth(api_client, sample_env["student"])
    stud_resp = api_client.get("/api/v1/student/analytics/overview/")
    assert stud_resp.status_code == 200
    assert "kpis" in stud_resp.data


@pytest.mark.django_db
def test_login_rejects_mismatched_expected_role(api_client, sample_env):
    # Wrong role selected on login must fail without issuing tokens
    bad = api_client.post(
        "/api/v1/auth/login/",
        {"email": "stud@test.edu", "password": "StrongPass@123", "expected_role": "ADMIN"},
        format="json",
    )
    assert bad.status_code == 400
    assert "access" not in bad.data

    # Matching role succeeds
    ok = api_client.post(
        "/api/v1/auth/login/",
        {"email": "stud@test.edu", "password": "StrongPass@123", "expected_role": "STUDENT"},
        format="json",
    )
    assert ok.status_code == 200
    assert "access" in ok.data


