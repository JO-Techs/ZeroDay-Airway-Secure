from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError

User = get_user_model()


class RegistrationForm(forms.Form):
    username = forms.RegexField(r"^[A-Za-z0-9_.-]{3,30}$", max_length=30)
    email = forms.EmailField(max_length=254)
    password = forms.CharField(widget=forms.PasswordInput, min_length=12, max_length=128)

    def clean_username(self):
        username = self.cleaned_data["username"]
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError("Unable to create an account with those details.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("Unable to create an account with those details.")
        return email

    def clean_password(self):
        password = self.cleaned_data["password"]
        candidate = User(
            username=self.cleaned_data.get("username", ""),
            email=self.cleaned_data.get("email", ""),
        )
        try:
            password_validation.validate_password(password, user=candidate)
        except ValidationError as exc:
            raise ValidationError(exc.messages) from exc
        return password


class LoginForm(forms.Form):
    username = forms.CharField(max_length=254)
    password = forms.CharField(widget=forms.PasswordInput, max_length=128)


class ProfileForm(forms.Form):
    username = forms.RegexField(r"^[A-Za-z0-9_.-]{3,30}$", max_length=30)
    email = forms.EmailField(max_length=254)
    display_name = forms.CharField(max_length=100, required=False)
    phone = forms.CharField(max_length=32, required=False)

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_username(self):
        value = self.cleaned_data["username"]
        if User.objects.filter(username__iexact=value).exclude(pk=self.user.pk).exists():
            raise ValidationError("This username is unavailable.")
        return value

    def clean_email(self):
        value = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=value).exclude(pk=self.user.pk).exists():
            raise ValidationError("This email is unavailable.")
        return value
