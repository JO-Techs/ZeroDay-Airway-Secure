import json
import re
import uuid
from decimal import Decimal

from django.core.cache import cache
from django.test import Client, TransactionTestCase, override_settings

from bookings.models import Booking
from tests.factories import create_flight


TEST_STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}


@override_settings(STORAGES=TEST_STORAGES)
class ServerRenderedJourneyTests(TransactionTestCase):
    def setUp(self):
        cache.clear()
        self.flight = create_flight(price=Decimal("310.00"), seats_available=12, capacity=12)
        self.client = Client(enforce_csrf_checks=True)

    def csrf_token(self):
        return self.client.cookies["csrftoken"].value

    def test_register_login_book_view_download_and_cancel_trip(self):
        registration_page = self.client.get("/accounts/register/")
        self.assertEqual(registration_page.status_code, 200)
        registered = self.client.post(
            "/accounts/register/",
            {
                "csrfmiddlewaretoken": self.csrf_token(),
                "username": "web-traveler",
                "email": "web-traveler@example.test",
                "password": "Harbor-Window-Transit-88!",
            },
        )
        self.assertEqual(registered.status_code, 302)
        login_page = self.client.get("/accounts/login/")
        self.assertEqual(login_page.status_code, 200)
        self.assertContains(login_page, 'aria-label="Show password"')
        self.assertContains(login_page, 'aria-pressed="false"')
        self.assertContains(login_page, "js/password-toggle.js")
        logged_in = self.client.post(
            "/accounts/login/",
            {
                "csrfmiddlewaretoken": self.csrf_token(),
                "username": "web-traveler",
                "password": "Harbor-Window-Transit-88!",
            },
        )
        self.assertEqual(logged_in.status_code, 302)

        details = self.client.get(f"/flights/{self.flight.pk}/")
        self.assertEqual(details.status_code, 200)
        idempotency_key = re.search(
            rb'name="idempotency_key" value="([0-9a-f-]+)"',
            details.content,
        ).group(1).decode("ascii")
        checkout_token = uuid.uuid4()
        checkout = self.client.post(
            "/api/checkout/session/",
            data=json.dumps({"checkout_token": str(checkout_token)}),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=self.csrf_token(),
        )
        self.assertEqual(checkout.status_code, 201, checkout.content)
        booked = self.client.post(
            f"/flights/{self.flight.pk}/book/",
            {
                "csrfmiddlewaretoken": self.csrf_token(),
                "passenger_name": "Taylor Traveler",
                "idempotency_key": idempotency_key,
                "checkout_token": str(checkout_token),
            },
        )
        self.assertEqual(booked.status_code, 302)
        booking_id = re.search(r"/bookings/([0-9a-f-]+)/", booked["Location"]).group(1)
        booking_page = self.client.get(booked["Location"])
        self.assertEqual(booking_page.status_code, 200)
        booking = Booking.objects.get(pk=booking_id)
        self.assertEqual(booking.owner.username, "web-traveler")
        self.assertContains(booking_page, booking.booking_code)

        pass_response = self.client.get(f"/bookings/{booking_id}/boarding-pass/")
        self.assertEqual(pass_response.status_code, 200)
        self.assertTrue(pass_response["Content-Disposition"].startswith("attachment;"))
        self.assertIn(b"ZD900", b"".join(pass_response.streaming_content))
        pass_response.close()

        cancelled = self.client.post(
            f"/bookings/{booking_id}/cancel/",
            {"csrfmiddlewaretoken": self.csrf_token()},
        )
        self.assertEqual(cancelled.status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CANCELLED)
        self.flight.refresh_from_db()
        self.assertEqual(self.flight.seats_available, self.flight.capacity)

    def test_profile_and_booking_pages_require_a_signed_in_session(self):
        self.assertEqual(self.client.get("/profile/").status_code, 302)
        self.assertEqual(self.client.get("/bookings/").status_code, 302)
