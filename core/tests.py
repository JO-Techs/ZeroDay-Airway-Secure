from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from flights.models import Flight
from tests.factories import create_flight


class SeedDemoCommandTests(TestCase):
    def test_seed_adds_catalog_without_changing_existing_flights_and_is_idempotent(self):
        existing = create_flight(
            flight_number="CUS001",
            origin="SFO",
            destination="JFK",
            seats_available=12,
            capacity=20,
        )

        first_output = StringIO()
        call_command("seed_demo", stdout=first_output)
        self.assertIn("Seeded 31 flight(s)", first_output.getvalue())
        self.assertEqual(Flight.objects.count(), 32)

        existing.refresh_from_db()
        self.assertEqual(existing.origin, "SFO")
        self.assertEqual(existing.destination, "JFK")
        self.assertEqual(existing.seats_available, 12)
        self.assertEqual(existing.capacity, 20)

        second_output = StringIO()
        call_command("seed_demo", stdout=second_output)
        self.assertIn("Seeded 0 flight(s)", second_output.getvalue())
        self.assertEqual(Flight.objects.count(), 32)
