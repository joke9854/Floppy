from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from app.discover import row_list, tab_cache
from app.discover.schemas import CandidateItem, RowResult
from app.models import (
    DiscoverFeedback,
    DiscoverFeedbackType,
    Item,
    MediaTypes,
    Movie,
    Sources,
    Status,
)

SOURCE = "app.discover.row_list._provider_row_candidates"
FALLBACK = "app.discover.row_list._trakt_row_provider_fallback_candidates"
POSTER = "https://image.tmdb.org/t/p/w500/p.jpg"


def titles(first, last, image=POSTER):
    return [
        CandidateItem(
            media_type="movie", source="tmdb", media_id=str(n), title=f"Film {n}", image=image, release_date="1999-01-01"
        )
        for n in range(first, last + 1)
    ]


class RowListTests(TestCase):
    """A Discover row's full list: the row's titles, then its source's pages."""

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.user = get_user_model().objects.create_user(username="lists", password="12345")
        self.client.force_login(self.user)

    def _show(self, items, reserve=(), key="trending_right_now", tab="movie"):
        """Put a row on the user's Discover tab."""
        row = RowResult(
            key=key, title="Row", mission="", why="", source="trakt", items=list(items), reserve_items=list(reserve)
        )
        tab_cache.set_tab_cache(self.user.id, tab, [row], show_more=False)

    def _page(self, cursor="", key="trending_right_now"):
        page = row_list.get_list_page(self.user, "movie", key, cursor)
        return [int(item.media_id) for item in page.items], page.cursor

    def _item(self, n):
        return Item.objects.create(
            media_id=str(n), source=Sources.TMDB.value, media_type=MediaTypes.MOVIE.value, title=f"Film {n}", image=POSTER
        )

    def test_the_list_starts_as_the_row_then_reads_its_source_page_by_page(self):
        self._show(titles(1, 20), titles(21, 30))
        pages = {1: titles(1, 40), 2: titles(38, 60), 3: []}
        with patch(SOURCE, side_effect=lambda _type, _key, page: pages[page]) as source:
            first, cursor = self._page()
            self.assertEqual(first, list(range(1, 25)))
            source.assert_not_called()

            second, cursor = self._page(cursor)
            self.assertEqual(second, list(range(25, 49)))

            third, cursor = self._page(cursor)
            self.assertEqual(third, list(range(49, 61)))

            # Nothing on page 3: asked once more, then the list ends.
            self.assertEqual(self._page(cursor), ([], ""))

    def test_a_failed_read_does_not_end_the_list(self):
        self._show(titles(1, 24))
        with patch(SOURCE, side_effect=[titles(1, 24), [], titles(25, 48)]):
            _first, cursor = self._page()
            second, cursor = self._page(cursor)
            self.assertEqual(second, [])
            third, _cursor = self._page(cursor)
        self.assertEqual(third, list(range(25, 49)))

    def test_hiding_and_planning_mid_way_skips_no_title(self):
        self._show(titles(1, 20), titles(21, 60))
        with patch(SOURCE, return_value=[]), patch(FALLBACK, return_value=[]):
            _first, cursor = self._page()
            DiscoverFeedback.objects.create(
                user=self.user, item=self._item(30), feedback_type=DiscoverFeedbackType.NOT_INTERESTED.value
            )
            Movie.objects.create(user=self.user, item=self._item(26), status=Status.PLANNING.value)
            # What the action does to the caches the row came from.
            tab_cache.clear_lower_level_cache(self.user.id, "movie")
            self._show(titles(41, 60))

            second, _cursor = self._page(cursor)
        self.assertEqual(second, [25, 27, 28, 29, *range(31, 51)])

    def test_without_trakt_the_list_goes_on_with_the_rows_own_source(self):
        self._show(titles(1, 20))
        pages = {1: titles(1, 20), 2: titles(21, 80)}
        with (
            patch(SOURCE, return_value=[]) as source,
            patch(FALLBACK, side_effect=lambda _type, _key, page: pages[page]),
        ):
            first, cursor = self._page()
            second, _cursor = self._page(cursor)
        self.assertEqual(first + second, list(range(1, 49)))
        source.assert_called_once()

    def test_a_row_ranked_from_the_library_ends_with_what_it_ranked(self):
        self._show(titles(1, 20), titles(21, 30), key="top_picks_for_you")
        with patch(SOURCE) as source:
            _first, cursor = self._page(key="top_picks_for_you")
            second, cursor = self._page(cursor, key="top_picks_for_you")
        self.assertEqual(second, list(range(25, 31)))
        self.assertEqual(cursor, "")
        source.assert_not_called()

    def test_a_source_that_repeats_itself_is_left_after_a_few_pages(self):
        self._show(titles(1, 1))
        with patch(SOURCE, return_value=titles(1, 1)) as source:
            _items, cursor = self._page()
            self.assertEqual(source.call_count, row_list.MAX_READS)
            self.assertEqual(self._page(cursor), ([], ""))
        self.assertEqual(source.call_count, row_list.MAX_REPEATS)

    def test_missing_posters_are_read_once_from_tmdb(self):
        self._show(titles(1, 3, image="none"), key="top_picks_for_you")
        with (
            patch("app.discover.artwork.settings.IMG_NONE", "none"),
            patch("app.discover.artwork.TMDB_ADAPTER.poster", side_effect=[POSTER, "", None]) as poster,
        ):
            page = row_list.get_list_page(self.user, "movie", "top_picks_for_you")
            self.assertEqual(sorted(item.image for item in page.items), sorted([POSTER, "none", "none"]))
            poster.side_effect = None
            poster.return_value = POSTER
            row_list.get_list_page(self.user, "movie", "top_picks_for_you")
        # Only the failed read is asked again.
        self.assertEqual(poster.call_count, 4)

    def test_the_endpoint_and_the_rows_link(self):
        self._show(titles(1, 20), titles(21, 30))
        url = reverse("api_discover_row", args=("movie", "trending_right_now"))
        body = self.client.get(url).json()
        self.assertEqual((body["title"], len(body["cards"])), ("Trending Right Now", 24))
        self.assertEqual(body["cards"][0]["action"]["active_media_type"], "movie")
        self.assertTrue(body["cursor"])
        for args in (("movie", "nope"), ("all", "trending_right_now"), ("nope", "trending_right_now")):
            self.assertEqual(self.client.get(reverse("api_discover_row", args=args)).status_code, 404)

        screen = self.client.get(reverse("api_discover_screen") + "?media_type=movie").json()
        self.assertEqual(screen["rows"][0]["see_all"], "/discover/movie/trending_right_now")
        # The All tab names each row's own type; a row that shows everything has no link.
        self._show(titles(1, 5), tab="all")
        screen = self.client.get(reverse("api_discover_screen") + "?media_type=all").json()
        self.assertEqual(screen["rows"][0]["see_all"], "/discover/movie/trending_right_now")
        self._show(titles(1, 5), key="top_picks_for_you")
        screen = self.client.get(reverse("api_discover_screen") + "?media_type=movie").json()
        self.assertEqual(screen["rows"][0]["see_all"], "")
