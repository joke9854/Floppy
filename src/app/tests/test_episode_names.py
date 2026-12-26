"""Episodes' own names on Home (app.episode_names)."""

from unittest.mock import patch

from django.conf import settings
from django.core.cache import cache
from django.test import TestCase

from app import episode_names
from app.episode_names import EpisodeKey
from app.models import Item
from app.providers import services

SHOW = {"Severance"}


class EpisodeNamesTests(TestCase):
    """What counts as a name, and the background fetch for the missing ones."""

    def setUp(self):
        cache.clear()

    def _episode(self, number, title="Severance"):
        return Item.objects.create(
            media_id="95396",
            source="tmdb",
            media_type="episode",
            season_number=1,
            episode_number=number,
            title=title,
            image=settings.IMG_NONE,
        )

    def test_a_show_title_or_a_stand_in_is_not_a_name(self):
        for title in (
            "",
            None,
            "Severance",
            "Episode 5",
            "Episodio 5",
            "Folge 12",
            "Épisode 3",
        ):
            self.assertIsNone(episode_names.own_name(title, SHOW), title)
        for title in (
            "Good News About Hell",
            "Chapter 5",
            "Episode 5: The Return",
            "24",
        ):
            self.assertEqual(episode_names.own_name(title, SHOW), title)

    def test_missing_names_are_fetched_once_a_day_and_stored(self):
        self._episode(1, "Good News About Hell")
        missing = self._episode(2)
        kept = self._episode(3, "Nome Locale")
        wanted = {EpisodeKey("95396", "tmdb", 1, number): SHOW for number in (1, 2, 4)}

        with (
            patch("app.tasks.fill_episode_names.delay") as fetch,
            self.captureOnCommitCallbacks(execute=True),
            self.assertNumQueries(1),
        ):
            names = episode_names.names_for(wanted)
        self.assertEqual(
            names, {EpisodeKey("95396", "tmdb", 1, 1): "Good News About Hell"}
        )
        fetch.assert_called_once_with([["95396", "tmdb", 1]])

        with (
            patch("app.tasks.fill_episode_names.delay") as again,
            self.captureOnCommitCallbacks(execute=True),
        ):
            episode_names.names_for(wanted)
        again.assert_not_called()

        payload = {
            "season/1": {
                "episodes": [
                    {"episode_number": 2, "name": "Half Loop"},
                    {"episode_number": 3, "name": "In Perpetuity"},
                ]
            }
        }
        Item.objects.create(
            media_id="95396",
            source="tmdb",
            media_type="tv",
            title="Severance",
            image=settings.IMG_NONE,
        )
        with patch.object(services, "get_media_metadata", return_value=payload):
            self.assertEqual(episode_names.fill([["95396", "tmdb", 1]]), 1)
        missing.refresh_from_db()
        kept.refresh_from_db()
        self.assertEqual((missing.title, kept.title), ("Half Loop", "Nome Locale"))

    def test_a_show_added_by_hand_is_never_fetched(self):
        with (
            patch("app.tasks.fill_episode_names.delay") as fetch,
            self.captureOnCommitCallbacks(execute=True),
        ):
            episode_names.names_for({EpisodeKey("1", "manual", 1, 2): SHOW})
        fetch.assert_not_called()
