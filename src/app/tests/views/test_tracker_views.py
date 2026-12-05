"""The web pages' quick status and rating for artist, album and show trackers."""

from datetime import UTC, date, datetime
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from app import fork_services_music, fork_services_podcast
from app.models import (
    Album,
    AlbumTracker,
    Artist,
    ArtistTracker,
    Music,
    Podcast,
    PodcastEpisode,
    PodcastShow,
    PodcastShowTracker,
    Status,
    Track,
)

JSON = {"accept": "application/json"}
PLAYED = datetime(2026, 3, 1, 21, 15, 30, tzinfo=UTC)


class TrackerViewTests(TestCase):
    """One field at a time: the rest of the tracker survives."""

    def setUp(self):
        self.user = get_user_model().objects.create_user(username="trk", password="x")
        self.client.force_login(self.user)
        self.artist = Artist.objects.create(name="Slowdive")
        self.album = Album.objects.create(title="Souvlaki", artist=self.artist)
        self.show = PodcastShow.objects.create(
            podcast_uuid="show-1", source="pocketcasts", title="Test Cast"
        )

    def _status(self, kind, target, status, **headers):
        return self.client.post(
            reverse("tracker_status", args=[kind, target.id]),
            {"status": status},
            headers=headers or JSON,
        )

    def test_status_alone_changes(self):
        tracker = ArtistTracker.objects.create(
            user=self.user,
            artist=self.artist,
            status=Status.IN_PROGRESS.value,
            score=8,
            notes="Live in 2024",
            start_date=PLAYED,
        )

        response = self._status("artist", self.artist, Status.PAUSED.value)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(), {"saved": True, "message": "Slowdive: Paused."}
        )
        self.assertEqual(list(get_messages(response.wsgi_request)), [])
        tracker.refresh_from_db()
        self.assertEqual(tracker.status, Status.PAUSED.value)
        self.assertEqual(tracker.score, 8)
        self.assertEqual(tracker.notes, "Live in 2024")
        self.assertEqual(tracker.start_date, PLAYED)

    def test_untracked_is_added_with_the_status(self):
        self._status("album", self.album, Status.PLANNING.value)

        tracker = AlbumTracker.objects.get(user=self.user, album=self.album)
        self.assertEqual(tracker.status, Status.PLANNING.value)

    def test_a_show_takes_its_listens_along(self):
        episode = PodcastEpisode.objects.create(
            show=self.show, episode_uuid="ep-1", title="One", duration=1800
        )
        fork_services_podcast.record_podcast_play(
            self.user, self.show, episode, episode.episode_uuid, end_date=PLAYED
        )

        self._status("podcast", self.show, Status.DROPPED.value)

        self.assertEqual(
            PodcastShowTracker.objects.get(user=self.user).status, Status.DROPPED.value
        )
        self.assertEqual(
            set(Podcast.objects.filter(user=self.user).values_list("status", flat=True)),
            {Status.DROPPED.value},
        )

    def test_bad_input_is_refused(self):
        self.assertEqual(self._status("artist", self.artist, "Nope").status_code, 400)
        self.assertEqual(
            self._status("studio", self.artist, Status.PAUSED.value).status_code, 400
        )
        self.assertFalse(ArtistTracker.objects.exists())

    def test_picking_the_score_again_clears_it(self):
        for name, target, model in (
            ("update_artist_score", self.artist, ArtistTracker),
            ("update_album_score", self.album, AlbumTracker),
            ("update_podcast_show_score", self.show, PodcastShowTracker),
        ):
            with self.subTest(name):
                url = reverse(name, args=[target.id])
                first = self.client.post(url, {"score": "7", "toggle": "true"})
                self.assertEqual(first.status_code, 200)
                self.assertEqual(model.objects.get(user=self.user).score, 7)
                again = self.client.post(url, {"score": "7", "toggle": "true"})
                self.assertIsNone(again.json()["score"])
                self.assertIsNone(model.objects.get(user=self.user).score)
                # The Django page sends no toggle: the same score stays.
                self.client.post(url, {"score": "7"})
                self.client.post(url, {"score": "7"})
                self.assertEqual(model.objects.get(user=self.user).score, 7)
                self.assertEqual(self.client.post(url, {"score": "x"}).status_code, 400)

    def test_rating_a_song_adds_no_play(self):
        track = Track.objects.create(album=self.album, title="Alison", track_number=1)
        fork_services_music.record_song_play(
            self.user, self.album, track=track, end_date=PLAYED
        )
        song = Music.objects.get(user=self.user, track=track)
        plays = song.history.filter(end_date__isnull=False).count()
        url = reverse("update_track_score", args=[song.id])

        self.client.post(url, {"score": "8", "toggle": "true"})
        song.refresh_from_db()
        self.assertEqual(song.score, 8)
        self.assertEqual(song.end_date, PLAYED)
        self.assertEqual(song.history.filter(end_date__isnull=False).count(), plays)
        self.assertEqual(song.history.first().score, 8)

        self.client.post(url, {"score": "8", "toggle": "true"})
        song.refresh_from_db()
        self.assertIsNone(song.score)
        self.assertEqual(song.history.filter(end_date__isnull=False).count(), plays)

    def test_delete_all_plays_answers_the_web_in_json(self):
        track = Track.objects.create(album=self.album, title="Alison", track_number=1)
        with patch("app.services.music.populate_album_tracks"):
            fork_services_music.record_song_play(
                self.user, self.album, track=track, end_date=PLAYED
            )
        other = get_user_model().objects.create_user(username="other", password="x")
        fork_services_music.record_song_play(
            other, self.album, track=track, end_date=PLAYED
        )

        response = self.client.post(
            reverse("delete_all_album_plays", args=[self.album.id]), headers=JSON
        )

        self.assertTrue(response.json()["saved"])
        self.assertIn("Souvlaki", response.json()["message"])
        self.assertEqual(list(get_messages(response.wsgi_request)), [])
        self.assertFalse(Music.objects.filter(user=self.user).exists())
        self.assertTrue(Music.objects.filter(user=other).exists())


class PlainTextTests(TestCase):
    """Providers' descriptions as the web shows them."""

    def test_markup_goes_and_paragraphs_stay(self):
        from api.details_screen import plain_text

        self.assertEqual(
            plain_text("One<br>two.\r\n\r\n\r\nThree &mdash; four &amp; five."),
            "One\ntwo.\n\nThree — four & five.",
        )
        self.assertEqual(
            plain_text(
                "The end. --- **Contains** - [Part](https://x.org/a_(b) and "
                r"- [Rings \[2/9\]](https://x.org/1)"
            ).splitlines()[0],
            "The end.",
        )
        self.assertEqual(
            plain_text(r"[Rings \[2/9\]](https://x.org/1) and [note]"),
            "Rings [2/9] and [note]",
        )
        self.assertEqual(plain_text("**Contains** 2 * 3"), "Contains 2 * 3")
        self.assertEqual(plain_text("a &lt;b&gt; c"), "a <b> c")
        self.assertEqual(plain_text(None), "")

    def test_dates_collapse_to_one_day(self):
        from api.details_screen import date_span

        user = get_user_model().objects.create_user(username="dates", password="x")
        start, end = date(2026, 3, 1), date(2026, 3, 9)
        span = date_span({"date_start": start, "date_end": end}, user)
        self.assertIn(" - ", span)
        self.assertNotIn(
            " - ",
            date_span(
                {"date_start": start, "date_end": end, "collapse_same_day": True}, user
            ),
        )
        self.assertEqual(date_span(None, user), "")
