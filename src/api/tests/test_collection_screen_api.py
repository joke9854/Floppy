"""The web Collection page (v2 P4-O2).

GET /api/v1/collection/screen/ draws from the Django page's own query
(collection_list_context), one page of 20 entries at a time.
"""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from app.models import CollectionEntry, Item, MediaTypes, Sources

URL = "/api/v1/collection/screen/"


class CollectionScreenTests(TestCase):
    """The screen follows the Django Collection page."""

    def setUp(self):
        self.credentials = {"username": "collection-api", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.client.login(**self.credentials)

        self.show = Item.objects.create(
            media_id="tv1",
            source=Sources.TMDB.value,
            media_type=MediaTypes.TV.value,
            title="Partial Show",
            image="http://example.com/tv1.jpg",
        )
        self.episode = Item.objects.create(
            media_id="tv1",
            source=Sources.TMDB.value,
            media_type=MediaTypes.EPISODE.value,
            season_number=1,
            episode_number=1,
            title="Partial Show Episode 1",
            image="http://example.com/tv1-e1.jpg",
        )
        Item.objects.create(
            media_id="tv1",
            source=Sources.TMDB.value,
            media_type=MediaTypes.EPISODE.value,
            season_number=1,
            episode_number=2,
            title="Partial Show Episode 2",
            image="http://example.com/tv1-e2.jpg",
        )
        self.movie = Item.objects.create(
            media_id="603",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="The Matrix",
            image="http://example.com/603.jpg",
        )
        self.show_entry = CollectionEntry.objects.create(user=self.user, item=self.show)
        self.episode_entry = CollectionEntry.objects.create(
            user=self.user, item=self.episode
        )
        self.movie_entry = CollectionEntry.objects.create(
            user=self.user,
            item=self.movie,
            media_type="bluray",
            resolution="1080p",
        )

    def _entries(self, data):
        return {entry["key"]: entry for entry in data["entries"]}

    def test_lists_entries_with_choices(self):
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["sort"], "collected_at")
        self.assertEqual(data["direction"], "desc")
        self.assertEqual(data["layout"], "grid")
        self.assertFalse(data["filtered"])
        self.assertEqual(data["count"], 3)
        self.assertFalse(data["has_next"])
        entries = self._entries(data)
        movie = entries[self.movie_entry.id]
        self.assertEqual(movie["item_id"], self.movie.id)
        self.assertEqual(movie["format"], "bluray")
        self.assertEqual(movie["resolution"], "1080p")
        self.assertEqual(movie["type_label"], "Movie")
        self.assertTrue(movie["collected"])
        self.assertEqual(movie["track"]["media_type"], "movie")
        self.assertIn("lists_modal", movie["lists_url"])
        self.assertEqual(
            movie["history_url"], "/history?media_type=movie&media_id=603&source=tmdb"
        )
        choices = data["choices"]
        self.assertEqual(
            {choice["value"] for choice in choices["media_types"]},
            {"tv", "episode", "movie"},
        )
        self.assertEqual(choices["formats"], ["bluray"])
        self.assertEqual(choices["resolutions"], ["1080p"])
        self.assertTrue(choices["completeness"])
        self.assertEqual(
            [sort["value"] for sort in choices["sorts"]],
            ["collected_at", "title", "release_date"],
        )

    def test_show_carries_the_partial_badge(self):
        show = self._entries(self.client.get(URL).json())[self.show_entry.id]
        self.assertEqual(
            show["completeness"], {"collected": 1, "total": 2, "is_partial": True}
        )

    def test_episode_opens_its_track_and_history(self):
        episode = self._entries(self.client.get(URL).json())[self.episode_entry.id]
        self.assertIsNone(episode["completeness"])
        self.assertEqual(episode["subtitle"], "S01 E01")
        self.assertEqual(episode["track"]["media_type"], "episode")
        self.assertEqual(episode["track"]["season_number"], 1)
        self.assertEqual(episode["track"]["episode_number"], 1)
        self.assertIn("media_type=tv", episode["history_url"])
        self.assertIn("season_number=1", episode["history_url"])
        self.assertNotIn("episode_number", episode["history_url"])

    def test_filters_search_and_sort(self):
        data = self.client.get(URL, {"type": "movie"}).json()
        self.assertTrue(data["filtered"])
        self.assertEqual(data["filters"]["type"], "movie")
        self.assertEqual(list(self._entries(data)), [self.movie_entry.id])

        data = self.client.get(URL, {"q": "matrix"}).json()
        self.assertTrue(data["filtered"])
        self.assertEqual(list(self._entries(data)), [self.movie_entry.id])

        data = self.client.get(URL, {"format": "bluray", "resolution": "1080p"}).json()
        self.assertEqual(list(self._entries(data)), [self.movie_entry.id])

        data = self.client.get(URL, {"sort": "title", "direction": "asc"}).json()
        self.assertEqual(data["entries"][0]["title"], "Partial Show")

    def test_unknown_values_fall_back_as_the_page(self):
        data = self.client.get(
            URL, {"sort": "bogus", "layout": "bogus", "rating": "bogus", "page": "x"}
        ).json()
        self.assertEqual(data["sort"], "collected_at")
        self.assertEqual(data["layout"], "grid")
        self.assertEqual(data["filters"]["rating"], "all")
        self.assertEqual(data["page"], 1)

    def test_pages_of_twenty_and_a_too_high_page(self):
        for index in range(20):
            item = Item.objects.create(
                media_id=f"m{index}",
                source=Sources.TMDB.value,
                media_type=MediaTypes.MOVIE.value,
                title=f"Movie {index}",
                image="http://example.com/m.jpg",
            )
            CollectionEntry.objects.create(user=self.user, item=item)
        first = self.client.get(URL).json()
        self.assertEqual(len(first["entries"]), 20)
        self.assertTrue(first["has_next"])
        second = self.client.get(URL, {"page": 2}).json()
        self.assertEqual(second["page"], 2)
        self.assertEqual(len(second["entries"]), 3)
        self.assertFalse(second["has_next"])
        self.assertEqual(self.client.get(URL, {"page": 9}).json()["page"], 2)

    def test_matches_the_django_page(self):
        params = {"sort": "title", "direction": "asc"}
        page = self.client.get(reverse("collection_list"), params)
        django_keys = [entry.id for entry in page.context["collection_entries"]]
        api_keys = [
            entry["key"] for entry in self.client.get(URL, params).json()["entries"]
        ]
        self.assertEqual(api_keys, django_keys)

    def test_only_own_entries(self):
        other = get_user_model().objects.create_user(username="other", password="12345")
        CollectionEntry.objects.create(user=other, item=self.movie)
        self.assertEqual(self.client.get(URL).json()["count"], 3)

    def test_signed_out_is_refused(self):
        self.client.logout()
        self.assertIn(self.client.get(URL).status_code, (401, 403))
