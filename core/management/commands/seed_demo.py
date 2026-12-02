from datetime import datetime, time, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from flights.models import Flight


class Command(BaseCommand):
    help = "Add synthetic upcoming flights without changing existing catalog data."

    def handle(self, *args, **options):
        today = timezone.localdate()
        week_start = today - timedelta(days=today.weekday())
        schedule_start = timezone.make_aware(datetime.combine(week_start, time.min))
        rows = [
            ("ZD101", "JFK", "LHR", 7, 19, 7, "Boeing 787", "850.00", 180, 42),
            ("ZD102", "JFK", "CDG", 8, 14, 8, "Airbus A350", "940.00", 300, 17),
            ("ZD103", "JFK", "LAX", 10, 9, 6, "Boeing 777", "420.00", 250, 8),
            ("ZD104", "JFK", "DXB", 12, 21, 13, "Airbus A380", "1025.00", 400, 91),
            ("ZD204", "LHR", "JFK", 14, 11, 8, "Airbus A350", "790.00", 300, 45),
            ("ZD205", "LHR", "CDG", 9, 8, 2, "Airbus A320", "180.00", 160, 12),
            ("ZD206", "LHR", "DXB", 15, 13, 7, "Boeing 787", "615.00", 220, 7),
            ("ZD207", "LHR", "SIN", 17, 20, 13, "Boeing 787", "985.00", 240, 63),
            ("ZD305", "SFO", "NRT", 20, 9, 11, "Boeing 777", "1120.00", 300, 30),
            ("ZD306", "SFO", "SEA", 8, 10, 3, "Airbus A220", "210.00", 130, 5),
            ("ZD307", "SFO", "JFK", 11, 16, 6, "Boeing 777", "475.00", 250, 22),
            ("ZD308", "SFO", "YVR", 19, 12, 3, "Airbus A220", "190.00", 130, 6),
            ("ZD412", "NRT", "SFO", 25, 10, 9, "Boeing 787", "1080.00", 240, 45),
            ("ZD413", "NRT", "SIN", 13, 17, 7, "Boeing 787", "480.00", 220, 15),
            ("ZD414", "NRT", "HKG", 16, 8, 5, "Airbus A320", "320.00", 160, 9),
            ("ZD415", "NRT", "SYD", 22, 21, 9, "Boeing 777", "780.00", 300, 51),
            ("ZD501", "DXB", "LHR", 7, 4, 7, "Airbus A380", "720.00", 400, 18),
            ("ZD502", "DXB", "SIN", 9, 22, 7, "Airbus A350", "530.00", 300, 75),
            ("ZD503", "DXB", "BOM", 12, 15, 3, "Airbus A320", "250.00", 160, 8),
            ("ZD601", "CDG", "JFK", 10, 11, 8, "Boeing 777", "925.00", 300, 40),
            ("ZD602", "CDG", "FCO", 8, 18, 2, "Airbus A320", "190.00", 160, 22),
            ("ZD603", "CDG", "AMS", 12, 9, 2, "Airbus A220", "150.00", 130, 0),
            ("ZD604", "CDG", "HND", 18, 22, 12, "Boeing 787", "1090.00", 240, 1),
            ("ZD701", "SYD", "AKL", 11, 13, 3, "Airbus A220", "240.00", 130, 12),
            ("ZD702", "SIN", "KUL", 13, 7, 1, "Boeing 737", "130.00", 180, 55),
            ("ZD703", "SIN", "NRT", 16, 12, 7, "Boeing 787", "495.00", 240, 5),
            ("ZD704", "SIN", "LHR", 20, 23, 14, "Airbus A350", "990.00", 300, 31),
            ("ZD801", "BOM", "DXB", 9, 6, 3, "Boeing 737", "230.00", 180, 14),
            ("ZD802", "BOM", "SIN", 21, 18, 6, "Airbus A330", "410.00", 260, 37),
            ("ZD901", "YYZ", "JFK", 15, 7, 2, "Airbus A220", "205.00", 130, 0),
            ("ZD902", "YYZ", "LHR", 23, 20, 7, "Boeing 787", "810.00", 240, 26),
        ]

        created = 0
        for number, origin, destination, day, hour, duration, aircraft, price, capacity, seats in rows:
            depart = schedule_start + timedelta(days=day, hours=hour)
            _, was_created = Flight.objects.get_or_create(
                flight_number=number,
                depart_time=depart,
                defaults={
                    "origin": origin,
                    "destination": destination,
                    "arrive_time": depart + timedelta(hours=duration),
                    "price": Decimal(price),
                    "capacity": capacity,
                    "seats_available": seats,
                    "aircraft": aircraft,
                },
            )
            created += int(was_created)

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {created} flight(s); {Flight.objects.count()} total. "
                "Existing flight records were left unchanged."
            )
        )
