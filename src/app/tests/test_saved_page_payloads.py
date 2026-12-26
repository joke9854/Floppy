"""What Home and Statistics save between visits stays small and current.

Both saved a show with every season and episode it has, and each title with all
its streaming services, so a visit unpacked thousands of records to draw a page.
"""

from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from app import home_sections, statistics_cache
from app.media_list_views import _hydrate_media_list_page
from app.models import TV, Episode, Item, MediaTypes, Movie, Season, Sources, Status
from app.statistics_views import build_recap

PROVIDERS = {"IT": {"flatrate": [{"provider_id": 8, "provider_name": "Netflix"}]}}


class SavedPagePayloadTests(TestCase):
    """One watched movie and one show in progress."""

    def setUp(self):
        cache.clear()
        self.user = get_user_model().objects.create_user(username="saved", password="x")
        self.now = timezone.now()
        self.movie = Movie.objects.create(
            user=self.user,
            item=self._item("1", MediaTypes.MOVIE.value, runtime_minutes=100),
            status=Status.COMPLETED.value,
            score=8,
            progress=1,
            end_date=self.now,
        )
        self.show = TV(
            user=self.user,
            item=self._item("2", MediaTypes.TV.value),
            status=Status.IN_PROGRESS.value,
        )
        TV.objects.bulk_create([self.show])
        self.show = TV.objects.get(user=self.user)
        season = Season(
            user=self.user,
            related_tv=self.show,
            item=self._item("2", MediaTypes.SEASON.value, season_number=1),
            status=Status.IN_PROGRESS.value,
        )
        Season.objects.bulk_create([season])
        season = Season.objects.get(user=self.user)
        Episode.objects.bulk_create(
            [
                Episode(
                    related_season=season,
                    item=self._item(
                        "2", MediaTypes.EPISODE.value, season_number=1, episode_number=1
                    ),
                    end_date=self.now,
                )
            ]
        )

    def _item(self, media_id, media_type, **fields):
        return Item.objects.create(
            media_id=media_id,
            source=Sources.TMDB.value,
            media_type=media_type,
            title=f"Title {media_id}",
            image="https://image.tmdb.org/t/p/w500/a.jpg",
            watch_providers=PROVIDERS,
            **fields,
        )

    def test_home_saves_its_cards_without_episodes_or_streaming_services(self):
        """The saved entries still know how many episodes were watched."""
        sections = home_sections.rebuild_home_sections(self.user)
        entries = [*sections["in_progress"], *sections["recent"]]

        self.assertTrue(entries)
        for entry in entries:
            self.assertNotIn("watch_providers", entry.item.__dict__)
            if entry.media is not None:
                self.assertNotIn("_prefetched_objects_cache", entry.media.__dict__)

    def test_statistics_save_titles_without_episodes_or_streaming_services(self):
        """What was dropped is read again from the database when asked for."""
        show = TV.objects.select_related("item").prefetch_related("seasons").get()
        self.assertEqual(show.item.watch_providers, PROVIDERS)

        saved = statistics_cache._without_prefetched({"top": [{"media": show}]})

        media = saved["top"][0]["media"]
        self.assertNotIn("_prefetched_objects_cache", media.__dict__)
        self.assertNotIn("watch_providers", media.item.__dict__)
        self.assertEqual(media.seasons.count(), 1)
        self.assertEqual(media.item.watch_providers, PROVIDERS)

    def test_the_library_reads_its_cards_without_streaming_services(self):
        """A page of cards leaves out the columns no card shows."""
        order = [{"media_pk": self.movie.pk, "model": "movie", "item_pk": self.movie.item_id}]

        [entry] = _hydrate_media_list_page(self.user, MediaTypes.MOVIE.value, order)

        self.assertEqual(entry.media, self.movie)
        self.assertIn("watch_providers", entry.item.get_deferred_fields())
        self.assertEqual(entry.item.watch_providers, PROVIDERS)

    def _count_custom_range(self):
        """Return how many times two visits to one range added it up."""
        start, end = self.now - timedelta(days=5), self.now
        with (
            patch.object(statistics_cache, "_eager_statistics_mode", return_value=False),
            patch.object(statistics_cache, "_has_missing_day_caches", return_value=False),
            patch.object(
                statistics_cache,
                "_aggregate_statistics_from_days",
                wraps=statistics_cache._aggregate_statistics_from_days,
            ) as add_up,
        ):
            statistics_cache.get_statistics_data(self.user, start, end)
            statistics_cache.get_statistics_data(self.user, start, end)
        return add_up.call_count

    def test_a_custom_range_is_added_up_once_until_the_history_changes(self):
        """A new rating or a new play is on the next visit."""
        self.assertEqual(self._count_custom_range(), 1)
        self.assertEqual(self._count_custom_range(), 0)

        self.movie.score = 3
        self.movie.save()
        self.assertEqual(self._count_custom_range(), 1)

        self.movie.end_date = self.now - timedelta(days=1)
        self.movie.save()
        self.assertEqual(self._count_custom_range(), 1)

    def test_a_recap_of_this_month_stops_today(self):
        """Days to come have no plays to wait for."""
        with patch(
            "app.statistics_views.statistics_cache.get_statistics_data",
            wraps=statistics_cache.get_statistics_data,
        ) as read:
            build_recap(self.user, "")

        ends = {timezone.localtime(call.args[2]).date() for call in read.call_args_list}
        self.assertLessEqual(max(ends), timezone.localdate())
