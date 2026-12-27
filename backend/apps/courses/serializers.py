import os

from django.conf import settings
from rest_framework import serializers

from apps.accounts.models import User
from .material_extractor import extract_text_from_file
from .models import Course, Enrollment, LearningMaterial, Topic


class TopicSerializer(serializers.ModelSerializer):
    material_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Topic
        fields = ["id", "course", "name", "description", "order_index", "material_count", "created_at", "updated_at"]
        read_only_fields = ["id", "course", "created_at", "updated_at"]


class CourseSerializer(serializers.ModelSerializer):
    instructor_name = serializers.CharField(source="instructor.full_name", read_only=True)
    instructor_email = serializers.CharField(source="instructor.email", read_only=True)
    student_count = serializers.IntegerField(read_only=True, default=0)
    topic_count = serializers.IntegerField(read_only=True, default=0)
    material_count = serializers.IntegerField(read_only=True, default=0)
    assessment_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Course
        fields = [
            "id",
            "code",
            "title",
            "description",
            "instructor",
            "instructor_name",
            "instructor_email",
            "is_active",
            "student_count",
            "topic_count",
            "material_count",
            "assessment_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_instructor(self, value):
        if value.role != User.Role.INSTRUCTOR:
            raise serializers.ValidationError("Selected user must have the INSTRUCTOR role.")
        return value

    def validate_code(self, value):
        return value.strip().upper()


class EnrollmentSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source="student.full_name", read_only=True)
    student_email = serializers.CharField(source="student.email", read_only=True)
    student_roll_number = serializers.CharField(source="student.roll_number", read_only=True)
    course_code = serializers.CharField(source="course.code", read_only=True)
    course_title = serializers.CharField(source="course.title", read_only=True)

    class Meta:
        model = Enrollment
        fields = [
            "id",
            "student",
            "student_name",
            "student_email",
            "student_roll_number",
            "course",
            "course_code",
            "course_title",
            "status",
            "enrolled_at",
        ]
        read_only_fields = ["id", "course", "enrolled_at"]


class LearningMaterialSerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source="course.code", read_only=True)
    topic_name = serializers.CharField(source="topic.name", read_only=True, default="")
    uploaded_by_name = serializers.CharField(source="uploaded_by.full_name", read_only=True, default="")
    file_url = serializers.SerializerMethodField()
    has_extracted_text = serializers.SerializerMethodField()
    extracted_preview = serializers.SerializerMethodField()

    class Meta:
        model = LearningMaterial
        fields = [
            "id",
            "course",
            "course_code",
            "topic",
            "topic_name",
            "uploaded_by",
            "uploaded_by_name",
            "title",
            "description",
            "material_type",
            "file",
            "file_url",
            "external_url",
            "has_extracted_text",
            "extracted_preview",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "uploaded_by", "created_at", "updated_at"]
        extra_kwargs = {"file": {"write_only": False, "required": False}}

    def get_file_url(self, obj):
        if not obj.file:
            return None
        request = self.context.get("request")
        if request:
            return request.build_absolute_uri(obj.file.url)
        return obj.file.url

    def get_has_extracted_text(self, obj):
        return len((obj.extracted_text or "").strip()) >= 30

    def get_extracted_preview(self, obj):
        txt = (obj.extracted_text or "").strip()
        return txt[:280] + ("..." if len(txt) > 280 else "")

    def validate_file(self, value):
        if not value:
            return value
        ext = os.path.splitext(value.name)[1].lower()
        if ext not in settings.ALLOWED_UPLOAD_EXTENSIONS:
            raise serializers.ValidationError(
                f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(settings.ALLOWED_UPLOAD_EXTENSIONS))}"
            )
        max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        if value.size > max_bytes:
            raise serializers.ValidationError(f"File exceeds maximum size of {settings.MAX_UPLOAD_SIZE_MB} MB.")
        return value

    def validate(self, attrs):
        course = attrs.get("course") or getattr(self.instance, "course", None)
        topic = attrs.get("topic")
        if topic and course and topic.course_id != course.id:
            raise serializers.ValidationError({"topic": "Selected topic does not belong to this course."})

        material_type = attrs.get("material_type", getattr(self.instance, "material_type", "PDF"))
        uploaded_file = attrs.get("file")
        external_url = attrs.get("external_url")

        if self.instance is None:
            if material_type == LearningMaterial.MaterialType.LINK and not external_url:
                raise serializers.ValidationError({"external_url": "URL is required for link materials."})
            if material_type != LearningMaterial.MaterialType.LINK and not uploaded_file:
                raise serializers.ValidationError({"file": "A file upload is required for this material type."})
        return attrs

    def create(self, validated_data):
        uploaded_file = validated_data.get("file")
        if uploaded_file:
            ext = os.path.splitext(uploaded_file.name)[1].lower()
            ext_map = {
                ".pdf": LearningMaterial.MaterialType.PDF,
                ".txt": LearningMaterial.MaterialType.TXT,
                ".docx": LearningMaterial.MaterialType.DOCX,
            }
            if ext in ext_map:
                validated_data["material_type"] = ext_map[ext]
            validated_data["extracted_text"] = extract_text_from_file(uploaded_file)
        return super().create(validated_data)

    def update(self, instance, validated_data):
        uploaded_file = validated_data.get("file")
        if uploaded_file:
            validated_data["extracted_text"] = extract_text_from_file(uploaded_file)
        return super().update(instance, validated_data)
