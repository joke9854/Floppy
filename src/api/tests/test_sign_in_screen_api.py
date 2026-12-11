"""The web's account pages (v2 P4-P5): sign-in switches, sign-up, inactive accounts.

The web signs up and signs in through allauth's headless routes, as /login
does since P3-B; the sign-in screen read says what Django's login.html shows.
"""

import json
from http import HTTPStatus as HTTP  # noqa: N814
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from api.tests.test_session_bridge import PASSWORD, _csrf_client
from app import login_wall

SIGNUP_URL = "/_allauth/browser/v1/auth/signup"
LOGIN_URL = "/_allauth/browser/v1/auth/login"


def _post(client, url, body):
    return client.post(url, json.dumps(body), content_type="application/json", **client.csrf_header)


class PublicFooterTests(TestCase):
    """GET /api/v1/public/footer/ answers signed out with base_public.html's credit."""

    @override_settings(FORK_OWNER_NAME="someone", FORK_OWNER_URL="https://github.com/someone")
    def test_names_and_links_the_fork_owner(self):
        response = self.client.get(reverse("api_public_footer"))
        self.assertEqual(response.status_code, HTTP.OK)
        self.assertEqual(
            response.json(),
            {"fork_owner_name": "someone", "fork_owner_url": "https://github.com/someone"},
        )

    @override_settings(FORK_OWNER_NAME=None, FORK_OWNER_URL="")
    def test_sends_null_when_no_owner_is_configured(self):
        response = self.client.get(reverse("api_public_footer"))
        self.assertEqual(response.json(), {"fork_owner_name": None, "fork_owner_url": None})


class SignInScreenTests(TestCase):
    """GET /api/v1/auth/sign-in/screen/ answers signed out with login.html's switches."""

    def setUp(self):
        cache.set(login_wall.CACHE_KEY, ["https://image.tmdb.org/t/p/w342/wall.jpg"], 60)
        self.addCleanup(cache.delete, login_wall.CACHE_KEY)

    def _screen(self):
        response = _csrf_client().get(reverse("api_sign_in_screen"))
        self.assertEqual(response.status_code, HTTP.OK, response.content[:300])
        return response.json()

    def test_a_fresh_install_opens_sign_up_for_its_first_account(self):
        get_user_model().objects.create_user(username="demo", password=PASSWORD, is_demo=True)

        screen = self._screen()

        self.assertTrue(screen["first_run"])
        self.assertTrue(screen["signup_open"])
        self.assertEqual(screen["providers"], [])
        self.assertFalse(screen["social_only"])
        self.assertFalse(screen["redirect_to_sso"])

    def test_the_poster_wall_comes_from_the_cache_alone(self):
        self.assertEqual(self._screen()["posters"], ["https://image.tmdb.org/t/p/w342/wall.jpg"])

        cache.delete(login_wall.CACHE_KEY)
        self.addCleanup(cache.delete, login_wall.LOCK_KEY)
        with patch("app.tasks.refresh_login_wall_posters.delay") as delay:
            self.assertEqual(self._screen()["posters"], [])
        delay.assert_called_once_with()

    def test_sign_up_closes_once_an_account_exists(self):
        get_user_model().objects.create_user(username="owner", password=PASSWORD)

        screen = self._screen()

        self.assertFalse(screen["first_run"])
        self.assertFalse(screen["signup_open"])

    @override_settings(
        ACCOUNT_ADAPTER="allauth.account.adapter.DefaultAccountAdapter",
        REGISTRATION=True,
        SOCIALACCOUNT_ONLY=True,
        REDIRECT_LOGIN_TO_SSO=True,
    )
    def test_open_registration_and_sso_switches(self):
        get_user_model().objects.create_user(username="owner", password=PASSWORD)
        provider = SimpleNamespace(
            id="authelia", name="Authelia", get_login_url=lambda request, process: "/accounts/oidc/authelia/login/"
        )

        with patch(
            "allauth.socialaccount.adapter.DefaultSocialAccountAdapter.list_providers", return_value=[provider]
        ):
            screen = self._screen()

        self.assertTrue(screen["signup_open"])
        self.assertTrue(screen["social_only"])
        self.assertTrue(screen["redirect_to_sso"])
        self.assertEqual(
            screen["providers"],
            [{"id": "authelia", "name": "Authelia", "login_url": "/accounts/oidc/authelia/login/"}],
        )


class HeadlessAccountFlowTests(TestCase):
    """What the web's sign-up and sign-in pages rely on from the headless routes."""

    def test_the_first_account_signs_up_and_is_signed_in(self):
        client = _csrf_client()

        response = _post(client, SIGNUP_URL, {"username": "first", "password": PASSWORD})

        self.assertEqual(response.status_code, HTTP.OK, response.content[:300])
        self.assertTrue(response.json()["meta"]["is_authenticated"])
        self.assertTrue(get_user_model().objects.filter(username="first", is_active=True).exists())

    def test_sign_up_answers_field_errors(self):
        client = _csrf_client()

        response = _post(client, SIGNUP_URL, {"username": "first", "password": "short"})

        self.assertEqual(response.status_code, HTTP.BAD_REQUEST)
        self.assertEqual(response.json()["errors"][0]["param"], "password")
        self.assertFalse(get_user_model().objects.exists())

    @override_settings(ACCOUNT_ADAPTER="allauth.account.adapter.DefaultAccountAdapter")
    def test_a_taken_username_is_a_field_error_not_a_crash(self):
        get_user_model().objects.create_user(username="taken", password=PASSWORD)
        client = _csrf_client()

        response = _post(client, SIGNUP_URL, {"username": "Taken", "password": PASSWORD})

        self.assertEqual(response.status_code, HTTP.BAD_REQUEST)
        self.assertEqual(response.json()["errors"][0]["code"], "username_taken")

    @override_settings(ACCOUNT_RATE_LIMITS={"login_failed": "1/m/ip"})
    def test_a_locked_sign_in_has_its_own_code(self):
        """The web tells "too many attempts" from a wrong password by this code."""
        cache.clear()
        self.addCleanup(cache.clear)
        get_user_model().objects.create_user(username="owner", password=PASSWORD)
        body = {"username": "owner", "password": "not-the-password-1"}

        _post(_csrf_client(), LOGIN_URL, body)
        locked = _post(_csrf_client(), LOGIN_URL, {**body, "password": PASSWORD})

        self.assertEqual(locked.status_code, HTTP.BAD_REQUEST)
        self.assertEqual(locked.json()["errors"][0]["code"], "too_many_login_attempts")

    def test_an_inactive_account_answers_401_not_a_wrong_password(self):
        """The web says the account is inactive (Django's account_inactive page)."""
        get_user_model().objects.create_user(username="sleepy", password=PASSWORD, is_active=False)

        inactive = _post(_csrf_client(), LOGIN_URL, {"username": "sleepy", "password": PASSWORD})
        wrong = _post(_csrf_client(), LOGIN_URL, {"username": "sleepy", "password": "not-the-password-1"})

        self.assertEqual(inactive.status_code, HTTP.UNAUTHORIZED)
        self.assertFalse(inactive.json()["meta"]["is_authenticated"])
        self.assertEqual(wrong.status_code, HTTP.BAD_REQUEST)
