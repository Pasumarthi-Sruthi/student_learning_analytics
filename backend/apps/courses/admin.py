from django.contrib import admin

from .models import Course, Enrollment, LearningMaterial, Topic

admin.site.register(Course)
admin.site.register(Enrollment)
admin.site.register(Topic)
admin.site.register(LearningMaterial)
