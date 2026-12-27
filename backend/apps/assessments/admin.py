from django.contrib import admin

from .models import (
    Assessment,
    AssessmentAnswer,
    AssessmentAttempt,
    AssessmentRequest,
    Question,
)

admin.site.register(AssessmentRequest)
admin.site.register(Assessment)
admin.site.register(Question)
admin.site.register(AssessmentAttempt)
admin.site.register(AssessmentAnswer)
