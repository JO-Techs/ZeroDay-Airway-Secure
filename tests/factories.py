from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from accounts.models import User
from flights.models import Flight


def create_user(username="traveler", email=None, password="Harbor-Window-Transit-88!"):
    email = email or f"{username}@example.test"
    return User.objects.create_user(username=username, email=email, password=password)


def create_flight(**overrides):
    depart = timezone.now() + timedelta(days=12)
    values = {
        "flight_number": "ZD900",
        "origin": "JFK",
        "destination": "LHR",
        "depart_time": depart,
        "arrive_time": depart + timedelta(hours=7),
        "price": Decimal("425.00"),
        "capacity": 24,
        "seats_available": 24,
        "aircraft": "Airbus A350",
    }
    values.update(overrides)
    return Flight.objects.create(**values)
