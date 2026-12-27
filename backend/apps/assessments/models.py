from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.common.models import TimeStampedUUIDModel
from apps.courses.models import Course, Topic


class Difficulty(models.TextChoices):
    EASY = "EASY", "Easy"
    MEDIUM = "MEDIUM", "Medium"
    HARD = "HARD", "Hard"


class AssessmentRequest(TimeStampedUUIDModel):
    class Status(models.TextChoices):
        PENDING_AI = "PENDING_AI", "Pending AI Generation"
        PENDING_REVIEW = "PENDING_REVIEW", "Pending Instructor Review"
        IN_REVIEW = "IN_REVIEW", "In Review"
        PUBLISHED = "PUBLISHED", "Published"
        REJECTED = "REJECTED", "Rejected"
        GENERATION_FAILED = "GENERATION_FAILED", "AI Generation Failed"

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="assessment_requests",
    )
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="assessment_requests")
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name="assessment_requests")
    difficulty = models.CharField(max_length=15, choices=Difficulty.choices, default=Difficulty.MEDIUM)
    question_count = models.PositiveSmallIntegerField(
        default=5, validators=[MinValueValidator(3), MaxValueValidator(25)]
    )
    duration_minutes = models.PositiveSmallIntegerField(
        default=15, validators=[MinValueValidator(5), MaxValueValidator(180)]
    )
    notes = models.TextField(blank=True, default="")
    status = models.CharField(max_length=25, choices=Status.choices, default=Status.PENDING_AI, db_index=True)
    rejection_reason = models.TextField(blank=True, default="")
    ai_error = models.TextField(blank=True, default="")
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_requests",
    )

    class Meta:
        db_table = "assessment_requests"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["course", "status"]),
            models.Index(fields=["student", "status"]),
        ]

    def __str__(self):
        return f"Request by {self.student.email} - {self.topic.name} ({self.status})"


class Assessment(TimeStampedUUIDModel):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PENDING_REVIEW = "PENDING_REVIEW", "Pending Review"
        PUBLISHED = "PUBLISHED", "Published"
        ARCHIVED = "ARCHIVED", "Archived"

    class ReleaseMode(models.TextChoices):
        IMMEDIATE = "IMMEDIATE", "Immediate on Submission"
        MANUAL = "MANUAL", "Manual Instructor Release"

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="assessments")
    topic = models.ForeignKey(Topic, on_delete=models.SET_NULL, null=True, blank=True, related_name="assessments")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_assessments",
    )
    source_request = models.OneToOneField(
        AssessmentRequest,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="generated_assessment",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    difficulty = models.CharField(max_length=15, choices=Difficulty.choices, default=Difficulty.MEDIUM)
    duration_minutes = models.PositiveSmallIntegerField(
        default=15, validators=[MinValueValidator(1), MaxValueValidator(240)]
    )
    total_marks = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    passing_marks = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(Decimal("0.00"))]
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True)
    release_mode = models.CharField(
        max_length=15, choices=ReleaseMode.choices, default=ReleaseMode.IMMEDIATE
    )
    results_released = models.BooleanField(default=False)
    shuffle_questions = models.BooleanField(default=True)
    due_at = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "assessments"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["course", "status"]),
        ]

    def __str__(self):
        return f"{self.title} ({self.course.code} - {self.status})"

    def recalculate_total_marks(self, save=True):
        approved_sum = (
            self.questions.filter(review_status=Question.ReviewStatus.APPROVED)
            .aggregate(total=models.Sum("marks"))
            .get("total")
        )
        self.total_marks = approved_sum or Decimal("0.00")
        if self.passing_marks > self.total_marks:
            self.passing_marks = round(self.total_marks * Decimal("0.50"), 2)
        if save:
            self.save(update_fields=["total_marks", "passing_marks", "updated_at"])
        return self.total_marks


class Question(TimeStampedUUIDModel):
    class Source(models.TextChoices):
        AI = "AI", "AI Generated"
        MANUAL = "MANUAL", "Manual"

    class ReviewStatus(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    class OptionKey(models.TextChoices):
        A = "A", "Option A"
        B = "B", "Option B"
        C = "C", "Option C"
        D = "D", "Option D"

    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="questions")
    topic = models.ForeignKey(Topic, on_delete=models.PROTECT, related_name="questions")
    question_text = models.TextField()
    option_a = models.TextField()
    option_b = models.TextField()
    option_c = models.TextField()
    option_d = models.TextField()
    correct_option = models.CharField(max_length=1, choices=OptionKey.choices)
    explanation = models.TextField(blank=True, default="")
    difficulty = models.CharField(max_length=15, choices=Difficulty.choices, default=Difficulty.MEDIUM)
    marks = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("1.00"), validators=[MinValueValidator(Decimal("0.25"))]
    )
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.AI)
    review_status = models.CharField(
        max_length=15, choices=ReviewStatus.choices, default=ReviewStatus.DRAFT, db_index=True
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_questions",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    edited_by_instructor = models.BooleanField(default=False)

    class Meta:
        db_table = "questions"
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["assessment", "review_status"]),
            models.Index(fields=["topic"]),
        ]

    def __str__(self):
        return f"Q({self.review_status}): {self.question_text[:60]}"


class AssessmentAttempt(TimeStampedUUIDModel):
    class Status(models.TextChoices):
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        SUBMITTED = "SUBMITTED", "Submitted"
        AUTO_SUBMITTED = "AUTO_SUBMITTED", "Auto-Submitted (Time Expired)"

    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="attempts")
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="assessment_attempts",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.IN_PROGRESS, db_index=True)
    question_order = models.JSONField(default=list)
    started_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    submitted_at = models.DateTimeField(null=True, blank=True)
    obtained_marks = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    total_marks = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    is_passed = models.BooleanField(null=True, blank=True)

    class Meta:
        db_table = "assessment_attempts"
        ordering = ["-started_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["assessment", "student"], name="unique_student_assessment_attempt"
            )
        ]
        indexes = [
            models.Index(fields=["student", "status"]),
            models.Index(fields=["assessment", "status"]),
        ]

    def __str__(self):
        return f"{self.student.email} - {self.assessment.title} ({self.status})"

    @property
    def is_result_visible(self):
        if self.status == self.Status.IN_PROGRESS:
            return False
        if self.assessment.release_mode == Assessment.ReleaseMode.IMMEDIATE:
            return True
        return self.assessment.results_released


class AssessmentAnswer(models.Model):
    attempt = models.ForeignKey(AssessmentAttempt, on_delete=models.CASCADE, related_name="answers")
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="student_answers")
    selected_option = models.CharField(max_length=1, choices=Question.OptionKey.choices, null=True, blank=True)
    is_correct = models.BooleanField(null=True, blank=True)
    marks_awarded = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "assessment_answers"
        constraints = [
            models.UniqueConstraint(fields=["attempt", "question"], name="unique_attempt_question_answer")
        ]
        indexes = [
            models.Index(fields=["attempt"]),
            models.Index(fields=["question", "is_correct"]),
        ]

    def __str__(self):
        return f"Ans({self.selected_option}) on {self.question_id}"
