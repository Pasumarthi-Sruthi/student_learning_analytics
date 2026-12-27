from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.assessments.models import AssessmentAttempt
from apps.common.models import TimeStampedUUIDModel
from apps.courses.models import Course, LearningMaterial, Topic


class LearningRecommendation(TimeStampedUUIDModel):
    class Priority(models.TextChoices):
        HIGH = "HIGH", "High Priority (< 30%)"
        MEDIUM = "MEDIUM", "Medium Priority (30% - 49%)"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        COMPLETED = "COMPLETED", "Completed by Student"
        RESOLVED = "RESOLVED", "Resolved by Improved Score"

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recommendations",
    )
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="recommendations")
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name="recommendations")
    source_attempt = models.ForeignKey(
        AssessmentAttempt,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recommendations",
    )
    material = models.ForeignKey(
        LearningMaterial,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recommendations",
    )
    topic_score_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    reason = models.TextField()
    action_text = models.TextField()
    priority = models.CharField(max_length=10, choices=Priority.choices, default=Priority.MEDIUM)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.OPEN, db_index=True)

    class Meta:
        db_table = "learning_recommendations"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["student", "status"]),
            models.Index(fields=["topic"]),
        ]

    def __str__(self):
        return f"Rec({self.priority}/{self.status}) {self.student.email} - {self.topic.name}"
