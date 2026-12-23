"""The web Search screen (v2 P4-M1).

GET /api/v1/search/screen/ reads the Search page's own context; these tests
hold its rows, error handling and music groups to the page's. The provider
search is always mocked.
"""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import resolve, reverse

from app.models import (
    Album,
    AlbumTracker,
    Artist,
    ArtistTracker,
    Item,
    MediaTypes,
    Movie,
    Sources,
    Status,
)
from app.providers import services

EMPTY = {"page": 1, "total_results": 0, "total_pages": 0, "results": []}


def _provider_movie(media_id="603", title="The Matrix"):
    return {
        "media_id": media_id,
        "title": title,
        "media_type": MediaTypes.MOVIE.value,
        "source": Sources.TMDB.value,
        "image": "https://image.tmdb.org/t/p/w500/matrix.jpg",
    }


class SearchScreenTests(TestCase):
    """The screen follows the page's context."""

    def setUp(self):
        self.credentials = {"username": "s1", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.client.login(**self.credentials)

    def _screen(self, query=""):
        response = self.client.get(reverse("api_search_screen") + query)
        self.assertEqual(response.status_code, 200, response.content[:300])
        return response.json()

    def test_route_is_not_shadowed_by_the_provider_search(self):
        match = resolve("/api/v1/search/screen/")
        self.assertEqual(match.url_name, "api_search_screen")

    def test_requires_a_login(self):
        self.client.logout()
        response = self.client.get(reverse("api_search_screen"))
        self.assertIn(response.status_code, (401, 403))

    @patch("app.providers.services.search")
    def test_tracked_and_untracked_rows(self, mock_search):
        item = Item.objects.create(
            media_id="603",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="The Matrix",
            image="https://image.tmdb.org/t/p/w500/matrix.jpg",
        )
        Movie.objects.create(
            item=item,
            user=self.user,
            status=Status.PLANNING.value,
        )
        mock_search.return_value = {
            "page": 1,
            "total_results": 2,
            "total_pages": 1,
            "results": [
                _provider_movie(),
                _provider_movie("604", "The Matrix Reloaded"),
            ],
        }

        screen = self._screen("?media_type=movie&q=matrix")

        self.assertEqual(screen["query"], "matrix")
        self.assertEqual(screen["media_type"], "movie")
        self.assertIsNone(screen["error"])
        self.assertIsNone(screen["music"])
        tracked, untracked = screen["results"]["rows"]
        self.assertEqual(tracked["title"], "The Matrix")
        self.assertTrue(tracked["tracked"])
        self.assertEqual(tracked["status"], "planning")
        self.assertEqual(tracked["status_label"], "Planning")
        self.assertTrue(tracked["state_line"].startswith("Added "))
        self.assertEqual(tracked["url"], reverse("media_details", args=[Sources.TMDB.value, MediaTypes.MOVIE.value, "603", "the-matrix"]))
        self.assertEqual(
            tracked["track"],
            {"media_type": "movie", "source": "tmdb", "media_id": "603"},
        )
        self.assertTrue(tracked["meta"].startswith("Movie"))
        self.assertIn("w92", tracked["image"])
        self.assertFalse(untracked["tracked"])
        self.assertIsNone(untracked["status"])
        self.assertIsNone(untracked["state_line"])
        self.assertEqual(untracked["track"]["media_id"], "604")
        self.assertEqual(screen["results"]["pages"], [])

    @patch("app.providers.services.search")
    def test_local_results_and_chips(self, mock_search):
        mock_search.return_value = EMPTY
        item = Item.objects.create(
            media_id="9",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="Local Only Film",
            image="https://image.tmdb.org/t/p/w500/l.jpg",
        )
        Movie.objects.create(
            item=item,
            user=self.user,
            status=Status.COMPLETED.value,
            end_date="2024-05-01T00:00:00Z",
        )

        screen = self._screen("?media_type=movie&q=Local")

        self.assertEqual(screen["local"]["total"], 1)
        self.assertEqual(screen["local"]["limit"], 24)
        row = screen["local"]["rows"][0]
        self.assertEqual(row["title"], "Local Only Film")
        self.assertEqual(row["status"], "completed")
        self.assertTrue(row["state_line"].startswith("Watched "))
        values = [t["value"] for t in screen["search_types"]]
        self.assertIn("movie", values)
        self.assertTrue(all(t["label"] for t in screen["search_types"]))
        self.assertTrue(screen["source_options"])
        self.assertEqual(
            screen["source"],
            screen["source_options"][0]["value"]
            if screen["source"] not in [o["value"] for o in screen["source_options"]]
            else screen["source"],
        )

    @patch("app.providers.services.search")
    def test_grouped_anime_row_uses_the_anime_route(self, mock_search):
        mock_search.return_value = EMPTY
        item = Item.objects.create(
            media_id="1",
            source=Sources.MAL.value,
            media_type=MediaTypes.TV.value,
            library_media_type=MediaTypes.ANIME.value,
            title="Grouped Anime Show",
            image="http://example.com/a.jpg",
        )
        from app.models import TV

        TV.objects.create(item=item, user=self.user, status=Status.PLANNING.value)

        screen = self._screen("?media_type=anime&q=Grouped")

        rows = screen["local"]["rows"]
        self.assertEqual(len(rows), 1)
        self.assertIn("/anime/", rows[0]["url"])
        self.assertNotIn("/tv/", rows[0]["url"])

    @patch("app.providers.services.search")
    def test_provider_error_is_returned_without_a_django_message(self, mock_search):
        mock_search.side_effect = services.ProviderAPIError(
            Sources.HARDCOVER.value,
            Exception("boom"),
        )

        response = self.client.get(
            reverse("api_search_screen") + "?media_type=book&q=test",
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(
            body["error"],
            "Hardcover is currently unavailable. Please try again shortly.",
        )
        self.assertEqual(body["results"]["rows"], [])
        self.assertEqual(list(get_messages(response.wsgi_request)), [])

    @patch("app.providers.services.search")
    def test_junk_and_zero_pages_fall_back_to_page_one(self, mock_search):
        mock_search.return_value = EMPTY
        for page in ("abc", "0", "-3", ""):
            mock_search.reset_mock()
            self._screen(f"?media_type=movie&q=x&page={page}")
            self.assertEqual(mock_search.call_args.args[2], 1, page)

        page = self.client.get(reverse("search") + "?media_type=movie&q=x&page=abc")
        self.assertEqual(page.status_code, 200)

    @patch("app.providers.services.search")
    def test_pagination_matches_the_page(self, mock_search):
        mock_search.return_value = {
            "page": 8,
            "total_results": 400,
            "total_pages": 20,
            "results": [_provider_movie()],
        }

        screen = self._screen("?media_type=movie&q=x&page=8")

        self.assertEqual(screen["results"]["page"], 8)
        self.assertEqual(screen["results"]["total_pages"], 20)
        self.assertEqual(screen["results"]["total_results"], 400)
        self.assertEqual(
            screen["results"]["pages"],
            [1, None, 6, 7, 8, 9, 10, None, 20],
        )
        self.assertEqual(mock_search.call_args.args[2], 8)

    @patch("app.providers.services.search")
    def test_search_type_preference_is_saved(self, mock_search):
        mock_search.return_value = EMPTY

        self._screen("?media_type=book&q=x")

        self.user.refresh_from_db()
        self.assertEqual(self.user.last_search_type, "book")

    @patch("app.providers.services.search")
    def test_nothing_typed_asks_no_provider(self, mock_search):
        for media_type in ("music", "movie"):
            body = self._screen(f"?media_type={media_type}")
            self.assertEqual(body["results"]["rows"], [])
            self.assertIsNone(body["error"])
        mock_search.assert_not_called()

    @patch("app.providers.services.search")
    def test_music_groups(self, mock_search):
        artist = Artist.objects.create(name="Pentatonix")
        album = Album.objects.create(
            title="Evergreen",
            artist=artist,
            image="http://example.com/local-album.jpg",
        )
        ArtistTracker.objects.create(
            user=self.user,
            artist=artist,
            score=8.5,
            status=Status.COMPLETED.value,
        )
        AlbumTracker.objects.create(user=self.user, album=album, score=9.0)
        mock_search.return_value = {
            "artists": [
                {
                    "artist_id": "mb-artist-1",
                    "name": "Pentatonix",
                    "type": "Group",
                    "begin_year": "2011",
                    "disambiguation": "a cappella",
                    "image": "http://example.com/remote-artist.jpg",
                },
                {"name": "No Id", "type": "", "begin_year": ""},
            ],
            "releases": [
                {
                    "release_id": "mb-release-1",
                    "title": "A Pentatonix Christmas",
                    "artist_name": "Pentatonix",
                    "release_date": "2016-10-21",
                    "image": "http://example.com/remote-album.jpg",
                },
            ],
        }

        screen = self._screen("?media_type=music&q=Pentatonix")

        self.assertEqual(screen["results"]["rows"], [])
        music = screen["music"]
        self.assertEqual(music["local_artists"]["total"], 1)
        local_artist = music["local_artists"]["rows"][0]
        self.assertEqual(local_artist["name"], "Pentatonix")
        self.assertEqual(local_artist["status"], "completed")
        self.assertEqual(
            local_artist["url"],
            reverse(
                "music_artist_details",
                kwargs={"artist_id": artist.id, "artist_slug": "pentatonix"},
            ),
        )
        self.assertTrue(local_artist["score"])
        self.assertEqual(music["local_albums"]["total"], 1)
        local_album = music["local_albums"]["rows"][0]
        self.assertEqual(local_album["title"], "Evergreen")
        self.assertEqual(local_album["subtitle"], "Pentatonix")
        self.assertIn("/album/", local_album["url"])
        online, no_id = music["online_artists"]
        self.assertEqual(online["subtitle"], "Group • 2011")
        self.assertEqual(online["disambiguation"], "a cappella")
        self.assertEqual(
            online["url"],
            reverse("create_artist_from_search", args=["mb-artist-1"]),
        )
        self.assertIsNone(no_id["url"])
        self.assertIsNone(no_id["subtitle"])
        release = music["online_releases"][0]
        self.assertEqual(release["subtitle"], "Pentatonix • 2016")
        self.assertEqual(
            release["url"],
            reverse("create_album_from_search", args=["mb-release-1"]),
        )
