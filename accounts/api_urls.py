from django.urls import path

from accounts.api_views import (
    AvatarAPIView,
    AvatarDownloadAPIView,
    CsrfAPIView,
    CurrentUserAPIView,
    LoginAPIView,
    LogoutAPIView,
    ProfileAPIView,
    RegistrationAPIView,
)

urlpatterns = [
    path("auth/csrf/", CsrfAPIView.as_view(), name="api-csrf"),
    path("auth/register/", RegistrationAPIView.as_view(), name="api-register"),
    path("auth/login/", LoginAPIView.as_view(), name="api-login"),
    path("auth/logout/", LogoutAPIView.as_view(), name="api-logout"),
    path("auth/me/", CurrentUserAPIView.as_view(), name="api-me"),
    path("profile/", ProfileAPIView.as_view(), name="api-profile"),
    path("avatar/", AvatarAPIView.as_view(), name="api-avatar-upload"),
    path("avatar/<uuid:user_id>/", AvatarDownloadAPIView.as_view(), name="api-avatar-download"),
]
