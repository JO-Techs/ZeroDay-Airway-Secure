from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import Profile
from bookings.models import Passenger


class Command(BaseCommand):
    help = "Re-encrypt stored profile phone numbers and passenger names with the active PII key."

    def handle(self, *args, **options):
        updated = 0
        with transaction.atomic():
            for profile in Profile.objects.iterator(chunk_size=500):
                if profile.phone:
                    profile.save(update_fields=["phone"])
                    updated += 1
            for passenger in Passenger.objects.iterator(chunk_size=500):
                if passenger.full_name:
                    passenger.save(update_fields=["full_name"])
                    updated += 1
        self.stdout.write(f"Re-encrypted {updated} sensitive field(s).")
