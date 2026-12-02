from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django_otp.plugins.otp_totp.models import TOTPDevice

from core.audit import record_event


class Command(BaseCommand):
    help = "Provision a TOTP authenticator for a staff account."

    def add_arguments(self, parser):
        parser.add_argument("username")

    @transaction.atomic
    def handle(self, *args, **options):
        user_model = get_user_model()
        try:
            user = user_model.objects.select_for_update().get(username=options["username"])
        except user_model.DoesNotExist as exc:
            raise CommandError("No account exists with that username.") from exc

        if not user.is_active or not user.is_staff:
            raise CommandError("Only active staff accounts can be provisioned for MFA.")
        if TOTPDevice.objects.filter(user=user).exists():
            raise CommandError("This account already has a TOTP device; reset it before provisioning again.")

        device = TOTPDevice.objects.create(user=user, name="staff-totp", confirmed=False)
        record_event(actor=user, action="staff_mfa_provisioned", target=user)
        self.stdout.write(self.style.WARNING("Store this provisioning URI securely; it contains the TOTP secret."))
        self.stdout.write(device.config_url)
        self.stdout.write(
            "After scanning it, run `python manage.py confirm_staff_mfa "
            f"{user.get_username()} <6-digit-code>` to activate MFA."
        )
