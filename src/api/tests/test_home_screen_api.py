from datetime import timedelta
from http import HTTPStatus as HTTP  # noqa: N814
from unittest.mock import ANY, patch

from django.conf import settings
from django.core.cache import cache
from django.test import Client, override_settings
from django.urls import reverse

from app.models import Episode, Item, Movie, Season, Status
from app.tests.test_home_sections import HomeSectionsTests, InProgressFixtures
from events.models import Event
from integrations.models import IntegrationToken

URL = reverse("api_home_sections")


def _token(user, scopes):
    _, raw = IntegrationToken.generate(user=user, name="home screen test", scopes=scopes)
    return raw


class HomeScreenAccessTests(InProgressFixtures):
    """GET /api/v1/home/sections/: who may read it."""

    def test_requires_a_credential(self):
        self.assertEqual(Client().get(URL).status_code, HTTP.FORBIDDEN)

    def test_the_browser_session_reads_it(self):
        response = self.client.get(URL)

        self.assertEqual(response.status_code, HTTP.OK)
        body = response.json()
        self.assertEqual(len(body.pop("statuses")), len(Status.choices))
        self.assertEqual(
            body,
            {
                "refreshing": False,
                "track_time": True,
                "mobile_grid_layout": "compact",
                "progress_card_layout": "title",
                "summary": {"catch_up": 0, "catch_up_shows": 0, "airing_count": 0},
                "in_progress": [],
                "in_progress_kinds": [],
                "airing": [],
                "recent": [],
                "coming_soon": [],
            },
        )

    @override_settings(TRACK_TIME=False)
    def test_it_says_when_the_instance_records_dates_only(self):
        self.user.mobile_grid_layout = "comfortable"
        self.user.save(update_fields=["mobile_grid_layout"])

        body = self.client.get(URL).json()

        self.assertFalse(body["track_time"])
        self.assertEqual(body["mobile_grid_layout"], "comfortable")

    def test_catalog_read_reads_it_and_progress_read_does_not(self):
        allowed = self.client.get(URL, HTTP_X_API_KEY=_token(self.user, ["catalog:read"]))
        denied = self.client.get(URL, HTTP_X_API_KEY=_token(self.user, ["progress:read"]))

        self.assertEqual(allowed.status_code, HTTP.OK)
        self.assertEqual(denied.status_code, HTTP.FORBIDDEN)


class HomeScreenInProgressTests(InProgressFixtures):
    """In Progress cards carry what the progress card shows and what its check posts."""

    def test_a_show_names_its_part_watched_episode_and_the_check_marks_it(self):
        self._show(
            "1",
            Status.IN_PROGRESS.value,
            released=4,
            watched=[1],
            part_watched=2,
            part_position=1200,
            part_duration=2700,
        )

        card = self.client.get(URL).json()["in_progress"][0]

        self.assertEqual(card["kind"], "show")
        self.assertEqual(card["title"], "Show 1")
        self.assertEqual(card["episode"]["season_number"], 1)
        self.assertEqual(card["episode"]["episode_number"], 2)
        self.assertEqual(
            card["check"],
            {
                "source": "tmdb",
                "media_id": "1",
                "season_number": 1,
                "episode_number": 2,
                "library_media_type": card["check"]["library_media_type"],
            },
        )
        self.assertIn("/season/1/episode/2", card["url"])
        self.assertEqual(card["remaining_seconds"], 1500)
        self.assertEqual(card["remaining_label"], "25m")
        self.assertEqual(card["episodes_left"], 3)
        # No runtime is stored for this show, so no total is made up.
        self.assertIsNone(card["time_left"])
        self.assertIsNone(card["episode"]["runtime_label"])
        self.assertIsNone(card["backdrop"])
        self.assertTrue(card["poster"])

    def test_a_show_without_a_resume_time_counts_episodes_left(self):
        self._show("2", Status.IN_PROGRESS.value, released=3, watched=[1])

        card = self.client.get(URL).json()["in_progress"][0]

        self.assertEqual(card["episode"]["episode_number"], 2)
        self.assertIsNone(card["remaining_seconds"])
        self.assertEqual(card["episodes_left"], 2)

    def _runtimes(self, media_id, runtimes):
        for number, minutes in runtimes.items():
            episode = self._episode_item(media_id, number)
            episode.runtime_minutes = minutes
            episode.save(update_fields=["runtime_minutes"])

    def test_a_show_sums_its_unwatched_episodes(self):
        self._show("3", Status.IN_PROGRESS.value, released=4, watched=[1])
        self._runtimes("3", {1: 99, 2: 46, 3: 50, 4: 54})

        card = self.client.get(URL).json()["in_progress"][0]

        self.assertEqual(card["episode"]["runtime_label"], "46m")
        self.assertEqual(card["episodes_left"], 3)
        self.assertEqual(card["time_left"], "2h 30m")

    def test_episodes_without_a_runtime_count_as_the_average(self):
        self._show("4", Status.IN_PROGRESS.value, released=4, watched=[1])
        # 999998 marks an aired episode whose runtime is unknown.
        self._runtimes("4", {2: 40, 3: 50, 4: 999998})

        card = self.client.get(URL).json()["in_progress"][0]

        self.assertEqual(card["time_left"], "2h 15m")

    def test_the_part_already_played_is_not_left(self):
        self._show(
            "5",
            Status.IN_PROGRESS.value,
            released=3,
            watched=[1],
            part_watched=2,
            part_position=1200,
            part_duration=3000,
        )
        self._runtimes("5", {2: 50, 3: 50})

        card = self.client.get(URL).json()["in_progress"][0]

        self.assertEqual(card["remaining_label"], "30m")
        self.assertEqual(card["time_left"], "1h 20m")

    def test_replaying_a_watched_episode_leaves_the_total_alone(self):
        self._show(
            "6",
            Status.IN_PROGRESS.value,
            released=3,
            watched=[1, 2],
            part_watched=1,
            part_position=1200,
            part_duration=3000,
        )
        self._runtimes("6", {1: 50, 2: 50, 3: 50})

        card = self.client.get(URL).json()["in_progress"][0]

        self.assertEqual(card["episode"]["episode_number"], 1)
        self.assertEqual(card["time_left"], "50m")

    def test_a_day_or_more_reads_in_days(self):
        self._show("7", Status.IN_PROGRESS.value, released=40, watched=[1])
        self._runtimes("7", dict.fromkeys(range(2, 41), 48))

        card = self.client.get(URL).json()["in_progress"][0]

        self.assertEqual(card["time_left"], "1d 7h")

    def test_an_episode_named_after_its_show_has_no_name(self):
        self._show("8", Status.IN_PROGRESS.value, released=2, watched=[1])
        episode = self._episode_item("8", 2)

        card = self.client.get(URL).json()["in_progress"][0]
        self.assertIsNone(card["episode"]["title"])

        # Nor does the provider's stand-in, which only repeats the number.
        Item.objects.filter(pk=episode.pk).update(title="Episode 2")
        card = self.client.get(URL).json()["in_progress"][0]
        self.assertIsNone(card["episode"]["title"])

        # The name shows without waiting for the cached sections.
        Item.objects.filter(pk=episode.pk).update(title="Gray Matter")
        card = self.client.get(URL).json()["in_progress"][0]
        self.assertEqual(card["episode"]["title"], "Gray Matter")

    def test_the_card_layout_is_the_users_choice(self):
        self.user.progress_card_layout = "picture"
        self.user.save(update_fields=["progress_card_layout"])

        self.assertEqual(self.client.get(URL).json()["progress_card_layout"], "picture")

    def test_both_kinds_present_lists_both_for_the_filter(self):
        self._movie("630", Status.IN_PROGRESS.value, position=1800, duration=7200)
        self._show("2", Status.IN_PROGRESS.value, released=3, watched=[1])

        body = self.client.get(URL).json()

        self.assertEqual(body["in_progress_kinds"], ["movie", "show"])
        movie = next(card for card in body["in_progress"] if card["kind"] == "movie")
        self.assertIsNone(movie["check"])
        self.assertEqual(movie["progress_percent"], 25)
        self.assertEqual(movie["remaining_label"], "1h 30m")


class HomeScreenSectionsTests(HomeSectionsTests):
    """The header counts, Airing This Week and Recently Watched."""

    def test_summary_and_airing_carry_day_label_and_tag(self):
        for number, days in ((9, 1), (10, 2)):
            Event.objects.create(
                item=self.season_item,
                content_number=number,
                datetime=self.now + timedelta(days=days),
            )

        body = self.client.get(URL).json()

        self.assertEqual(body["summary"], {"catch_up": 4, "catch_up_shows": 1, "airing_count": 2})
        self.assertEqual(
            [(release["label"], release["tag"]) for release in body["airing"]],
            [("S1 E9", None), ("S1 E10", "finale")],
        )
        first = body["airing"][0]
        self.assertEqual(first["title"], "Friends")
        self.assertIn("/season/1/episode/9", first["url"])
        self.assertFalse(first["is_today"])
        self.assertTrue(first["day"])

    def test_every_row_names_its_episode(self):
        for number, days in ((9, 1), (20, 30)):
            Event.objects.create(
                item=self.season_item,
                content_number=number,
                datetime=self.now + timedelta(days=days),
            )
        other = Item.objects.create(
            media_id="77", source="tmdb", media_type="season", season_number=2,
            title="Andor", image=settings.IMG_NONE,
        )
        Season.objects.create(item=other, user=self.user, status=Status.IN_PROGRESS.value)
        Event.objects.create(
            item=other, content_number=1, datetime=self.now + timedelta(days=40)
        )
        Item.objects.filter(media_id="1668", episode_number=4).update(title="The Fourth")
        for media_id, season, number, title in (
            ("1668", 1, 9, "The Ninth"),
            ("77", 2, 1, "One Year Later"),
        ):
            Item.objects.create(
                media_id=media_id, source="tmdb", media_type="episode",
                season_number=season, episode_number=number, title=title,
                image=settings.IMG_NONE,
            )

        body = self.client.get(URL).json()

        self.assertEqual(body["airing"][0]["episode_title"], "The Ninth")
        self.assertEqual(body["recent"][0]["episode_title"], "The Fourth")
        self.assertEqual(
            [(card["title"], card["episode_title"]) for card in body["coming_soon"]],
            [("Andor", "One Year Later")],
        )

    def test_recently_watched_says_when(self):
        body = self.client.get(URL).json()

        self.assertEqual([card["title"] for card in body["recent"]], ["Friends"])
        self.assertTrue(body["recent"][0]["subtitle"])

    def test_recently_watched_show_carries_its_last_episode_and_still(self):
        still = "https://image.tmdb.org/t/p/original/still.jpg"
        last = (
            Episode.objects.filter(related_season=self.season, end_date__isnull=False)
            .select_related("item")
            .order_by("-end_date")
            .first()
        )
        Item.objects.filter(pk=last.item_id).update(image=still)

        card = self.client.get(URL).json()["recent"][0]

        self.assertEqual(
            card["episode_label"], f"S{last.item.season_number} E{last.item.episode_number}"
        )
        self.assertIn("still.jpg", card["landscape"])
        self.assertIn("w500", card["landscape"])
        self.assertIn("780w", card["landscape_srcset"])

    def test_recently_watched_without_a_still_uses_the_backdrop_then_the_poster(self):
        poster = "https://image.tmdb.org/t/p/w500/season.jpg"
        # Floppy can store the season's poster on an episode it got no still for.
        Item.objects.filter(pk=self.season_item.pk).update(image=poster)
        Item.objects.filter(media_type="episode").update(image=poster)

        with patch("app.templatetags.app_tags.ct_card_backdrop", return_value=None):
            card = self.client.get(URL).json()["recent"][0]
        self.assertIsNone(card["landscape"])
        self.assertEqual(card["landscape_srcset"], "")

        backdrop = "https://image.tmdb.org/t/p/w1280/backdrop.jpg"
        with patch("app.templatetags.app_tags.ct_card_backdrop", return_value=backdrop):
            card = self.client.get(URL).json()["recent"][0]
        self.assertIn("backdrop.jpg", card["landscape"])

    def test_recently_watched_reads_a_missing_still_from_the_cached_season(self):
        Item.objects.filter(media_type="episode").update(image=settings.IMG_NONE)
        with (
            patch("app.providers.tmdb.get_cached_seasons", return_value=({}, [1])),
            patch("app.tasks.fetch_tmdb_seasons.delay") as fetch,
            self.captureOnCommitCallbacks(execute=True),
        ):
            card = self.client.get(URL).json()["recent"][0]
            self.client.get(URL)
        fetch.assert_called_once()

        season, episode = (int(part[1:]) for part in card["episode_label"].split())
        self.assertEqual(fetch.call_args.args[1], [season])
        payload = {
            f"season/{season}": {
                "episodes": [{"episode_number": episode, "still_path": "/cached.jpg"}]
            }
        }
        with patch("app.providers.tmdb.get_cached_seasons", return_value=(payload, [])):
            card = self.client.get(URL).json()["recent"][0]
        self.assertIn("cached.jpg", card["landscape"])

    def test_recently_watched_movie_uses_its_landscape_poster(self):
        item = Item.objects.create(
            media_id="238",
            source="tmdb",
            media_type="movie",
            title="The Godfather",
            image="https://image.tmdb.org/t/p/w500/poster.jpg",
        )
        Movie.objects.create(
            item=item, user=self.user, status=Status.COMPLETED.value, end_date=self.now
        )
        thumb = "https://assets.fanart.tv/fanart/thumb.jpg"

        with patch("api.home_screen.fanart.cached", return_value=thumb) as cached:
            cards = self.client.get(URL).json()["recent"]

        card = next(card for card in cards if card["media_type"] == "movie")
        self.assertIn("thumb.jpg", card["landscape"])
        self.assertIsNone(card["episode_label"])
        cached.assert_any_call(ANY, "landscape")

    def test_recently_watched_card_carries_its_status_menu_and_lists(self):
        body = self.client.get(URL).json()

        actions = body["recent"][0]["actions"]
        show = self.season.related_tv
        self.assertEqual(actions["status"], show.status)
        self.assertEqual(actions["status_url"], reverse("media_status"))
        self.assertEqual(
            actions["status_fields"],
            {"media_type": "tv", "instance_id": str(show.id)},
        )
        self.assertIn("lists", actions["lists_url"])
        self.assertIn(
            Status.COMPLETED.value, [choice["value"] for choice in body["statuses"]]
        )

    def test_coming_soon_episode_acts_on_its_show(self):
        Event.objects.create(
            item=self.season_item,
            content_number=20,
            datetime=self.now + timedelta(days=30),
        )

        body = self.client.get(URL).json()

        actions = body["coming_soon"][0]["actions"]
        self.assertEqual(
            actions["status_fields"],
            {"media_type": "tv", "instance_id": str(self.season.related_tv.id)},
        )
        self.assertTrue(actions["lists_url"])
        self.assertIsNone(body["airing"][0]["actions"] if body["airing"] else None)

    def test_changing_a_card_status_reaches_the_next_home(self):
        actions = self.client.get(URL).json()["recent"][0]["actions"]

        response = self.client.post(
            actions["status_url"],
            {**actions["status_fields"], "status": Status.PAUSED.value},
            HTTP_ACCEPT="application/json",
        )

        self.assertLess(response.status_code, 400)
        body = self.client.get(URL).json()
        self.assertEqual(body["recent"][0]["actions"]["status"], Status.PAUSED.value)
