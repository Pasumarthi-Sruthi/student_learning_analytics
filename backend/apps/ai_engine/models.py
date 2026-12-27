from django.conf import settings
from django.db import models

from apps.assessments.models import Assessment, AssessmentRequest
from apps.common.models import TimeStampedUUIDModel


class AIGenerationLog(TimeStampedUUIDModel):
    class Status(models.TextChoices):
        SUCCESS = "SUCCESS", "Success"
        PARTIAL = "PARTIAL", "Partial"
        FAILED = "FAILED", "Failed"

    assessment = models.ForeignKey(
        Assessment, on_delete=models.SET_NULL, null=True, blank=True, related_name="ai_logs"
    )
    request = models.ForeignKey(
        AssessmentRequest, on_delete=models.SET_NULL, null=True, blank=True, related_name="ai_logs"
    )
    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="ai_logs"
    )
    provider = models.CharField(max_length=50)
    model_name = models.CharField(max_length=100)
    prompt_snapshot = models.TextField(blank=True, default="")
    raw_response = models.TextField(blank=True, default="")
    parsed_count = models.PositiveSmallIntegerField(default=0)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SUCCESS)
    error_message = models.TextField(blank=True, default="")
    latency_ms = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "ai_generation_logs"
        ordering = ["-created_at"]

    def __str__(self):
        return f"AI Log ({self.provider}/{self.model_name}) - {self.status} [{self.parsed_count} Qs]"
