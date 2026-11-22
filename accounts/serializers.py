from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from accounts.models import Profile
from core.serializers import StrictModelSerializer, StrictSerializer

User = get_user_model()


class RegistrationSerializer(StrictSerializer):
    username = serializers.RegexField(r"^[A-Za-z0-9_.-]{3,30}$")
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(min_length=12, max_length=128, write_only=True, trim_whitespace=False)

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("Unable to create an account with those details.")
        return value

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Unable to create an account with those details.")
        return value.strip().lower()

    def validate_password(self, value):
        candidate = User(
            username=self.initial_data.get("username", ""),
            email=self.initial_data.get("email", ""),
        )
        try:
            password_validation.validate_password(value, user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages)) from exc
        return value


class LoginSerializer(StrictSerializer):
    username = serializers.CharField(max_length=254)
    password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)


class UserSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "username", "email"]
        read_only_fields = fields


class ProfileSerializer(StrictModelSerializer):
    username = serializers.RegexField(
        r"^[A-Za-z0-9_.-]{3,30}$",
        source="user.username",
        required=False,
    )
    email = serializers.EmailField(source="user.email", max_length=254, required=False)

    class Meta:
        model = Profile
        fields = ["username", "email", "display_name", "phone"]

    def validate_username(self, value):
        query = User.objects.filter(username__iexact=value)
        if self.instance and self.instance.user_id:
            query = query.exclude(pk=self.instance.user_id)
        if query.exists():
            raise serializers.ValidationError("This username is unavailable.")
        return value

    def validate_email(self, value):
        query = User.objects.filter(email__iexact=value)
        if self.instance and self.instance.user_id:
            query = query.exclude(pk=self.instance.user_id)
        if query.exists():
            raise serializers.ValidationError("This email is unavailable.")
        return value.strip().lower()

    def update(self, instance, validated_data):
        user_data = validated_data.pop("user", {})
        for field in ("username", "email"):
            if field in user_data:
                setattr(instance.user, field, user_data[field])
        if user_data:
            instance.user.save(update_fields=list(user_data))
        return super().update(instance, validated_data)


class AvatarUploadSerializer(StrictSerializer):
    image = serializers.FileField()


class AvatarMetadataSerializer(serializers.Serializer):
    content_type = serializers.CharField()
    byte_size = serializers.IntegerField()
    created_at = serializers.DateTimeField()
