from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django_otp.plugins.otp_totp.models import TOTPDevice

from core.audit import record_event


class Command(BaseCommand):
    help = "Remove TOTP devices for a staff account so MFA can be securely re-enrolled."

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
            raise CommandError("Only active staff accounts can have their MFA reset.")
        record_event(actor=user, action="staff_mfa_reset", target=user)
        TOTPDevice.objects.filter(user=user).delete()
        self.stdout.write(self.style.WARNING("TOTP devices removed; re-provision and confirm MFA before admin login."))
