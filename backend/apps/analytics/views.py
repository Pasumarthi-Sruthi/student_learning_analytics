import csv

from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.assessments.models import AssessmentAttempt
from apps.common.permissions import IsAdmin, IsInstructor, IsStudent
from .models import LearningRecommendation
from .serializers import LearningRecommendationSerializer
from .services import get_admin_overview, get_instructor_overview, get_student_overview


class AdminAnalyticsOverviewView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        return Response(get_admin_overview())


class AdminReportExportView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="platform_performance_report.csv"'
        writer = csv.writer(response)
        writer.writerow(
            [
                "Student Name",
                "Student Email",
                "Roll Number",
                "Course Code",
                "Assessment Title",
                "Status",
                "Obtained Marks",
                "Total Marks",
                "Percentage",
                "Passed",
                "Submitted At",
            ]
        )
        attempts = AssessmentAttempt.objects.filter(
            status__in=["SUBMITTED", "AUTO_SUBMITTED"]
        ).select_related("student", "assessment", "assessment__course")
        for a in attempts:
            writer.writerow(
                [
                    a.student.full_name,
                    a.student.email,
                    a.student.roll_number or "",
                    a.assessment.course.code,
                    a.assessment.title,
                    a.status,
                    a.obtained_marks,
                    a.total_marks,
                    a.percentage,
                    "Yes" if a.is_passed else "No",
                    a.submitted_at.isoformat() if a.submitted_at else "",
                ]
            )
        return response


class InstructorAnalyticsOverviewView(APIView):
    permission_classes = [IsInstructor]

    def get(self, request):
        return Response(get_instructor_overview(request.user))


class InstructorReportExportView(APIView):
    permission_classes = [IsInstructor]

    def get(self, request):
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="course_performance_report.csv"'
        writer = csv.writer(response)
        writer.writerow(
            [
                "Student Name",
                "Student Email",
                "Roll Number",
                "Course Code",
                "Assessment Title",
                "Obtained Marks",
                "Total Marks",
                "Percentage",
                "Passed",
                "Submitted At",
            ]
        )
        qs = AssessmentAttempt.objects.filter(
            assessment__course__instructor=request.user,
            status__in=["SUBMITTED", "AUTO_SUBMITTED"],
        ).select_related("student", "assessment", "assessment__course")
        course_id = request.query_params.get("course")
        if course_id:
            qs = qs.filter(assessment__course_id=course_id)
        for a in qs:
            writer.writerow(
                [
                    a.student.full_name,
                    a.student.email,
                    a.student.roll_number or "",
                    a.assessment.course.code,
                    a.assessment.title,
                    a.obtained_marks,
                    a.total_marks,
                    a.percentage,
                    "Yes" if a.is_passed else "No",
                    a.submitted_at.isoformat() if a.submitted_at else "",
                ]
            )
        return response


class StudentAnalyticsOverviewView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        return Response(get_student_overview(request.user))


class StudentRecommendationViewSet(viewsets.ModelViewSet):
    serializer_class = LearningRecommendationSerializer
    permission_classes = [IsStudent]
    http_method_names = ["get", "patch", "head", "options"]
    filterset_fields = ["status", "priority", "course", "topic"]

    def get_queryset(self):
        # Hide recommendations originating from unreleased MANUAL attempts so score never leaks early
        qs = LearningRecommendation.objects.filter(student=self.request.user).select_related(
            "course", "topic", "material", "source_attempt", "source_attempt__assessment"
        )
        visible_ids = [
            rec.id
            for rec in qs
            if rec.source_attempt is None or rec.source_attempt.is_result_visible
        ]
        return qs.filter(id__in=visible_ids)

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        new_status = str(request.data.get("status", "")).upper()
        if new_status not in (LearningRecommendation.Status.COMPLETED, LearningRecommendation.Status.OPEN):
            return Response(
                {"detail": "Students may toggle status between 'OPEN' and 'COMPLETED'."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        instance.status = new_status
        instance.save(update_fields=["status", "updated_at"])
        return Response(self.get_serializer(instance).data)
