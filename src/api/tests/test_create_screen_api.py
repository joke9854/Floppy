"""The web Create Custom Entry page (v2 P4-M3a).

GET /api/v1/create/screen/ and /create/parents/ feed the web form; the form
posts to the Django page, which answers JSON for `Accept: application/json`.
"""

from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from app.models import TV, Item, MediaTypes, Movie, Season, Sources, Status

JSON = {"HTTP_ACCEPT": "application/json"}


class CreateScreenTests(TestCase):
    """The screen and the parent search follow the Django page."""

    def setUp(self):
        self.credentials = {"username": "create-api", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.client.login(**self.credentials)

    def _manual_tv(self, title="Friends Manual"):
        item = Item.objects.create(
            media_id=Item.generate_manual_id(),
            source=Sources.MANUAL.value,
            media_type=MediaTypes.TV.value,
            title=title,
        )
        return TV.objects.create(item=item, user=self.user, status=Status.IN_PROGRESS.value)

    def test_requires_a_login(self):
        self.client.logout()
        for name in ("api_create_screen", "api_create_parents"):
            response = self.client.get(reverse(name), {"kind": "tv"})
            self.assertIn(response.status_code, (401, 403), name)

    def test_screen_lists_every_media_type_and_status(self):
        screen = self.client.get(reverse("api_create_screen")).json()

        self.assertEqual(
            [option["value"] for option in screen["media_types"]],
            MediaTypes.values,
        )
        self.assertEqual(screen["media_types"][0], {"value": "tv", "label": "TV Show"})
        self.assertEqual(
            screen["statuses"][1],
            {"value": "In progress", "label": "In progress"},
        )
        self.assertEqual(screen["score_max"], self.user.rating_scale_max)

    def test_parent_tv_search(self):
        tv = self._manual_tv()

        short = self.client.get(reverse("api_create_parents"), {"kind": "tv", "q": "f"})
        found = self.client.get(reverse("api_create_parents"), {"kind": "tv", "q": "frie"})

        self.assertEqual(short.json(), {"results": []})
        self.assertEqual(
            found.json(),
            {"results": [{"id": tv.id, "label": "Friends Manual", "selected": "Friends Manual"}]},
        )

    def test_parent_season_search(self):
        tv = self._manual_tv()
        item = Item.objects.create(
            media_id=tv.item.media_id,
            source=Sources.MANUAL.value,
            media_type=MediaTypes.SEASON.value,
            title=tv.item.title,
            season_number=2,
        )
        season = Season.objects.create(
            item=item,
            user=self.user,
            related_tv=tv,
            status=Status.IN_PROGRESS.value,
        )

        response = self.client.get(reverse("api_create_parents"), {"kind": "season", "q": "frie"})

        self.assertEqual(
            response.json()["results"],
            [
                {
                    "id": season.id,
                    "label": "Friends Manual - Season 2",
                    "selected": "Season 2 of Friends Manual",
                },
            ],
        )

    def test_parent_search_needs_a_kind(self):
        response = self.client.get(reverse("api_create_parents"), {"kind": "movie", "q": "fr"})
        self.assertEqual(response.status_code, 400)

    def test_create_answers_json_on_success(self):
        response = self.client.post(
            reverse("create_entry"),
            {
                "media_type": MediaTypes.MOVIE.value,
                "title": "My Home Movie",
                "status": Status.COMPLETED.value,
                "progress": "0",
                "season_number": "1",
                "episode_number": "1",
                "start_date": "2026-11-01",
                "end_date": "2026-11-02",
            },
            **JSON,
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["saved"], True)
        self.assertIn("added successfully", response.json()["message"])
        movie = Movie.objects.get(item__title="My Home Movie")
        self.assertEqual(movie.item.source, Sources.MANUAL.value)
        self.assertIsNone(movie.item.season_number)
        self.assertEqual(movie.end_date.date().isoformat(), "2026-11-02")
        # Answered in JSON: nothing is left to flash on the next page.
        self.assertEqual(list(get_messages(response.wsgi_request)), [])

    def test_create_answers_json_on_a_missing_title(self):
        response = self.client.post(
            reverse("create_entry"),
            {"media_type": MediaTypes.MOVIE.value, "status": Status.COMPLETED.value},
            **JSON,
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["saved"])
        self.assertIn("Title is required", response.json()["error"])
        self.assertFalse(Item.objects.filter(media_type=MediaTypes.MOVIE.value).exists())

    def test_create_answers_json_on_a_duplicate(self):
        tv = self._manual_tv()
        Item.objects.create(
            media_id=tv.item.media_id,
            source=Sources.MANUAL.value,
            media_type=MediaTypes.SEASON.value,
            title=tv.item.title,
            season_number=1,
        )

        response = self.client.post(
            reverse("create_entry"),
            {
                "media_type": MediaTypes.SEASON.value,
                "parent_tv": tv.id,
                "season_number": "1",
                "status": Status.PLANNING.value,
            },
            **JSON,
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("already exists", response.json()["error"])

    def test_the_django_page_still_redirects(self):
        response = self.client.post(
            reverse("create_entry"),
            {"media_type": MediaTypes.MOVIE.value, "title": "Plain Post", "status": "Completed"},
        )

        self.assertRedirects(response, reverse("create_entry"), fetch_redirect_response=False)
