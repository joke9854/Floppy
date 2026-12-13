"""A list's Add New Item and Add Recommendation pages on the web (v2 P4-M3b/c).

GET /api/v1/lists/<id>/search/ and .../search/preview/ follow the Django
pages' search and preview; adding and recommending post to the Django views,
which answer JSON for `Accept: application/json`. Providers are mocked.
"""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from app.models import Item, MediaTypes, Sources
from lists.models import CustomList, CustomListItem, ListRecommendation

JSON = {"HTTP_ACCEPT": "application/json"}


def _movie(media_id="603", title="The Matrix"):
    return {
        "media_id": media_id,
        "title": title,
        "media_type": MediaTypes.MOVIE.value,
        "source": Sources.TMDB.value,
        "image": "https://image.tmdb.org/t/p/w500/matrix.jpg",
    }


METADATA = {
    "media_id": "603",
    "title": "The Matrix",
    "media_type": MediaTypes.MOVIE.value,
    "source": Sources.TMDB.value,
    "image": "https://image.tmdb.org/t/p/w500/matrix.jpg",
    "score": 8.2,
    "score_count": 25000,
    "genres": ["Action", "Science Fiction"],
    "synopsis": "A hacker learns the truth.",
    "details": {"release_date": "1999-03-31", "runtime": "2h 16m", "studios": ["Warner"]},
    "related": {},
    "max_progress": 1,
}


class ListSearchTests(TestCase):
    """The API follows the Django pages."""

    def setUp(self):
        self.credentials = {"username": "list-search", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.other = get_user_model().objects.create_user(username="other", password="12345")
        self.client.login(**self.credentials)
        self.mine = CustomList.objects.create(name="Mine", owner=self.user)
        self.public = CustomList.objects.create(
            name="Public",
            owner=self.other,
            visibility="public",
            allow_recommendations=True,
        )
        self.matrix = Item.objects.create(
            media_id="603",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="The Matrix",
            image="https://image.tmdb.org/t/p/w500/matrix.jpg",
        )

    def _search(self, list_id, **params):
        return self.client.get(reverse("api_list_search", args=[list_id]), params)

    @patch("app.providers.services.search")
    def test_add_search_marks_what_the_list_has(self, mock_search):
        CustomListItem.objects.create(custom_list=self.mine, item=self.matrix, added_by=self.user)
        mock_search.return_value = {
            "page": 1,
            "total_pages": 3,
            "total_results": 2,
            "results": [_movie(), _movie("604", "The Matrix Reloaded")],
        }

        response = self._search(self.mine.id, mode="add", q="matrix", media_type="movie")

        self.assertEqual(response.status_code, 200, response.content[:300])
        screen = response.json()
        self.assertEqual(screen["list"], {"id": self.mine.id, "name": "Mine", "url": f"/list/{self.mine.public_reference}", "smart": False})
        self.assertEqual(screen["mode"], "add")
        self.assertEqual(screen["media_type"], "movie")
        self.assertEqual(screen["total_pages"], 3)
        self.assertIsNone(screen["error"])
        first, second = screen["results"]
        self.assertEqual(first["title"], "The Matrix")
        self.assertTrue(first["already_in_list"])
        self.assertFalse(second["already_in_list"])
        self.assertIn("w342", first["image"])
        self.assertEqual((second["media_id"], second["source"]), ("604", "tmdb"))

    @patch("app.providers.services.search")
    def test_one_character_does_not_search(self, mock_search):
        screen = self._search(self.mine.id, mode="add", q="m").json()

        self.assertEqual(screen["results"], [])
        mock_search.assert_not_called()

    @patch("app.providers.services.search", side_effect=RuntimeError("down"))
    def test_a_provider_outage_is_an_error(self, _mock):
        screen = self._search(self.mine.id, mode="add", q="matrix", media_type="movie").json()

        self.assertEqual(screen["error"], "Search is temporarily unavailable. Please try again.")

    def test_a_smart_list_cannot_add(self):
        self.mine.is_smart = True
        self.mine.save(update_fields=["is_smart"])

        screen = self._search(self.mine.id, mode="add", q="matrix").json()

        self.assertIn("Smart lists", screen["error"])
        self.assertTrue(screen["list"]["smart"])

    def test_who_may_use_each_mode(self):
        self.assertEqual(self._search(self.public.id, mode="add").status_code, 404)
        self.assertEqual(self._search(self.mine.id, mode="recommend").status_code, 404)
        self.assertEqual(self._search(self.public.id, mode="recommend").status_code, 200)
        self.assertEqual(self._search(self.mine.id, mode="nope").status_code, 400)
        self.client.logout()
        self.assertIn(self._search(self.mine.id, mode="add").status_code, (401, 403))

    @patch("app.providers.services.search")
    def test_recommend_search_marks_recommended(self, mock_search):
        ListRecommendation.objects.create(custom_list=self.public, item=self.matrix, recommended_by=self.user)
        mock_search.return_value = {"page": 1, "total_pages": 1, "total_results": 1, "results": [_movie()]}

        screen = self._search(self.public.id, mode="recommend", q="matrix", media_type="movie").json()

        self.assertTrue(screen["results"][0]["already_recommended"])
        self.assertFalse(screen["results"][0]["already_in_list"])

    @patch("app.providers.services.get_media_metadata", return_value=METADATA)
    def test_preview(self, _mock):
        CustomListItem.objects.create(custom_list=self.mine, item=self.matrix, added_by=self.user)

        response = self.client.get(
            reverse("api_list_search_preview", args=[self.mine.id]),
            {"mode": "add", "media_type": "movie", "media_id": "603", "source": "tmdb"},
        )

        self.assertEqual(response.status_code, 200, response.content[:300])
        preview = response.json()
        self.assertEqual(preview["title"], "The Matrix")
        self.assertEqual(preview["media_type_label"], "Movie")
        self.assertEqual(preview["score"], "8.2")
        self.assertEqual(preview["score_count"], "25,000")
        self.assertEqual(preview["genres"], ["Action", "Science Fiction"])
        self.assertEqual(preview["details"], [{"label": "Runtime:", "value": "2h 16m"}])
        self.assertEqual(preview["studios"], ["Warner"])
        self.assertTrue(preview["date"])
        self.assertTrue(preview["already_in_list"])

    @patch("app.providers.services.get_media_metadata", side_effect=RuntimeError("down"))
    def test_preview_outage(self, _mock):
        response = self.client.get(
            reverse("api_list_search_preview", args=[self.mine.id]),
            {"mode": "add", "media_type": "movie", "media_id": "603", "source": "tmdb"},
        )

        self.assertEqual(response.status_code, 503)

    def test_add_submit_answers_json(self):
        response = self.client.post(
            reverse("list_add_item_submit", args=[self.mine.id]),
            {"media_id": "603", "media_type": "movie", "source": "tmdb", "season_number": "", "episode_number": ""},
            **JSON,
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.json()["saved"])
        self.assertIn("has been added to the list", response.json()["message"])
        self.assertTrue(self.mine.items.filter(id=self.matrix.id).exists())

        again = self.client.post(
            reverse("list_add_item_submit", args=[self.mine.id]),
            {"media_id": "603", "media_type": "movie", "source": "tmdb"},
            **JSON,
        )
        self.assertTrue(again.json()["saved"])
        self.assertIn("already in this list", again.json()["message"])

    def test_add_submit_refuses_another_users_list(self):
        response = self.client.post(
            reverse("list_add_item_submit", args=[self.public.id]),
            {"media_id": "603", "media_type": "movie", "source": "tmdb"},
            **JSON,
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["saved"])

    def test_recommend_submit_answers_json(self):
        response = self.client.post(
            reverse("submit_recommendation", args=[self.public.id]),
            {"media_id": "603", "media_type": "movie", "source": "tmdb", "note": "Watch it"},
            **JSON,
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn("has been submitted", response.json()["message"])
        recommendation = ListRecommendation.objects.get(custom_list=self.public)
        self.assertEqual(recommendation.recommended_by, self.user)
        self.assertEqual(recommendation.note, "Watch it")
