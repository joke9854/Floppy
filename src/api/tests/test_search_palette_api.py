"""The web shell's search palette (v2 P4-M2).

GET /api/v1/search/palette/ returns the Django command palette's results
(`build_command_palette`) as JSON; these tests hold it to the palette's.
"""

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import resolve, reverse

from app.models import Item, MediaTypes, Movie, Sources, Status


class SearchPaletteTests(TestCase):
    """The palette API follows the Django palette."""

    def setUp(self):
        cache.clear()
        self.credentials = {"username": "palette-api", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.client.login(**self.credentials)
        item = Item.objects.create(
            media_id="238",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="The Godfather",
            image="https://image.tmdb.org/t/p/w500/godfather.jpg",
        )
        Movie.objects.create(
            item=item,
            user=self.user,
            status=Status.COMPLETED.value,
            progress=1,
        )

    def _palette(self, query="", media_type=""):
        response = self.client.get(
            reverse("api_search_palette"),
            {"q": query, "media_type": media_type},
        )
        self.assertEqual(response.status_code, 200, response.content[:300])
        return response.json()

    def test_route_is_not_shadowed_by_the_provider_search(self):
        match = resolve("/api/v1/search/palette/")
        self.assertEqual(match.url_name, "api_search_palette")

    def test_requires_a_login(self):
        self.client.logout()
        response = self.client.get(reverse("api_search_palette"))
        self.assertIn(response.status_code, (401, 403))

    def test_empty_query_lists_main_pages_without_settings(self):
        palette = self._palette()

        urls = [page["url"] for page in palette["pages"]]
        self.assertIn(reverse("home"), urls)
        self.assertIn(reverse("medialist", args=["movie"]), urls)
        self.assertNotIn(reverse("appearance"), urls)
        self.assertEqual(palette["library"], [])
        self.assertEqual(palette["query"], "")

    def test_query_matches_pages_and_settings(self):
        palette = self._palette("appear")

        self.assertEqual(
            palette["pages"],
            [
                {
                    "group": "Settings",
                    "title": "Appearance",
                    "url": reverse("appearance"),
                },
            ],
        )

    def test_query_matches_saved_library_across_types(self):
        palette = self._palette("godfa", media_type="tv")

        (match,) = palette["library"]
        self.assertEqual(match["title"], "The Godfather")
        self.assertTrue(match["url"].startswith("/details/"))
        self.assertIn("godfather.jpg", match["image"])
        self.assertEqual(palette["media_type"], "tv")
        self.assertEqual(palette["media_type_label"], "TV Shows")

    def test_one_character_skips_the_library(self):
        palette = self._palette("g")

        self.assertEqual(palette["library"], [])

    def test_no_media_type_uses_the_last_search_type(self):
        self.user.last_search_type = MediaTypes.MOVIE.value
        self.user.save(update_fields=["last_search_type"])

        palette = self._palette("godfa")

        self.assertEqual(palette["media_type"], "movie")
        self.assertEqual(palette["media_type_label"], "Movies")

    def test_unknown_media_type_falls_back_to_the_first_sidebar_type(self):
        palette = self._palette("godfa", media_type="nope")

        self.assertEqual(
            palette["media_type"],
            self.user.get_sidebar_media_types()[0],
        )

    def test_library_only_covers_enabled_media_types(self):
        self.user.movie_enabled = False
        self.user.save(update_fields=["movie_enabled"])

        palette = self._palette("godfa")

        self.assertEqual(palette["library"], [])
        self.assertNotIn(
            reverse("medialist", args=["movie"]),
            [page["url"] for page in palette["pages"]],
        )
