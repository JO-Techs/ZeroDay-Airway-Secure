from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django_otp.plugins.otp_totp.models import TOTPDevice

from core.audit import record_event


class Command(BaseCommand):
    help = "Confirm a staff member's TOTP authenticator before enabling admin access."

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("token")

    @transaction.atomic
    def handle(self, *args, **options):
        user_model = get_user_model()
        try:
            user = user_model.objects.select_for_update().get(username=options["username"])
        except user_model.DoesNotExist as exc:
            raise CommandError("No account exists with that username.") from exc

        device = TOTPDevice.objects.select_for_update().filter(
            user=user,
            name="staff-totp",
            confirmed=False,
        ).first()
        if device is None:
            raise CommandError("No pending staff TOTP device exists for this account.")
        if not device.verify_token(options["token"]):
            raise CommandError("The authenticator code is invalid or temporarily throttled.")

        device.confirmed = True
        device.save(update_fields=["confirmed"])
        record_event(actor=user, action="staff_mfa_confirmed", target=user)
        self.stdout.write(self.style.SUCCESS("Staff MFA is confirmed and enabled."))
