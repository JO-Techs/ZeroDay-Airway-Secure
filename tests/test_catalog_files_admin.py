import io
import uuid
import os
from ipaddress import ip_network
import subprocess
import sys
import tempfile
from io import StringIO
from pathlib import Path

from django.conf import settings
from django.contrib.admin.sites import AdminSite
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import DatabaseError, connection, transaction
from django.test import Client, RequestFactory, TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from django_otp.oath import TOTP
from django_otp.plugins.otp_totp.models import TOTPDevice
from cryptography.fernet import Fernet
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import AvatarAsset, Profile
from bookings.models import Booking, Passenger
from core.audit import record_event
from core.models import AuditEvent
from flights.models import Review
from flights.admin import FlightAdmin
from flights.models import Flight
from tests.factories import create_flight, create_user


TEST_STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}


def image_upload(*, image_format="PNG", content_type="image/png"):
    output = io.BytesIO()
    Image.new("RGB", (16, 16), color=(12, 36, 64)).save(output, format=image_format)
    from django.core.files.uploadedfile import SimpleUploadedFile

    return SimpleUploadedFile("client-name-does-not-persist.png", output.getvalue(), content_type=content_type)


@override_settings(STORAGES=TEST_STORAGES)
class FlightAndReviewTests(TestCase):
    def setUp(self):
        self.flight = create_flight()
        self.user = create_user("reviewer")
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.force_login(self.user)
        self.csrf_token = self.client.get("/api/auth/csrf/").data["csrfToken"]

    def test_public_search_details_and_validated_review_lifecycle(self):
        public = APIClient()
        search = public.get("/api/flights/?origin=jfk&destination=lhr")
        self.assertEqual(search.status_code, 200)
        self.assertEqual(len(search.data["results"]), 1)
        self.assertEqual(public.get(f"/api/flights/{self.flight.pk}/").status_code, 200)
        self.assertEqual(public.get("/api/flights/?unexpected=value").status_code, 400)
        self.assertEqual(public.get("/api/flights/?origin=JFK&destination=JFK").status_code, 400)
        self.assertEqual(public.get("/api/flights/?date=not-a-date").status_code, 400)

        invalid = self.client.post(
            f"/api/flights/{self.flight.pk}/reviews/",
            {"rating": 6, "text": "Not a valid rating"},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(Review.objects.count(), 0)
        extra_owner = self.client.post(
            f"/api/flights/{self.flight.pk}/reviews/",
            {"rating": 5, "text": "A calm and comfortable flight.", "owner": "forged"},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(extra_owner.status_code, 400)
        created = self.client.post(
            f"/api/flights/{self.flight.pk}/reviews/",
            {"rating": 5, "text": "A calm and comfortable flight."},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(Review.objects.get().owner, self.user)
        detail = public.get(f"/api/flights/{self.flight.pk}/")
        self.assertEqual(detail.data["reviews"][0]["text"], "A calm and comfortable flight.")

    def test_main_templates_render_the_search_details_and_information_pages(self):
        public = APIClient()
        self.assertEqual(public.get("/").status_code, 200)
        self.assertEqual(public.get("/search/").status_code, 200)
        self.assertEqual(public.get(f"/flights/{self.flight.pk}/").status_code, 200)
        self.assertEqual(public.get("/challenges/").status_code, 200)


class AvatarAndPlatformTests(TransactionTestCase):
    def setUp(self):
        cache.clear()
        self.user = create_user("avatar-owner")
        self.other = create_user("avatar-other")
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.force_login(self.user)
        self.csrf_token = self.client.get("/api/auth/csrf/").data["csrfToken"]
        self.other_client = APIClient()
        self.other_client.force_login(self.other)

    def test_avatar_upload_rejects_invalid_bytes_preserves_previous_and_is_private(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                upload = self.client.post(
                    "/api/avatar/",
                    {"image": image_upload()},
                    format="multipart",
                    HTTP_X_CSRFTOKEN=self.csrf_token,
                )
                self.assertEqual(upload.status_code, 201, upload.data)
                asset = AvatarAsset.objects.get(profile__user=self.user)
                self.assertNotIn("client-name", asset.storage_name)
                stored_path = Path(settings.MEDIA_ROOT) / "avatars" / asset.storage_name
                self.assertTrue(stored_path.exists())

                invalid = self.client.post(
                    "/api/avatar/",
                    {
                        "image": SimpleUploadedFile(
                            "picture.png", b"not an image", content_type="image/png"
                        )
                    },
                    format="multipart",
                    HTTP_X_CSRFTOKEN=self.csrf_token,
                )
                self.assertEqual(invalid.status_code, 400)
                asset.refresh_from_db()
                self.assertTrue(stored_path.exists())

                oversized = self.client.post(
                    "/api/avatar/",
                    {
                        "image": SimpleUploadedFile(
                            "large.png",
                            b"x" * (2 * 1024 * 1024 + 1),
                            content_type="image/png",
                        )
                    },
                    format="multipart",
                    HTTP_X_CSRFTOKEN=self.csrf_token,
                )
                self.assertEqual(oversized.status_code, 400)
                asset.refresh_from_db()
                self.assertTrue(stored_path.exists())

                denied = self.other_client.get(f"/api/avatar/{self.user.pk}/")
                self.assertEqual(denied.status_code, 404)
                allowed = self.client.get(f"/api/avatar/{self.user.pk}/")
                self.assertEqual(allowed.status_code, 200)
                self.assertEqual(allowed["X-Content-Type-Options"], "nosniff")
                self.assertTrue(b"".join(allowed.streaming_content).startswith(b"\x89PNG\r\n\x1a\n"))
                allowed.close()

    def test_admin_requires_staff_and_records_access_and_health_is_minimal(self):
        denied = self.client.get("/api/admin/dashboard/")
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(AuditEvent.objects.filter(action="admin_dashboard_view").count(), 0)
        staff = create_user("operations", password="Harbor-Window-Transit-88!")
        staff.is_staff = True
        staff.save(update_fields=["is_staff"])
        staff_client = APIClient()
        staff_client.force_login(staff)
        dashboard = staff_client.get("/api/admin/dashboard/")
        self.assertEqual(dashboard.status_code, 403)
        self.assertEqual(AuditEvent.objects.filter(action="admin_dashboard_view").count(), 0)

        superuser = create_user("super-operator")
        superuser.is_staff = True
        superuser.is_superuser = True
        superuser.save(update_fields=["is_staff", "is_superuser"])
        device = TOTPDevice.objects.create(user=superuser, name="test-authenticator", confirmed=True)
        unverified_client = APIClient()
        unverified_client.force_login(superuser)
        self.assertNotEqual(unverified_client.get("/django-admin/accounts/user/add/").status_code, 200)

        admin_client = Client(enforce_csrf_checks=True)
        login_page = admin_client.get("/django-admin/login/?next=/django-admin/")
        self.assertEqual(login_page.status_code, 200)
        csrf = admin_client.cookies[settings.CSRF_COOKIE_NAME].value
        token = TOTP(device.bin_key, device.step, device.t0, device.digits, device.drift).token()
        logged_in = admin_client.post(
            "/django-admin/login/?next=/django-admin/",
            {
                "csrfmiddlewaretoken": csrf,
                "username": superuser.username,
                "password": "Harbor-Window-Transit-88!",
                "otp_device": device.persistent_id,
                "otp_token": str(token),
                "next": "/django-admin/",
            },
        )
        self.assertEqual(logged_in.status_code, 302, logged_in.content)
        admin_home = admin_client.get("/django-admin/")
        self.assertEqual(admin_home.status_code, 200)
        self.assertEqual(admin_client.get("/django-admin/accounts/user/add/").status_code, 200)
        self.assertEqual(admin_client.get("/django-admin/flights/flight/add/").status_code, 200)
        dashboard = admin_client.get("/api/admin/dashboard/")
        self.assertEqual(dashboard.status_code, 200, dashboard.content)
        self.assertEqual(AuditEvent.objects.filter(action="admin_dashboard_view").count(), 1)
        health = staff_client.get("/api/health/")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.data, {"ok": True})
        self.assertIn("Content-Security-Policy", health)
        self.assertIn("frame-ancestors 'none'", health["Content-Security-Policy"])
        self.assertEqual(health["X-Frame-Options"], "DENY")
        self.assertIn("X-Content-Type-Options", health)
        self.assertEqual(self.client.get("/avatar/import/").status_code, 404)

    def test_admin_ip_allowlist_ignores_spoofed_forwarded_headers(self):
        with override_settings(ADMIN_IP_ALLOWLIST=(ip_network("10.20.0.0/16"),)):
            blocked = self.client.get(
                "/django-admin/",
                REMOTE_ADDR="127.0.0.1",
                HTTP_X_FORWARDED_FOR="10.20.1.25",
            )
        self.assertEqual(blocked.status_code, 403)

    def test_staff_flight_admin_mutation_is_audited(self):
        staff = create_user("flight-operator")
        staff.is_staff = True
        staff.save(update_fields=["is_staff"])
        request = RequestFactory().post("/django-admin/flights/flight/")
        request.user = staff
        flight = create_flight(flight_number="ZD915")
        FlightAdmin(Flight, AdminSite()).save_model(request, flight, form=None, change=True)
        self.assertTrue(
            AuditEvent.objects.filter(
                actor=staff,
                action="admin_flight_updated",
                target_id=flight.pk,
            ).exists()
        )

    def test_profile_is_self_scoped_and_production_database_rejects_sqlite(self):
        profile = self.client.get("/api/profile/")
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.data["username"], self.user.username)
        denied_patch = self.client.patch(
            "/api/profile/",
            {"is_staff": True},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(denied_patch.status_code, 400)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_staff)
        self.assertFalse(settings.SESSION_COOKIE_SECURE)
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertTrue(settings.CSRF_COOKIE_HTTPONLY)

    def test_production_settings_require_tls_postgres_and_secure_cookies(self):
        project_root = str(Path(__file__).resolve().parents[1])
        base_env = os.environ.copy()
        base_env.update(
            {
                "APP_ENV": "production",
                "DJANGO_DEBUG": "False",
                "DJANGO_SECRET_KEY": "production-validation-key-not-for-deployment-" + ("x" * 20),
                "DJANGO_ALLOWED_HOSTS": "airways.example.test",
                "CSRF_TRUSTED_ORIGINS": "https://airways.example.test",
                "DATABASE_URL": "postgresql://app:password@db.example.test/airways?sslmode=require",
                "PII_ENCRYPTION_KEY": Fernet.generate_key().decode("ascii"),
                "ADMIN_IP_ALLOWLIST": "10.0.0.0/8",
            }
        )
        inspect = subprocess.run(
            [
                sys.executable,
                "-c",
                "from django.conf import settings; print(settings.DATABASES['default']['ENGINE']); "
                "print(settings.SESSION_COOKIE_SECURE, settings.CSRF_COOKIE_SECURE, settings.DEBUG); "
                "print(settings.SESSION_COOKIE_NAME, settings.CSRF_COOKIE_NAME, settings.SECURE_HSTS_SECONDS)",
            ],
            cwd=project_root,
            env=base_env,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(inspect.returncode, 0, inspect.stderr)
        self.assertIn("django.db.backends.postgresql", inspect.stdout)
        self.assertIn("True True False", inspect.stdout)
        self.assertIn("__Host-sessionid __Host-csrftoken 31536000", inspect.stdout)

        base_env["DATABASE_URL"] = "sqlite:///not-allowed.db"
        rejected = subprocess.run(
            [sys.executable, "-c", "from django.conf import settings; print(settings.DATABASES)"],
            cwd=project_root,
            env=base_env,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("PostgreSQL", rejected.stderr)

        base_env["DATABASE_URL"] = "postgresql://app:samplepass@db.example.test/airways?sslmode=require"
        base_env["DJANGO_SECRET_KEY"] = "A" * 64
        weak_secret = subprocess.run(
            [sys.executable, "-c", "from django.conf import settings; print(settings.SECRET_KEY)"],
            cwd=project_root,
            env=base_env,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertNotEqual(weak_secret.returncode, 0)
        self.assertIn("randomly generated", weak_secret.stderr)


class SensitiveDataAndAuditTests(TestCase):
    def test_staff_totp_requires_explicit_confirmation(self):
        staff = create_user("mfa-enrollment")
        staff.is_staff = True
        staff.save(update_fields=["is_staff"])
        output = StringIO()
        call_command("provision_staff_mfa", staff.username, stdout=output)
        device = TOTPDevice.objects.get(user=staff, name="staff-totp")
        self.assertFalse(device.confirmed)
        token = TOTP(device.bin_key, device.step, device.t0, device.digits, device.drift).token()

        call_command("confirm_staff_mfa", staff.username, str(token), stdout=StringIO())
        device.refresh_from_db()
        self.assertTrue(device.confirmed)
        self.assertTrue(AuditEvent.objects.filter(actor=staff, action="staff_mfa_confirmed").exists())

    def test_profile_phone_and_passenger_name_are_encrypted_in_storage(self):
        user = create_user("private-data-owner")
        phone = "+1-555-010-2040"
        passenger_name = "Morgan Sensitive"
        profile = Profile.objects.create(user=user, phone=phone)
        flight = create_flight()
        booking = Booking.objects.create(
            owner=user,
            flight=flight,
            booking_code="SAFEBOOKING1",
            total_price="425.00",
            idempotency_key=uuid.uuid4(),
        )
        passenger = Passenger.objects.create(booking=booking, full_name=passenger_name)

        with connection.cursor() as cursor:
            cursor.execute("SELECT phone FROM accounts_profile WHERE id = %s", [profile.pk.hex])
            stored_phone = cursor.fetchone()[0]
            cursor.execute("SELECT full_name FROM bookings_passenger WHERE id = %s", [passenger.pk.hex])
            stored_name = cursor.fetchone()[0]

        self.assertNotIn(phone, stored_phone)
        self.assertNotIn(passenger_name, stored_name)
        self.assertEqual(Profile.objects.get(pk=profile.pk).phone, phone)
        self.assertEqual(Passenger.objects.get(pk=passenger.pk).full_name, passenger_name)

    def test_audit_events_are_immutable_through_model_and_queryset_apis(self):
        user = create_user("audit-subject")
        event = record_event(actor=user, action="audit_test")
        with self.assertRaises(TypeError):
            event.action = "rewritten"
            event.save()
        with self.assertRaises(TypeError):
            AuditEvent.objects.filter(pk=event.pk).update(action="rewritten")
        with self.assertRaises(TypeError):
            event.delete()

    def test_postgresql_enforces_audit_event_immutability_in_database(self):
        if connection.vendor != "postgresql":
            self.skipTest("Database trigger is installed only on PostgreSQL.")
        event = record_event(action="audit_trigger_test")
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "UPDATE core_auditevent SET action = %s WHERE id = %s",
                        ["rewritten", event.pk],
                    )
