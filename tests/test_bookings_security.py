from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from bookings.models import Booking
from tests.factories import create_flight, create_user


class BookingSecurityTests(TestCase):
    def setUp(self):
        self.owner = create_user("booking-owner")
        self.other = create_user("booking-other")
        self.flight = create_flight(price=Decimal("125.50"), seats_available=8, capacity=8)
        self.owner_client = APIClient(enforce_csrf_checks=True)
        self.owner_client.force_login(self.owner)
        self.csrf_token = self.owner_client.get("/api/auth/csrf/").data["csrfToken"]
        self.other_client = APIClient(enforce_csrf_checks=True)
        self.other_client.force_login(self.other)
        self.other_csrf = self.other_client.get("/api/auth/csrf/").data["csrfToken"]

    def test_booking_create_owner_scope_cancel_and_seat_restoration(self):
        response = self.owner_client.post(
            "/api/bookings/",
            {"flight": str(self.flight.pk), "passengers": ["Avery Traveler", "Jordan Traveler"]},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(response.status_code, 201, response.data)
        booking_id = response.data["id"]
        self.assertEqual(response.data["total_price"], "251.00")
        self.assertNotIn("owner", response.data)
        self.flight.refresh_from_db()
        self.assertEqual(self.flight.seats_available, 6)

        booking = Booking.objects.get(pk=booking_id)
        self.assertEqual(booking.owner, self.owner)
        self.assertEqual(booking.passengers.count(), 2)
        self.assertEqual(self.owner_client.get(f"/api/bookings/{booking_id}/").status_code, 200)
        self.assertEqual(self.other_client.get(f"/api/bookings/{booking_id}/").status_code, 404)

        denied_cancel = self.other_client.post(
            f"/api/bookings/{booking_id}/cancel/",
            {},
            format="json",
            HTTP_X_CSRFTOKEN=self.other_csrf,
        )
        self.assertEqual(denied_cancel.status_code, 404)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CONFIRMED)

        cancelled = self.owner_client.post(
            f"/api/bookings/{booking_id}/cancel/",
            {},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(cancelled.status_code, 200, cancelled.data)
        self.assertEqual(cancelled.data["status"], Booking.Status.CANCELLED)
        self.flight.refresh_from_db()
        self.assertEqual(self.flight.seats_available, 8)

        repeated = self.owner_client.post(
            f"/api/bookings/{booking_id}/cancel/",
            {},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(repeated.status_code, 400)
        self.flight.refresh_from_db()
        self.assertEqual(self.flight.seats_available, 8)

    def test_csrf_and_unknown_fields_prevent_booking_mutation(self):
        no_csrf = self.owner_client.post(
            "/api/bookings/",
            {"flight": str(self.flight.pk), "passengers": ["Avery Traveler"]},
            format="json",
        )
        self.assertEqual(no_csrf.status_code, 403)
        response = self.owner_client.post(
            "/api/bookings/",
            {
                "flight": str(self.flight.pk),
                "passengers": ["Avery Traveler"],
                "owner": str(self.other.pk),
                "status": "CANCELLED",
            },
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Booking.objects.count(), 0)
        self.flight.refresh_from_db()
        self.assertEqual(self.flight.seats_available, 8)

    def test_booking_rejects_over_capacity_and_past_departures_without_partial_writes(self):
        response = self.owner_client.post(
            "/api/bookings/",
            {"flight": str(self.flight.pk), "passengers": ["Avery One", "Avery Two"] * 5},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(response.status_code, 400)
        past = create_flight(
            flight_number="ZD901",
            depart_time=timezone.now() - timedelta(days=1),
            arrive_time=timezone.now() - timedelta(hours=17),
        )
        response = self.owner_client.post(
            "/api/bookings/",
            {"flight": str(past.pk), "passengers": ["Avery Traveler"]},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Booking.objects.count(), 0)
        past.refresh_from_db()
        self.assertEqual(past.seats_available, past.capacity)

    def test_boarding_pass_is_owner_scoped_and_attachment_only(self):
        created = self.owner_client.post(
            "/api/bookings/",
            {"flight": str(self.flight.pk), "passengers": ["Avery Traveler"]},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(created.status_code, 201)
        booking_id = created.data["id"]
        denied = self.other_client.get(f"/api/boarding-pass/{booking_id}/")
        self.assertEqual(denied.status_code, 404)
        allowed = self.owner_client.get(f"/api/boarding-pass/{booking_id}/")
        self.assertEqual(allowed.status_code, 200)
        self.assertTrue(allowed["Content-Disposition"].startswith("attachment;"))
        self.assertIn("nosniff", allowed["X-Content-Type-Options"])
        self.assertIn(b"ZD900", b"".join(allowed.streaming_content))
