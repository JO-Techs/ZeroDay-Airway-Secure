from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import Profile
from accounts.security_tokens import session_key_digest

User = get_user_model()
VALID_PASSWORD = "Harbor-Window-Transit-88!"


class AuthenticationSecurityTests(TestCase):
    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        csrf = self.client.get("/api/auth/csrf/")
        self.csrf_token = csrf.data["csrfToken"]

    def test_registration_requires_csrf_and_never_returns_or_stores_plaintext_password(self):
        payload = {
            "username": "new-traveler",
            "email": "new-traveler@example.test",
            "password": VALID_PASSWORD,
        }
        no_token_client = APIClient(enforce_csrf_checks=True)
        rejected = no_token_client.post("/api/auth/register/", payload, format="json")
        self.assertEqual(rejected.status_code, 403)

        response = self.client.post(
            "/api/auth/register/",
            payload,
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(response.status_code, 201)
        self.assertNotIn("password", response.data)
        user = User.objects.get(username="new-traveler")
        self.assertNotEqual(user.password, VALID_PASSWORD)
        self.assertTrue(user.check_password(VALID_PASSWORD))

    def test_login_requires_csrf(self):
        User.objects.create_user(username="csrf-member", email="csrf-member@example.test", password=VALID_PASSWORD)
        no_token_client = APIClient(enforce_csrf_checks=True)
        no_token_client.get("/api/auth/csrf/")
        rejected = no_token_client.post(
            "/api/auth/login/",
            {"username": "csrf-member", "password": VALID_PASSWORD},
            format="json",
        )
        self.assertEqual(rejected.status_code, 403)

    def test_login_rotates_session_and_invalid_credentials_are_uniform(self):
        User.objects.create_user(username="member", email="member@example.test", password=VALID_PASSWORD)
        session = self.client.session
        session.create()
        old_key = session.session_key

        bad_username = self.client.post(
            "/api/auth/login/",
            {"username": "missing", "password": "Wrong-Password-000"},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        bad_password = self.client.post(
            "/api/auth/login/",
            {"username": "member", "password": "Wrong-Password-000"},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(bad_username.status_code, 401)
        self.assertEqual(bad_username.data, bad_password.data)

        response = self.client.post(
            "/api/auth/login/",
            {"username": "member", "password": VALID_PASSWORD},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotEqual(self.client.session.session_key, old_key)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)

        refreshed_csrf = self.client.get("/api/auth/csrf/").data["csrfToken"]
        logout = self.client.post(
            "/api/auth/logout/",
            {},
            format="json",
            HTTP_X_CSRFTOKEN=refreshed_csrf,
        )
        self.assertEqual(logout.status_code, 204)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 403)
        self.assertEqual(Profile.objects.get(user__username="member").active_session_hash, "")

    def test_signing_in_from_another_client_expires_the_previous_session(self):
        cache.clear()
        user = User.objects.create_user(username="one-session", email="one-session@example.test", password=VALID_PASSWORD)
        first_login = self.client.post(
            "/api/auth/login/",
            {"username": user.username, "password": VALID_PASSWORD},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(first_login.status_code, 200)
        first_key = self.client.session.session_key
        self.assertEqual(Profile.objects.get(user=user).active_session_hash, session_key_digest(first_key))

        second_client = APIClient(enforce_csrf_checks=True)
        second_csrf = second_client.get("/api/auth/csrf/").data["csrfToken"]
        second_login = second_client.post(
            "/api/auth/login/",
            {"username": user.username, "password": VALID_PASSWORD},
            format="json",
            HTTP_X_CSRFTOKEN=second_csrf,
        )
        self.assertEqual(second_login.status_code, 200)
        second_key = second_client.session.session_key
        self.assertNotEqual(first_key, second_key)
        self.assertEqual(Profile.objects.get(user=user).active_session_hash, session_key_digest(second_key))

        stale_request = self.client.get("/api/auth/me/")
        self.assertEqual(stale_request.status_code, 401)
        self.assertFalse(Session.objects.filter(session_key=first_key).exists())
        self.assertEqual(second_client.get("/api/auth/me/").status_code, 200)

    def test_login_throttle_returns_429(self):
        cache.clear()
        for _ in range(5):
            response = self.client.post(
                "/api/auth/login/",
                {"username": "missing-account", "password": "Wrong-Password-000"},
                format="json",
                HTTP_X_CSRFTOKEN=self.csrf_token,
            )
            self.assertEqual(response.status_code, 401)
        response = self.client.post(
            "/api/auth/login/",
            {"username": "missing-account", "password": "Wrong-Password-000"},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(response.status_code, 429)
