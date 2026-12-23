"""The web app's search history: /api/v1/search/history/."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import resolve, reverse

from api.search_history import MAX_ENTRIES
from users.models import SearchHistoryEntry


class SearchHistoryTests(TestCase):
    """The history follows the account, newest first, one entry per title."""

    def setUp(self):
        self.user = get_user_model().objects.create_user(username="searcher", password="12345")
        self.other = get_user_model().objects.create_user(username="other", password="12345")
        self.client.force_login(self.user)

    def _record(self, query, media_type="movie"):
        response = self.client.post(
            reverse("api_search_history"),
            {"query": query, "media_type": media_type},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content[:300])
        return [row["query"] for row in response.json()["history"]]

    def test_routes_are_not_shadowed_by_the_provider_search(self):
        self.assertEqual(resolve("/api/v1/search/history/").url_name, "api_search_history")
        self.assertEqual(
            resolve("/api/v1/search/history/3/").url_name, "api_search_history_entry"
        )

    def test_requires_a_login(self):
        self.client.logout()
        for call in (self.client.post, self.client.delete):
            self.assertIn(call(reverse("api_search_history")).status_code, (401, 403))

    def test_newest_first_and_a_repeated_search_moves_up(self):
        self._record("Dune")
        self._record("Émile", "book")
        self.assertEqual(self._record("  dune ", "tv"), ["dune", "Émile"])
        self.assertEqual(self._record("émile"), ["émile", "dune"])

        screen = self.client.get(reverse("api_search_screen")).json()
        self.assertEqual(
            screen["history"][1],
            {
                "id": SearchHistoryEntry.objects.get(query="dune").pk,
                "query": "dune",
                "media_type": "tv",
                "media_type_label": "TV Shows",
            },
        )

    def test_keeps_the_last_searches_only(self):
        for number in range(MAX_ENTRIES + 3):
            history = self._record(f"title {number}")
        self.assertEqual(len(history), MAX_ENTRIES)
        self.assertEqual(history[0], f"title {MAX_ENTRIES + 2}")
        self.assertEqual(self.user.search_history.count(), MAX_ENTRIES)

    def test_reading_the_search_screen_records_nothing(self):
        self.client.get(reverse("api_search_screen"), {"q": "", "media_type": "movie"})
        self.assertEqual(self.user.search_history.count(), 0)

    def test_an_empty_or_too_long_search_is_refused(self):
        for query in ("   ", "x" * 201):
            response = self.client.post(
                reverse("api_search_history"), {"query": query}, content_type="application/json"
            )
            self.assertEqual(response.status_code, 400)

    def test_the_palette_shows_it_until_something_is_typed(self):
        self._record("Dune")
        empty = self.client.get(reverse("api_search_palette"), {"q": ""}).json()
        typed = self.client.get(reverse("api_search_palette"), {"q": "du"}).json()
        self.assertEqual([row["query"] for row in empty["history"]], ["Dune"])
        self.assertEqual(typed["history"], [])

    def test_delete_one_and_clear_all_touch_only_the_users_own(self):
        self._record("Dune")
        self._record("Alien")
        theirs = SearchHistoryEntry.objects.create(user=self.other, query="Heat")

        dune = self.user.search_history.get(query="Dune")
        for entry in (dune, theirs, dune):
            response = self.client.delete(reverse("api_search_history_entry", args=[entry.pk]))
            self.assertEqual(response.status_code, 200)
        self.assertEqual([row["query"] for row in response.json()["history"]], ["Alien"])

        response = self.client.delete(reverse("api_search_history"))
        self.assertEqual(response.json(), {"history": []})
        self.assertEqual(list(SearchHistoryEntry.objects.all()), [theirs])
