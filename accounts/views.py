import logging

from django.contrib.auth import authenticate, get_user_model, login, logout
from django.db import IntegrityError, transaction
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.forms import LoginForm, ProfileForm, RegistrationForm
from accounts.models import AvatarAsset, Profile
from accounts.services import private_avatar_path, replace_avatar, validate_avatar
from core.audit import record_event
from core.throttles import allow_form_attempt

logger = logging.getLogger(__name__)
User = get_user_model()


def register(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = RegistrationForm(request.POST or None)
    if request.method == "POST":
        if not allow_form_attempt(request, scope="register", limit=3, window_seconds=3600):
            return HttpResponse("Please try again later.", status=429)
        if form.is_valid():
            try:
                with transaction.atomic():
                    user = User.objects.create_user(
                        username=form.cleaned_data["username"],
                        email=form.cleaned_data["email"],
                        password=form.cleaned_data["password"],
                    )
                    Profile.objects.create(user=user)
            except IntegrityError:
                form.add_error(None, "Unable to create an account with those details.")
            else:
                record_event(actor=user, action="account_registered")
                return redirect("login")
    return render(request, "accounts/register.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = LoginForm(request.POST or None)
    if request.method == "POST":
        if not allow_form_attempt(request, scope="login", limit=5, window_seconds=60):
            return HttpResponseTooManyRequests("Please try again later.")
        if form.is_valid():
            identity = form.cleaned_data["username"].strip()
            username = identity
            if "@" in identity:
                account = User.objects.filter(email__iexact=identity).only("username").first()
                if account:
                    username = account.username
            user = authenticate(request, username=username, password=form.cleaned_data["password"])
            if user is None:
                record_event(action="login_failed")
                form.add_error(None, "Invalid username or password.")
            else:
                login(request, user)
                record_event(actor=user, action="login_succeeded")
                next_url = request.GET.get("next", "")
                if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                    next_url = ""
                return redirect(next_url or "home")
    return render(request, "accounts/login.html", {"form": form})


@require_POST
def logout_view(request):
    actor = request.user
    logout(request)
    record_event(actor=actor, action="logout")
    return redirect("home")


def profile(request):
    if not request.user.is_authenticated:
        return redirect("login")
    profile_obj, _ = Profile.objects.get_or_create(user=request.user)
    form = ProfileForm(
        request.POST or None,
        user=request.user,
        initial={
            "username": request.user.username,
            "email": request.user.email,
            "display_name": profile_obj.display_name,
            "phone": profile_obj.phone,
        },
    )
    if request.method == "POST" and form.is_valid():
        request.user.username = form.cleaned_data["username"]
        request.user.email = form.cleaned_data["email"]
        request.user.save(update_fields=["username", "email"])
        profile_obj.display_name = form.cleaned_data["display_name"]
        profile_obj.phone = form.cleaned_data["phone"]
        profile_obj.save(update_fields=["display_name", "phone", "updated_at"])
        return redirect("profile")
    try:
        avatar_exists = bool(profile_obj.avatar)
    except AvatarAsset.DoesNotExist:
        avatar_exists = False
    return render(
        request,
        "accounts/profile.html",
        {"form": form, "profile": profile_obj, "avatar_exists": avatar_exists},
    )


@require_POST
def upload_avatar(request):
    if not request.user.is_authenticated:
        return redirect("login")
    upload = request.FILES.get("image")
    if upload is None:
        return HttpResponse("Choose an image to upload.", status=400)
    try:
        payload, content_type, extension = validate_avatar(upload)
        replace_avatar(user=request.user, payload=payload, content_type=content_type, extension=extension)
    except Exception as exc:
        from rest_framework.exceptions import ValidationError

        if isinstance(exc, ValidationError):
            return render(
                request,
                "accounts/profile.html",
                {"upload_error": "Image could not be accepted."},
                status=400,
            )
        logger.exception("Avatar replacement failed")
        return HttpResponse("Image could not be saved.", status=400)
    return redirect("profile")


def avatar_download(request):
    if not request.user.is_authenticated:
        return HttpResponse(status=403)
    try:
        asset = AvatarAsset.objects.get(profile__user=request.user)
        file_obj = private_avatar_path(asset.storage_name).open("rb")
    except (AvatarAsset.DoesNotExist, FileNotFoundError, ValueError):
        raise Http404
    record_event(actor=request.user, action="avatar_downloaded", target=asset)
    response = FileResponse(file_obj, content_type=asset.content_type)
    response["Content-Disposition"] = 'inline; filename="avatar"'
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response
