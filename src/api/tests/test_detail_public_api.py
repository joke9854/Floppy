"""A title's web page read signed out or from a public list's card (v2 P4-P8).

Django shows a title's page to signed-out visitors and, for ``?public_view=1``,
without anyone's tracking; a public list's card adds ``public_list=<ref>``,
which shows the owner's notes when the list includes them. The web's reads
follow the page: they open to a session or no credentials, never a token.
"""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

import events.tasks  # signal handlers reach events.tasks lazily
from api.tests.test_detail_screen_api import MOVIE, _metadata
from app.models import TV, Item, MediaTypes, Movie, Sources, Status
from lists.models import CustomList, CustomListItem
from users.models import ThemeChoices

_NOTE = "The owner's note."


@patch("app.providers.services.get_media_metadata", side_effect=_metadata)
class PublicTitlePageTests(TestCase):
    """The detail reads answer a signed-out visitor and a public list's link."""

    def setUp(self):
        cache.clear()
        self.owner = get_user_model().objects.create_user(username="owner", password="x")
        self.owner.theme = ThemeChoices.CINETRACK
        self.owner.save(update_fields=["theme"])
        self.item = Item.objects.create(
            media_id="238",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="Test Movie",
            image=MOVIE["image"],
        )
        Movie.objects.create(
            item=self.item,
            user=self.owner,
            status=Status.COMPLETED.value,
            end_date=timezone.now(),
            score=9,
            notes=_NOTE,
        )
        # The owner tracks the recommendation too: a public card shows no row of theirs.
        sequel = Item.objects.create(
            media_id="240",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="The Sequel",
        )
        Movie.objects.create(item=sequel, user=self.owner, status=Status.PLANNING.value)
        self.public_list = CustomList.objects.create(
            name="Shared", owner=self.owner, visibility="public", include_notes=True
        )
        CustomListItem.objects.create(custom_list=self.public_list, item=self.item)
        self.visitor = Client()

    def _read(self, name, *args, client=None, **query):
        response = (client or self.visitor).get(reverse(name, args=args), query)
        self.assertEqual(response.status_code, 200, response.content[:300])
        return response.json()

    def _from_list(self, custom_list=None, **extra):
        return {"public_view": "1", "public_list": str((custom_list or self.public_list).id), **extra}

    def test_signed_out_movie_page_has_no_tracking_or_actions(self, _metadata_mock):
        shell = self._read("api_detail_shell", "movie", "tmdb", "238")
        sections = self._read("api_detail_sections", "movie", "tmdb", "238")

        self.assertTrue(shell["public"])
        self.assertEqual(shell["title"], "Test Movie")
        self.assertIsNone(shell["action"])
        self.assertIsNone(shell["status"])
        self.assertIsNone(shell["my_score"])
        self.assertEqual(shell["fix_match_url"], "")
        self.assertTrue(sections["public"])
        self.assertEqual(sections["plays"], [])
        self.assertEqual(sections["owner_notes"], [])
        self.assertEqual([card["title"] for card in sections["recommendations"]], ["The Sequel"])
        self.assertIsNone(sections["recommendations"][0]["actions"])

    def test_signed_out_show_and_its_season_have_no_checks(self, _metadata_mock):
        TV.objects.create(
            item=Item.objects.create(
                media_id="1399", source=Sources.TMDB.value, media_type=MediaTypes.TV.value, title="Test Show"
            ),
            user=self.owner,
            status=Status.IN_PROGRESS.value,
        )
        shell = self._read("api_detail_shell", "tv", "tmdb", "1399")
        sections = self._read("api_detail_sections", "tv", "tmdb", "1399")
        season = self._read("api_detail_season", "tmdb", "1399", season="2")

        self.assertTrue(shell["public"])
        self.assertIsNone(shell["action"])
        self.assertEqual(shell["episode_ordering_url"], "")
        self.assertIsNone(shell["meta"]["percent"])
        self.assertTrue(sections["public"])
        self.assertTrue(sections["season"]["episodes"])
        for episode in sections["season"]["episodes"] + season["episodes"]:
            self.assertIsNone(episode["check"])
            self.assertFalse(episode["watched"])
            # No spoiler settings signed out (a new account hides overviews).
            self.assertTrue(episode["overview"])
            self.assertFalse(episode["blurred"])
        self.assertIsNone(season["progress"])

    def test_signed_out_l1_page(self, _metadata_mock):
        shell = self._read("api_detail_shell", "book", "openlibrary", "OL1W")
        sections = self._read("api_detail_sections", "book", "openlibrary", "OL1W")

        self.assertTrue(shell["public"])
        self.assertIsNone(shell["meta"]["progress"])
        self.assertIsNone(shell["meta"]["sessions_query"])
        self.assertEqual(shell["title"], "Test Book")
        self.assertTrue(sections["public"])

    def test_signed_out_trailers_and_graphs(self, _metadata_mock):
        with patch("app.carousel.resolve_trailers", return_value=[{"key": "abc", "name": "Trailer"}]):
            trailers = self._read("api_detail_trailers", "movie", "tmdb", "238")
        graphs = self._read("api_detail_graphs", "tv", "tmdb", "1399")

        self.assertEqual([trailer["key"] for trailer in trailers["trailers"]], ["abc"])
        self.assertIn("provider", graphs)

    def test_a_public_lists_link_shows_the_owners_notes(self, _metadata_mock):
        viewer = get_user_model().objects.create_user(username="viewer", password="x")
        signed_in = Client()
        signed_in.force_login(viewer)

        for client in (self.visitor, signed_in):
            shell = self._read("api_detail_shell", "movie", "tmdb", "238", client=client, **self._from_list())
            sections = self._read(
                "api_detail_sections", "movie", "tmdb", "238", client=client, **self._from_list()
            )
            self.assertTrue(shell["public"])
            self.assertIsNone(shell["my_score"])
            self.assertEqual(sections["owner_notes"], [_NOTE])

    def test_owner_notes_need_a_public_list_that_holds_the_title_and_includes_notes(self, _metadata_mock):
        def notes(**query):
            return self._read("api_detail_sections", "movie", "tmdb", "238", **query)["owner_notes"]

        without_notes = CustomList.objects.create(name="Plain", owner=self.owner, visibility="public")
        CustomListItem.objects.create(custom_list=without_notes, item=self.item)
        private = CustomList.objects.create(name="Mine", owner=self.owner, include_notes=True)
        CustomListItem.objects.create(custom_list=private, item=self.item)
        elsewhere = CustomList.objects.create(
            name="Other", owner=self.owner, visibility="public", include_notes=True
        )

        self.assertEqual(notes(**self._from_list()), [_NOTE])
        self.assertEqual(notes(**self._from_list(without_notes)), [])
        self.assertEqual(notes(**self._from_list(private)), [])
        self.assertEqual(notes(**self._from_list(elsewhere)), [])
        # The list alone, without ?public_view=1, is not the public list's link.
        self.assertEqual(notes(public_list=str(self.public_list.id)), [])

    def test_the_owner_sees_their_own_page(self, _metadata_mock):
        owner = Client()
        owner.force_login(self.owner)

        shell = self._read("api_detail_shell", "movie", "tmdb", "238", client=owner)
        sections = self._read("api_detail_sections", "movie", "tmdb", "238", client=owner)

        self.assertFalse(shell["public"])
        self.assertEqual(shell["status"], Status.COMPLETED.value)
        self.assertFalse(sections["public"])
        # Their own notes wait for the Track dialog (P4-D).
        self.assertEqual(sections["owner_notes"], [])

    def test_tokens_are_refused(self, _metadata_mock):
        from integrations.models import IntegrationToken

        _, raw = IntegrationToken.generate(user=self.owner, name="every scope", scopes=["*"])
        reads = [
            ("api_detail_shell", ("movie", "tmdb", "238"), {}),
            ("api_detail_sections", ("movie", "tmdb", "238"), {}),
            ("api_detail_season", ("tmdb", "1399"), {"season": "1"}),
            ("api_detail_season_anime", ("mal", "1"), {"season": "1"}),
            ("api_detail_trailers", ("movie", "tmdb", "238"), {}),
            ("api_detail_graphs", ("tv", "tmdb", "1399"), {}),
            ("api_episode_screen", ("tmdb", "1399", 1, 1), {}),
        ]
        for name, args, query in reads:
            response = self.visitor.get(reverse(name, args=args), query, HTTP_X_API_KEY=raw)
            # A valid token, refused (not an unknown key's 401).
            self.assertEqual(response.status_code, 403, name)
