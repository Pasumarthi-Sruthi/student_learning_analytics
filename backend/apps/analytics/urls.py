from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AdminAnalyticsOverviewView,
    AdminReportExportView,
    InstructorAnalyticsOverviewView,
    InstructorReportExportView,
    StudentAnalyticsOverviewView,
    StudentRecommendationViewSet,
)

student_router = DefaultRouter()
student_router.register("student/recommendations", StudentRecommendationViewSet, basename="student-recommendations")

urlpatterns = [
    path("admin/analytics/overview/", AdminAnalyticsOverviewView.as_view(), name="admin-analytics"),
    path("admin/reports/export/", AdminReportExportView.as_view(), name="admin-report-export"),
    path("instructor/analytics/overview/", InstructorAnalyticsOverviewView.as_view(), name="instructor-analytics"),
    path("instructor/reports/export/", InstructorReportExportView.as_view(), name="instructor-report-export"),
    path("student/analytics/overview/", StudentAnalyticsOverviewView.as_view(), name="student-analytics"),
    path("", include(student_router.urls)),
]
