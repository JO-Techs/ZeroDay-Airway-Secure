from django.urls import path

from accounts.views import avatar_download, login_view, logout_view, profile, register, upload_avatar

urlpatterns = [
    path("accounts/register/", register, name="register"),
    path("accounts/login/", login_view, name="login"),
    path("accounts/logout/", logout_view, name="logout"),
    path("profile/", profile, name="profile"),
    path("avatar/", avatar_download, name="avatar-download"),
    path("avatar/upload/", upload_avatar, name="avatar-upload"),
]
