"""The web Episode ordering page (v2 P4-P1): its screen and the form's JSON answers."""

from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

import events.tasks  # saving media reaches events.tasks lazily
from app.models import TV, Episode, Item, MediaTypes, Season, Sources, Status
from app.services.episode_ordering import persist_order

ORDERS = [{"provider": "tmdb", "key": "aired", "label": "TMDB (Aired)", "series_id": "1396"}]


class EpisodeOrderingScreenApiTests(TestCase):
    """The page reads what the Django page reads and posts the Django form."""

    def setUp(self):
        """Track one show with one episode viewing and a stored provider order."""
        self.credentials = {"username": "order-web", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.client.login(**self.credentials)
        self.show = Item.objects.create(
            media_id="1396", source=Sources.TMDB.value,
            media_type=MediaTypes.TV.value, title="Breaking Bad",
        )
        self.tv = TV.objects.create(item=self.show, user=self.user, status=Status.IN_PROGRESS.value)
        season_item = Item.objects.create(
            media_id="1396", source=Sources.TMDB.value,
            media_type=MediaTypes.SEASON.value, season_number=1, title="Breaking Bad",
        )
        self.season = Season.objects.create(
            item=season_item, related_tv=self.tv, user=self.user, status=Status.IN_PROGRESS.value,
        )
        episode_item = Item.objects.create(
            media_id="1396", source=Sources.TMDB.value,
            media_type=MediaTypes.EPISODE.value, season_number=1,
            episode_number=1, title="Pilot", provider_episode_id="new-1",
        )
        self.watch = Episode.objects.create(
            item=episode_item, related_season=self.season, end_date=timezone.now(),
        )
        self.order = persist_order(
            self.show, Sources.TMDB.value, "1396", "aired", "TMDB (Aired)",
            {"episodes": [{
                "provider_episode_id": "new-1", "season_number": 1,
                "episode_number": 1, "title": "Pilot", "image": "",
            }]},
        )
        self.form_url = reverse("episode_ordering_settings", args=[self.tv.pk])

    def _screen(self, tv_id=None):
        with mock.patch("app.episode_order_views.available_orders", return_value=(ORDERS, ["TVDB down."])):
            return self.client.get(
                reverse("api_episode_ordering_screen", args=[tv_id or self.tv.pk]),
            )

    def test_screen_lists_the_orders_the_page_lists(self):
        """Title, current order and the provider orders, without their series ids."""
        response = self._screen()

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["title"], "Breaking Bad")
        self.assertEqual(data["current_order"], "Original numbering")
        self.assertEqual(data["orders"], [{"provider": "tmdb", "key": "aired", "label": "TMDB (Aired)"}])
        self.assertEqual(data["provider_errors"], ["TVDB down."])
        self.assertEqual(data["form_url"], self.form_url)

    def test_another_users_show_is_a_404(self):
        """Only the user's own tracked show has a page."""
        other = get_user_model().objects.create_user(username="someone-else")
        other_tv = TV.objects.create(item=self.show, user=other, status=Status.PLANNING.value)

        self.assertEqual(self._screen(other_tv.pk).status_code, 404)

    def _post(self, fields):
        return self.client.post(self.form_url, fields, HTTP_ACCEPT="application/json")

    def test_preview_answers_the_forms_rows_in_json(self):
        """The preview carries the token, episodes and each viewing's proposed destination."""
        with mock.patch("app.episode_order_views.selected_order", return_value=self.order):
            response = self._post({"provider": "tmdb", "key": "aired"})

        self.assertEqual(response.status_code, 200)
        preview = response.json()["preview"]
        self.assertEqual(preview["order"], {"id": self.order.pk, "label": "TMDB (Aired)"})
        self.assertTrue(preview["token"])
        self.assertEqual(preview["episodes"][0]["provider_episode_id"], "new-1")
        watch = preview["watches"][0]
        self.assertEqual(watch["id"], self.watch.pk)
        self.assertEqual(watch["title"], "Pilot")
        self.assertEqual(watch["proposed"], ["new-1"])

    def test_preview_error_answers_json(self):
        """A refused choice keeps its message, as the page shows it."""
        response = self._post({"provider": "imdb", "key": "aired"})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), {"saved": False, "error": "Select TMDB or TVDB."})

    def test_apply_switches_the_order_and_answers_json(self):
        """Applying with the preview's token moves the viewing and makes the order active."""
        with mock.patch("app.episode_order_views.selected_order", return_value=self.order):
            token = self._post({"provider": "tmdb", "key": "aired"}).json()["preview"]["token"]

        response = self._post({
            "action": "apply", "order_id": self.order.pk, "token": token,
            f"episodes_{self.watch.pk}": "new-1",
        })

        self.assertEqual(response.json(), {"saved": True, "message": "Episode ordering updated."})
        self.tv.refresh_from_db()
        self.assertEqual(self.tv.active_episode_order_id, self.order.pk)

    def test_stale_token_is_refused_in_json(self):
        """A preview that no longer matches the history is not applied."""
        response = self._post({
            "action": "apply", "order_id": self.order.pk, "token": "stale",
            f"episodes_{self.watch.pk}": "new-1",
        })

        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["saved"])
        self.tv.refresh_from_db()
        self.assertIsNone(self.tv.active_episode_order_id)

    def test_plain_post_keeps_the_django_page(self):
        """Without the JSON Accept header the page still renders HTML."""
        with mock.patch("app.episode_order_views.selected_order", return_value=self.order), \
                mock.patch("app.episode_order_views.available_orders", return_value=([], [])):
            response = self.client.post(self.form_url, {"provider": "tmdb", "key": "aired"})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Apply episode ordering")
