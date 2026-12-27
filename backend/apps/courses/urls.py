from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AdminCourseTopicsView,
    AdminCourseViewSet,
    InstructorCourseViewSet,
    InstructorMaterialViewSet,
    InstructorTopicViewSet,
    StudentCourseViewSet,
)

admin_router = DefaultRouter()
admin_router.register("admin/courses", AdminCourseViewSet, basename="admin-courses")

instructor_router = DefaultRouter()
instructor_router.register("instructor/courses", InstructorCourseViewSet, basename="instructor-courses")
instructor_router.register("instructor/materials", InstructorMaterialViewSet, basename="instructor-materials")

student_router = DefaultRouter()
student_router.register("student/courses", StudentCourseViewSet, basename="student-courses")

urlpatterns = [
    path("", include(admin_router.urls)),
    path("admin/courses/<uuid:course_id>/topics/create/", AdminCourseTopicsView.as_view(), name="admin-topic-create"),
    path("", include(instructor_router.urls)),
    path(
        "instructor/courses/<uuid:course_id>/topics/",
        InstructorTopicViewSet.as_view({"get": "list", "post": "create"}),
        name="instructor-topics-list",
    ),
    path(
        "instructor/courses/<uuid:course_id>/topics/<uuid:pk>/",
        InstructorTopicViewSet.as_view(
            {"get": "retrieve", "patch": "partial_update", "put": "update", "delete": "destroy"}
        ),
        name="instructor-topics-detail",
    ),
    path("", include(student_router.urls)),
]
