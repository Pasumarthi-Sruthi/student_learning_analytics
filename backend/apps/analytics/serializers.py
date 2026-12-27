from rest_framework import serializers

from .models import LearningRecommendation


class LearningRecommendationSerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source="course.code", read_only=True)
    course_title = serializers.CharField(source="course.title", read_only=True)
    topic_name = serializers.CharField(source="topic.name", read_only=True)
    material_title = serializers.CharField(source="material.title", read_only=True, default="")
    material_type = serializers.CharField(source="material.material_type", read_only=True, default="")
    material_url = serializers.SerializerMethodField()

    class Meta:
        model = LearningRecommendation
        fields = [
            "id",
            "course",
            "course_code",
            "course_title",
            "topic",
            "topic_name",
            "material",
            "material_title",
            "material_type",
            "material_url",
            "topic_score_percentage",
            "reason",
            "action_text",
            "priority",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "course",
            "topic",
            "material",
            "topic_score_percentage",
            "reason",
            "action_text",
            "priority",
            "created_at",
            "updated_at",
        ]

    def get_material_url(self, obj):
        if not obj.material:
            return None
        if obj.material.external_url:
            return obj.material.external_url
        if obj.material.file:
            request = self.context.get("request")
            return request.build_absolute_uri(obj.material.file.url) if request else obj.material.file.url
        return None
