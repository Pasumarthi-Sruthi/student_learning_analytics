import os
import uuid

from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedUUIDModel


def material_upload_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f"materials/{instance.course_id}/{uuid.uuid4().hex}{ext}"


class Course(TimeStampedUUIDModel):
    code = models.CharField(max_length=30, unique=True, db_index=True)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    instructor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="instructed_courses",
        limit_choices_to={"role": "INSTRUCTOR"},
    )
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "courses"
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} - {self.title}"


class Enrollment(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        DROPPED = "DROPPED", "Dropped"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="enrollments",
        limit_choices_to={"role": "STUDENT"},
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="enrollments",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    enrolled_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "enrollments"
        ordering = ["-enrolled_at"]
        constraints = [
            models.UniqueConstraint(fields=["student", "course"], name="unique_student_course_enrollment")
        ]
        indexes = [
            models.Index(fields=["student", "status"]),
            models.Index(fields=["course", "status"]),
        ]

    def __str__(self):
        return f"{self.student.email} -> {self.course.code} ({self.status})"


class Topic(TimeStampedUUIDModel):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="topics")
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True, default="")
    order_index = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "topics"
        ordering = ["order_index", "name"]
        constraints = [
            models.UniqueConstraint(fields=["course", "name"], name="unique_course_topic_name")
        ]

    def __str__(self):
        return f"{self.course.code}: {self.name}"


class LearningMaterial(TimeStampedUUIDModel):
    class MaterialType(models.TextChoices):
        PDF = "PDF", "PDF Document"
        TXT = "TXT", "Text Notes"
        DOCX = "DOCX", "Word Document"
        LINK = "LINK", "External Link"

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="materials")
    topic = models.ForeignKey(
        Topic,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="materials",
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="uploaded_materials",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    material_type = models.CharField(max_length=10, choices=MaterialType.choices, default=MaterialType.PDF)
    file = models.FileField(upload_to=material_upload_path, null=True, blank=True)
    external_url = models.URLField(max_length=500, null=True, blank=True)
    extracted_text = models.TextField(blank=True, default="")

    class Meta:
        db_table = "learning_materials"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["course", "topic"]),
        ]

    def __str__(self):
        return f"{self.title} ({self.course.code})"
