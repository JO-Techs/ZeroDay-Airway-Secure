import uuid
from datetime import timedelta
from decimal import Decimal

from django.core.cache import cache
from django.db import close_old_connections, connection
from django.test import TransactionTestCase, TestCase, skipUnlessDBFeature
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from accounts.models import Profile
from accounts.security_tokens import checkout_token_digest
from bookings.models import Booking
from bookings.services import create_booking
from tests.factories import create_flight, create_user


class BookingSecurityTests(TestCase):
    def setUp(self):
        self.owner = create_user("booking-owner")
        self.other = create_user("booking-other")
        self.flight = create_flight(price=Decimal("125.50"), seats_available=8, capacity=8)
        self.owner_client = APIClient(enforce_csrf_checks=True)
        self.owner_client.force_login(self.owner)
        self.csrf_token = self.owner_client.get("/api/auth/csrf/").data["csrfToken"]
        self.checkout_token = self.register_checkout_token(self.owner_client, self.csrf_token)
        self.other_client = APIClient(enforce_csrf_checks=True)
        self.other_client.force_login(self.other)
        self.other_csrf = self.other_client.get("/api/auth/csrf/").data["csrfToken"]

    def register_checkout_token(self, client, csrf_token, token=None):
        token = token or uuid.uuid4()
        response = client.post(
            "/api/checkout/session/",
            {"checkout_token": str(token)},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertIn(response.status_code, (200, 201), response.data)
        return token

    def booking_headers(self, csrf_token, key=None):
        return {
            "HTTP_X_CSRFTOKEN": csrf_token,
            "HTTP_IDEMPOTENCY_KEY": str(key or uuid.uuid4()),
            "HTTP_X_CHECKOUT_TOKEN": str(self.checkout_token),
        }

    def test_booking_create_owner_scope_cancel_and_seat_restoration(self):
        response = self.owner_client.post(
            "/api/bookings/",
            {"flight": str(self.flight.pk), "passengers": ["Avery Traveler", "Jordan Traveler"]},
            format="json",
            **self.booking_headers(self.csrf_token),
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
        missing_checkout_token = self.owner_client.post(
            "/api/bookings/",
            {"flight": str(self.flight.pk), "passengers": ["Avery Traveler"]},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
            HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
        )
        self.assertEqual(missing_checkout_token.status_code, 400)
        response = self.owner_client.post(
            "/api/bookings/",
            {
                "flight": str(self.flight.pk),
                "passengers": ["Avery Traveler"],
                "owner": str(self.other.pk),
                "status": "CANCELLED",
                "price": "0.01",
                "total_price": "0.01",
            },
            format="json",
            **self.booking_headers(self.csrf_token),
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
            **self.booking_headers(self.csrf_token),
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
            **self.booking_headers(self.csrf_token),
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
            **self.booking_headers(self.csrf_token),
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

    def test_booking_requires_idempotency_key_and_replays_only_identical_requests(self):
        payload = {"flight": str(self.flight.pk), "passengers": ["Avery Traveler"]}
        missing_key = self.owner_client.post(
            "/api/bookings/",
            payload,
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
            HTTP_X_CHECKOUT_TOKEN=str(self.checkout_token),
        )
        self.assertEqual(missing_key.status_code, 400)
        self.assertEqual(Booking.objects.count(), 0)

        key = uuid.uuid4()
        headers = self.booking_headers(self.csrf_token, key)
        first = self.owner_client.post("/api/bookings/", payload, format="json", **headers)
        replay = self.owner_client.post("/api/bookings/", payload, format="json", **headers)
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(replay.status_code, 200, replay.data)
        self.assertEqual(replay["Idempotency-Replayed"], "true")
        self.assertEqual(first.data["id"], replay.data["id"])
        self.assertEqual(Booking.objects.count(), 1)

        conflict = self.owner_client.post(
            "/api/bookings/",
            {"flight": str(self.flight.pk), "passengers": ["Avery Different"]},
            format="json",
            **headers,
        )
        self.assertEqual(conflict.status_code, 409)
        self.flight.refresh_from_db()
        self.assertEqual(self.flight.seats_available, 7)
        self.assertEqual(first.data["total_price"], "125.50")

    def test_booking_creation_has_a_dedicated_authenticated_rate_limit(self):
        cache.clear()
        self.flight.seats_available = 11
        self.flight.capacity = 11
        self.flight.save(update_fields=["seats_available", "capacity"])
        responses = []
        for index in range(11):
            checkout_token = (
                self.checkout_token
                if index == 0
                else self.register_checkout_token(self.owner_client, self.csrf_token)
            )
            responses.append(self.owner_client.post(
                "/api/bookings/",
                {"flight": str(self.flight.pk), "passengers": ["Avery Traveler"]},
                format="json",
                HTTP_X_CSRFTOKEN=self.csrf_token,
                HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
                HTTP_X_CHECKOUT_TOKEN=str(checkout_token),
            ))
        self.assertTrue(all(response.status_code == 201 for response in responses[:10]))
        self.assertEqual(responses[10].status_code, 429)
        self.assertEqual(Booking.objects.count(), 10)

    def test_checkout_token_is_exclusive_and_expires(self):
        renewed = self.owner_client.post(
            "/api/checkout/session/",
            {"checkout_token": str(self.checkout_token)},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(renewed.status_code, 200, renewed.data)
        profile = Profile.objects.get(user=self.owner)
        self.assertEqual(profile.checkout_token_hash, checkout_token_digest(self.checkout_token))
        self.assertNotEqual(profile.checkout_token_hash, str(self.checkout_token))

        other_token = uuid.uuid4()
        conflict = self.owner_client.post(
            "/api/checkout/session/",
            {"checkout_token": str(other_token)},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(conflict.status_code, 409)

        profile = Profile.objects.get(user=self.owner)
        profile.checkout_expires_at = timezone.now() - timedelta(seconds=1)
        profile.save(update_fields=["checkout_expires_at"])
        reclaimed = self.owner_client.post(
            "/api/checkout/session/",
            {"checkout_token": str(other_token)},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(reclaimed.status_code, 201, reclaimed.data)


class BookingConcurrencyTests(TransactionTestCase):
    @skipUnlessDBFeature("has_select_for_update")
    def test_concurrent_bookings_cannot_reserve_the_last_seat_twice(self):
        import threading
        from concurrent.futures import ThreadPoolExecutor

        owner_ids = [
            create_user("concurrent-first").pk,
            create_user("concurrent-second").pk,
        ]
        checkout_tokens = [uuid.uuid4(), uuid.uuid4()]
        for user_id, token in zip(owner_ids, checkout_tokens):
            Profile.objects.create(
                user_id=user_id,
                checkout_token_hash=checkout_token_digest(token),
                checkout_expires_at=timezone.now() + timedelta(minutes=15),
            )
        flight = create_flight(seats_available=1, capacity=1)
        barrier = threading.Barrier(2)

        def reserve(index):
            close_old_connections()
            try:
                from accounts.models import User

                user_id = owner_ids[index]
                user = User.objects.get(pk=user_id)
                barrier.wait(timeout=10)
                try:
                    create_booking(
                        owner=user,
                        flight_id=flight.pk,
                        passengers=["Concurrent Traveler"],
                        idempotency_key=uuid.uuid4(),
                        checkout_token=checkout_tokens[index],
                    )
                    return "booked"
                except ValidationError:
                    return "unavailable"
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(reserve, range(2)))

        self.assertCountEqual(results, ["booked", "unavailable"])
        flight.refresh_from_db()
        self.assertEqual(flight.seats_available, 0)
        self.assertEqual(Booking.objects.filter(flight=flight).count(), 1)
