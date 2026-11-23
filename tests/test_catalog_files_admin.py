import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from django.conf import settings
from django.contrib.admin.sites import AdminSite
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.cache import cache
from django.test import RequestFactory, TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import AvatarAsset
from core.models import AuditEvent
from flights.models import Review
from flights.admin import FlightAdmin
from flights.models import Flight
from tests.factories import create_flight, create_user


def image_upload(*, image_format="PNG", content_type="image/png"):
    output = io.BytesIO()
    Image.new("RGB", (16, 16), color=(12, 36, 64)).save(output, format=image_format)
    from django.core.files.uploadedfile import SimpleUploadedFile

    return SimpleUploadedFile("client-name-does-not-persist.png", output.getvalue(), content_type=content_type)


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
        self.assertEqual(dashboard.status_code, 200)
        self.assertEqual(AuditEvent.objects.filter(action="admin_dashboard_view").count(), 1)
        superuser = create_user("super-operator")
        superuser.is_staff = True
        superuser.is_superuser = True
        superuser.save(update_fields=["is_staff", "is_superuser"])
        admin_client = APIClient()
        admin_client.force_login(superuser)
        admin_home = admin_client.get("/django-admin/")
        self.assertEqual(admin_home.status_code, 200)
        self.assertEqual(admin_client.get("/django-admin/accounts/user/add/").status_code, 200)
        self.assertEqual(admin_client.get("/django-admin/flights/flight/add/").status_code, 200)
        health = staff_client.get("/api/health/")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.data, {"ok": True})
        self.assertIn("Content-Security-Policy", health)
        self.assertIn("X-Content-Type-Options", health)
        self.assertEqual(self.client.get("/avatar/import/").status_code, 404)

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
            }
        )
        inspect = subprocess.run(
            [
                sys.executable,
                "-c",
                "from django.conf import settings; print(settings.DATABASES['default']['ENGINE']); "
                "print(settings.SESSION_COOKIE_SECURE, settings.CSRF_COOKIE_SECURE, settings.DEBUG)",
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
