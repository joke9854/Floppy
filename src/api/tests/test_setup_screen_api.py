"""The web's first-run setup (v2 P4-P6): the Django wizard's steps as a screen read.

Each step comes from the wizard's own page builder; the step forms are the
Django views, answering JSON for the web (``location`` is the next step).
"""

from http import HTTPStatus as HTTP  # noqa: N814
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from integrations.models import ImportRun, IntegrationToken
from integrations.onboarding import get_source, sources_for_media_type

PASSWORD = "a-long-test-password-1"
JSON = {"HTTP_ACCEPT": "application/json"}


class SetupScreenTests(TestCase):
    """GET /api/v1/setup/screen/?path= and the step forms' JSON answers."""

    def setUp(self):
        self.user = get_user_model().objects.create_user(username="newcomer", password=PASSWORD)
        self.client.force_login(self.user)

    def _screen(self, path=""):
        response = self.client.get(reverse("api_setup_screen"), {"path": path})
        self.assertEqual(response.status_code, HTTP.OK, response.content[:300])
        return response.json()

    def _post(self, url, data=None):
        response = self.client.post(url, data or {}, **JSON)
        self.assertEqual(response.status_code, HTTP.OK, response.content[:300])
        return response.json()

    def test_choosing_media_types_moves_on_to_services(self):
        screen = self._screen()

        self.assertEqual(screen["step"], "media_types")
        self.assertEqual(screen["steps"][0], {"slug": "media_types", "label": "Media Types", "state": "active"})
        values = [media_type["value"] for media_type in screen["media_types"]]
        self.assertIn("movie", values)
        self.assertNotIn("season", values)
        answer = self._post(
            screen["save_url"],
            {"media_types_checkboxes": ["movie", "tv"], "sidebar_media_type_order": ",".join(values)},
        )

        self.assertEqual(answer["location"], reverse("onboarding_services", args=[0]))
        self.user.refresh_from_db()
        self.assertEqual(self.user.onboarding_step, "services")
        self.assertEqual(self.user.onboarding_status, "in_progress")
        self.assertTrue(self.user.movie_enabled)

    def test_no_media_type_is_refused(self):
        response = self.client.post(reverse("onboarding_media_types"), {}, **JSON)

        self.assertEqual(response.status_code, HTTP.BAD_REQUEST)
        self.assertIn("at least one media type", response.json()["error"])

    def test_skipping_the_wizard_finishes_it(self):
        answer = self._post(reverse("onboarding_media_types"), {"action": "skip"})

        self.assertEqual(answer["location"], reverse("home"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.onboarding_status, "completed")

    def test_services_walk_each_enabled_media_type(self):
        self.user.onboarding_step = "services"
        self.user.save(update_fields=["onboarding_step"])
        screen = self._screen("services/0")
        services = screen["services"]
        slugs = [source["slug"] for source in services["candidates"]]
        first = services["media_type"]

        self.assertEqual(screen["step"], "services")
        self.assertEqual(slugs, [source.slug for source in sources_for_media_type(first)])
        self.assertEqual(services["step_number"], 1)
        answer = self._post(screen["save_url"], {"sources": slugs[:1]})

        self.user.refresh_from_db()
        self.assertEqual(self.user.onboarding_selected_sources, slugs[:1])
        expected = (
            reverse("onboarding_services", args=[1])
            if not services["is_last_step"]
            else reverse("onboarding_services_summary")
        )
        self.assertEqual(answer["location"], expected)

    def test_summary_now_or_later(self):
        self.user.onboarding_selected_sources = ["radarr"]
        self.user.save(update_fields=["onboarding_selected_sources"])
        screen = self._screen("services/summary")

        self.assertEqual(screen["summary"]["sources"], [{"slug": "radarr", "name": "Radarr", "setup_kind": "host_url"}])
        now = self._post(screen["save_url"])
        self.assertEqual(now["location"], reverse("onboarding_service_setup"))
        later = self._post(screen["save_url"], {"action": "later"})
        self.assertEqual(later["location"], reverse("home"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.onboarding_status, "completed")

    def test_connect_opens_import_settings_and_skip_moves_on(self):
        self.user.onboarding_selected_sources = ["radarr"]
        self.user.save(update_fields=["onboarding_selected_sources"])
        screen = self._screen("connect")
        connect = screen["connect"]

        self.assertEqual(screen["step"], "service_setup")
        self.assertEqual(connect["source"]["slug"], "radarr")
        self.assertEqual(connect["remaining_count"], 1)
        self.assertEqual(connect["import_url"], f"{reverse('import_data')}?open=radarr&onboarding=1")
        answer = self._post(connect["skip_url"])

        self.assertEqual(answer["location"], reverse("onboarding_service_setup"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.onboarding_skipped_sources, ["radarr"])
        # Nothing left to connect: the wizard moves on, and says so.
        after = self._screen("connect")
        self.assertEqual(after["redirect"], reverse("onboarding_integration_setup"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.onboarding_step, "integration_setup")

    def test_an_integration_to_set_up_or_skip(self):
        plex = get_source("plex")
        with patch("users.onboarding_views._remaining_integrations", return_value=[plex]):
            screen = self._screen("integrations")
        integration = screen["integration"]

        self.assertEqual(integration["source"]["slug"], "plex")
        self.assertEqual(integration["integrations_url"], f"{reverse('integrations')}?open=plex&onboarding=1")
        self._post(integration["skip_url"])
        self.user.refresh_from_db()
        self.assertEqual(self.user.onboarding_skipped_integrations, ["plex"])
        self.assertEqual(self._screen("integrations")["redirect"], reverse("onboarding_import_status"))

    def test_import_status_then_done(self):
        self.user.onboarding_selected_sources = ["radarr", "sonarr"]
        self.user.onboarding_connected_sources = ["radarr", "sonarr"]
        self.user.save(update_fields=["onboarding_selected_sources", "onboarding_connected_sources"])
        ImportRun.objects.create(user=self.user, source="radarr", status="completed")

        screen = self._screen("import-status")

        self.assertEqual(
            {item["slug"]: item["state"] for item in screen["imports"]}, {"radarr": "done", "sonarr": "queued"}
        )
        answer = self._post(screen["save_url"])
        self.assertEqual(answer["location"], reverse("home"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.onboarding_status, "completed")

    def test_resume_and_restart(self):
        self.user.onboarding_status = "completed"
        self.user.onboarding_step = "services_summary"
        self.user.save(update_fields=["onboarding_status", "onboarding_step"])

        self.assertEqual(self._screen("resume")["redirect"], reverse("onboarding_services_summary"))
        self.assertEqual(self._screen("restart")["redirect"], reverse("onboarding_media_types"))
        self.user.refresh_from_db()
        self.assertEqual((self.user.onboarding_status, self.user.onboarding_step), ("in_progress", "media_types"))
        self.assertEqual(self._screen("nowhere")["redirect"], reverse("onboarding_resume"))

    def test_the_demo_account_has_no_wizard(self):
        self.user.is_demo = True
        self.user.save(update_fields=["is_demo"])

        screen = self._screen("")

        self.assertEqual(screen["redirect"], reverse("home"))
        self.user.refresh_from_db()
        self.assertNotEqual(self.user.onboarding_status, "in_progress")

    def test_tokens_cannot_read_it(self):
        _, raw = IntegrationToken.generate(user=self.user, name="every scope", scopes=["*"])
        self.client.logout()

        response = self.client.get(reverse("api_setup_screen"), HTTP_X_API_KEY=raw)

        self.assertEqual(response.status_code, HTTP.FORBIDDEN)
