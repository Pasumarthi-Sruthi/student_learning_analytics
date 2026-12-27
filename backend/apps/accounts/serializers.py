from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import User


class UserPublicSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "role",
            "roll_number",
            "department",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "email", "role", "is_active", "created_at", "updated_at"]


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    expected_role = serializers.ChoiceField(
        choices=User.Role.choices,
        required=False,
        allow_blank=True,
        write_only=True,
    )

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        token["full_name"] = user.full_name
        return token

    def validate(self, attrs):
        expected_role = (attrs.pop("expected_role", "") or "").strip().upper()
        attrs["email"] = attrs.get("email", "").strip().lower()
        data = super().validate(attrs)
        if not self.user.is_active:
            raise serializers.ValidationError("This account is deactivated.")
        if expected_role and self.user.role != expected_role:
            raise serializers.ValidationError(
                f"This account does not have {expected_role.title()} access. Please select the correct role."
            )
        data["user"] = UserPublicSerializer(self.user).data
        return data


class ProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["full_name", "department"]


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)

    def validate_new_password(self, value):
        validate_password(value, self.context.get("request").user)
        return value


class AdminUserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, allow_blank=False)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "role",
            "roll_number",
            "department",
            "is_active",
            "password",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_email(self, value):
        return value.strip().lower()

    def validate_roll_number(self, value):
        if value is None or str(value).strip() == "":
            return None
        return str(value).strip()

    def validate(self, attrs):
        if self.instance is None and not attrs.get("password"):
            raise serializers.ValidationError({"password": "Password is required when creating a user."})
        if attrs.get("password"):
            validate_password(attrs["password"])
        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        role = validated_data.get("role", User.Role.STUDENT)
        is_staff = role == User.Role.ADMIN
        user = User.objects.create_user(password=password, is_staff=is_staff, **validated_data)
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        if "role" in validated_data:
            instance.is_staff = validated_data["role"] == User.Role.ADMIN
        if password:
            instance.set_password(password)
        instance.save()
        return instance
