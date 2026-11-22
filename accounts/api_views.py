import logging

from django.contrib.auth import authenticate, get_user_model, login, logout
from django.db import IntegrityError, transaction
from django.http import FileResponse, Http404
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from accounts.models import AvatarAsset, Profile
from accounts.serializers import (
    AvatarUploadSerializer,
    LoginSerializer,
    ProfileSerializer,
    RegistrationSerializer,
    UserSummarySerializer,
)
from accounts.services import private_avatar_path, replace_avatar, validate_avatar
from core.audit import record_event

logger = logging.getLogger(__name__)
User = get_user_model()


class CsrfAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []

    @method_decorator(ensure_csrf_cookie)
    def get(self, request):
        return Response({"csrfToken": get_token(request)})


@method_decorator(csrf_protect, name="dispatch")
class RegistrationAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "registration"

    def post(self, request):
        serializer = RegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=data["username"],
                    email=data["email"],
                    password=data["password"],
                )
                Profile.objects.create(user=user)
        except IntegrityError:
            return Response(
                {"detail": "Unable to create an account with those details."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        record_event(actor=user, action="account_registered")
        return Response(UserSummarySerializer(user).data, status=status.HTTP_201_CREATED)


@method_decorator(csrf_protect, name="dispatch")
class LoginAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        identity = serializer.validated_data["username"].strip()
        user_name = identity
        if "@" in identity:
            user = User.objects.filter(email__iexact=identity).only("username").first()
            if user:
                user_name = user.username
        user = authenticate(
            request,
            username=user_name,
            password=serializer.validated_data["password"],
        )
        if user is None:
            record_event(action="login_failed")
            return Response({"detail": "Invalid username or password."}, status=status.HTTP_401_UNAUTHORIZED)
        login(request, user)
        record_event(actor=user, action="login_succeeded")
        return Response(UserSummarySerializer(user).data)


class LogoutAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        actor = request.user
        logout(request)
        record_event(actor=actor, action="logout")
        return Response(status=status.HTTP_204_NO_CONTENT)


class CurrentUserAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSummarySerializer(request.user).data)


class ProfileAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile, _ = Profile.objects.get_or_create(user=request.user)
        return Response(ProfileSerializer(profile).data)

    def patch(self, request):
        profile, _ = Profile.objects.get_or_create(user=request.user)
        serializer = ProfileSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class AvatarAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AvatarUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload, content_type, extension = validate_avatar(serializer.validated_data["image"])
        asset = replace_avatar(
            user=request.user,
            payload=payload,
            content_type=content_type,
            extension=extension,
        )
        return Response(
            {
                "content_type": asset.content_type,
                "byte_size": asset.byte_size,
                "created_at": asset.created_at,
            },
            status=status.HTTP_201_CREATED,
        )


class AvatarDownloadAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, user_id):
        if request.user.pk != user_id:
            raise Http404
        try:
            asset = AvatarAsset.objects.get(profile__user=request.user)
            path = private_avatar_path(asset.storage_name)
            file_obj = path.open("rb")
        except (AvatarAsset.DoesNotExist, FileNotFoundError, ValueError):
            raise Http404
        record_event(actor=request.user, action="avatar_downloaded", target=asset)
        response = FileResponse(file_obj, content_type=asset.content_type)
        response["Content-Disposition"] = 'inline; filename="avatar"'
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, no-store"
        return response
