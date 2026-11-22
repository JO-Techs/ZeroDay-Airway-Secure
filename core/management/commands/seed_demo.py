from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from flights.models import Flight


class Command(BaseCommand):
    help = "Create a small set of synthetic upcoming flights when the catalog is empty."

    def handle(self, *args, **options):
        if Flight.objects.exists():
            self.stdout.write("Skipped: the flight catalog already contains data.")
            return
        now = timezone.now().replace(minute=0, second=0, microsecond=0)
        rows = [
            ("ZD101", "JFK", "LHR", now + timedelta(days=14), now + timedelta(days=14, hours=7), "Boeing 787", "850.00"),
            ("ZD204", "LHR", "JFK", now + timedelta(days=17), now + timedelta(days=17, hours=8), "Airbus A350", "790.00"),
            ("ZD305", "SFO", "NRT", now + timedelta(days=20), now + timedelta(days=21, hours=11), "Boeing 777", "1120.00"),
            ("ZD412", "NRT", "SFO", now + timedelta(days=25), now + timedelta(days=26, hours=9), "Boeing 787", "1080.00"),
        ]
        created = 0
        for number, origin, destination, depart, arrive, aircraft, price in rows:
            _, was_created = Flight.objects.get_or_create(
                flight_number=number,
                depart_time=depart,
                defaults={
                    "origin": origin,
                    "destination": destination,
                    "arrive_time": arrive,
                    "price": Decimal(price),
                    "capacity": 180,
                    "seats_available": 180,
                    "aircraft": aircraft,
                },
            )
            created += int(was_created)
        self.stdout.write(self.style.SUCCESS(f"Seeded {created} flight(s); {Flight.objects.count()} total."))
