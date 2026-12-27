from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.common.permissions import IsAdmin, IsInstructor, IsStudent
from .models import Course, Enrollment, LearningMaterial, Topic
from .serializers import (
    CourseSerializer,
    EnrollmentSerializer,
    LearningMaterialSerializer,
    TopicSerializer,
)


def _annotated_courses(queryset):
    return queryset.select_related("instructor").annotate(
        student_count=Count("enrollments", filter=Q(enrollments__status="ACTIVE"), distinct=True),
        topic_count=Count("topics", distinct=True),
        material_count=Count("materials", distinct=True),
        assessment_count=Count("assessments", distinct=True),
    )


class AdminCourseViewSet(viewsets.ModelViewSet):
    serializer_class = CourseSerializer
    permission_classes = [IsAdmin]
    filterset_fields = ["is_active", "instructor"]
    search_fields = ["code", "title", "description", "instructor__full_name"]
    ordering_fields = ["code", "title", "created_at"]

    def get_queryset(self):
        return _annotated_courses(Course.objects.all())

    @action(detail=True, methods=["get", "post", "delete"], url_path="enrollments")
    def enrollments(self, request, pk=None):
        course = self.get_object()
        if request.method == "GET":
            qs = Enrollment.objects.filter(course=course).select_related("student", "course")
            status_filter = request.query_params.get("status")
            if status_filter:
                qs = qs.filter(status=status_filter)
            return Response(EnrollmentSerializer(qs, many=True).data)

        if request.method == "POST":
            student_ids = request.data.get("student_ids")
            if not student_ids:
                single_id = request.data.get("student")
                student_ids = [single_id] if single_id else []
            if not student_ids:
                return Response({"detail": "Provide student or student_ids."}, status=status.HTTP_400_BAD_REQUEST)

            students = User.objects.filter(id__in=student_ids, role=User.Role.STUDENT)
            created = []
            for student in students:
                obj, _ = Enrollment.objects.update_or_create(
                    student=student,
                    course=course,
                    defaults={"status": Enrollment.Status.ACTIVE},
                )
                created.append(obj)
            return Response(
                {
                    "detail": f"Enrolled {len(created)} student(s) in {course.code}.",
                    "enrollments": EnrollmentSerializer(created, many=True).data,
                },
                status=status.HTTP_201_CREATED,
            )

        # DELETE
        student_id = request.data.get("student") or request.query_params.get("student")
        if not student_id:
            return Response({"detail": "Provide student ID to drop."}, status=status.HTTP_400_BAD_REQUEST)
        updated = Enrollment.objects.filter(course=course, student_id=student_id).update(
            status=Enrollment.Status.DROPPED
        )
        if not updated:
            return Response({"detail": "Enrollment not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response({"detail": "Student unenrolled from course."})

    @action(detail=True, methods=["get"], url_path="topics")
    def topics(self, request, pk=None):
        course = self.get_object()
        qs = Topic.objects.filter(course=course).annotate(material_count=Count("materials"))
        return Response(TopicSerializer(qs, many=True).data)


class InstructorCourseViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CourseSerializer
    permission_classes = [IsInstructor]
    search_fields = ["code", "title", "description"]
    ordering_fields = ["code", "title", "created_at"]

    def get_queryset(self):
        return _annotated_courses(Course.objects.filter(instructor=self.request.user))

    @action(detail=True, methods=["get"], url_path="students")
    def students(self, request, pk=None):
        course = self.get_object()
        from apps.assessments.models import AssessmentAttempt

        enrollments = Enrollment.objects.filter(
            course=course, status=Enrollment.Status.ACTIVE
        ).select_related("student")

        student_ids = [e.student_id for e in enrollments]
        stats_map = {
            row["student_id"]: row
            for row in AssessmentAttempt.objects.filter(
                assessment__course=course,
                student_id__in=student_ids,
                status__in=["SUBMITTED", "AUTO_SUBMITTED"],
            )
            .values("student_id")
            .annotate(
                attempt_count=Count("id"),
                avg_percentage=Avg("percentage"),
            )
        }
        data = []
        for e in enrollments:
            st = stats_map.get(e.student_id, {})
            avg_pct = float(st["avg_percentage"]) if st.get("avg_percentage") is not None else None
            data.append(
                {
                    "student_id": str(e.student_id),
                    "full_name": e.student.full_name,
                    "email": e.student.email,
                    "roll_number": e.student.roll_number,
                    "department": e.student.department,
                    "enrolled_at": e.enrolled_at,
                    "attempt_count": st.get("attempt_count", 0),
                    "average_percentage": round(avg_pct, 2) if avg_pct is not None else None,
                    "at_risk": avg_pct is not None and avg_pct < 50.0,
                }
            )
        return Response(data)


class InstructorTopicViewSet(viewsets.ModelViewSet):
    serializer_class = TopicSerializer
    permission_classes = [IsInstructor]

    def get_course(self):
        return get_object_or_404(Course, id=self.kwargs["course_id"], instructor=self.request.user)

    def get_queryset(self):
        return Topic.objects.filter(course=self.get_course()).annotate(material_count=Count("materials"))

    def perform_create(self, serializer):
        serializer.save(course=self.get_course())


class InstructorMaterialViewSet(viewsets.ModelViewSet):
    serializer_class = LearningMaterialSerializer
    permission_classes = [IsInstructor]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filterset_fields = ["course", "topic", "material_type"]
    search_fields = ["title", "description"]

    def get_queryset(self):
        return LearningMaterial.objects.filter(
            course__instructor=self.request.user
        ).select_related("course", "topic", "uploaded_by")

    def perform_create(self, serializer):
        course = serializer.validated_data["course"]
        if course.instructor_id != self.request.user.id:
            raise PermissionDenied("You can only upload materials to your assigned courses.")
        serializer.save(uploaded_by=self.request.user)


class StudentCourseViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CourseSerializer
    permission_classes = [IsStudent]
    search_fields = ["code", "title", "description"]

    def get_queryset(self):
        return _annotated_courses(
            Course.objects.filter(
                is_active=True,
                enrollments__student=self.request.user,
                enrollments__status=Enrollment.Status.ACTIVE,
            ).distinct()
        )

    @action(detail=True, methods=["get"], url_path="topics")
    def topics(self, request, pk=None):
        course = self.get_object()
        qs = Topic.objects.filter(course=course).annotate(material_count=Count("materials"))
        return Response(TopicSerializer(qs, many=True).data)

    @action(detail=True, methods=["get"], url_path="materials")
    def materials(self, request, pk=None):
        course = self.get_object()
        qs = LearningMaterial.objects.filter(course=course).select_related("course", "topic", "uploaded_by")
        topic_id = request.query_params.get("topic")
        if topic_id:
            qs = qs.filter(topic_id=topic_id)
        return Response(LearningMaterialSerializer(qs, many=True, context={"request": request}).data)


class AdminCourseTopicsView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request, course_id):
        course = get_object_or_404(Course, id=course_id)
        serializer = TopicSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(course=course)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
