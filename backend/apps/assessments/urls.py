from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    InstructorAILogsView,
    InstructorAssessmentViewSet,
    InstructorQuestionViewSet,
    InstructorRequestViewSet,
    StudentAssessmentListView,
    StudentAttemptDetailView,
    StudentRequestViewSet,
    StudentResultsListView,
    StudentSaveAnswersView,
    StudentSubmitAttemptView,
)

instructor_router = DefaultRouter()
instructor_router.register("instructor/requests", InstructorRequestViewSet, basename="instructor-requests")
instructor_router.register("instructor/assessments", InstructorAssessmentViewSet, basename="instructor-assessments")
instructor_router.register("instructor/questions", InstructorQuestionViewSet, basename="instructor-questions")

student_router = DefaultRouter()
student_router.register("student/requests", StudentRequestViewSet, basename="student-requests")
student_router.register("student/assessments", StudentAssessmentListView, basename="student-assessments")
student_router.register("student/results", StudentResultsListView, basename="student-results")

urlpatterns = [
    path("", include(instructor_router.urls)),
    path("instructor/ai-logs/", InstructorAILogsView.as_view(), name="instructor-ai-logs"),
    path("", include(student_router.urls)),
    path("student/attempts/<uuid:attempt_id>/", StudentAttemptDetailView.as_view(), name="student-attempt-detail"),
    path("student/attempts/<uuid:attempt_id>/answers/", StudentSaveAnswersView.as_view(), name="student-attempt-save"),
    path("student/attempts/<uuid:attempt_id>/submit/", StudentSubmitAttemptView.as_view(), name="student-attempt-submit"),
]
