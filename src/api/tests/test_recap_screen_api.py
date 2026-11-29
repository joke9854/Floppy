"""The web Monthly recap page (v2 P4-O3).

GET /api/v1/statistics/recap/screen/ draws from the Django page's own helper
(build_recap).
"""

from datetime import datetime

from dateutil.relativedelta import relativedelta
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from app.models import Item, MediaTypes, Movie, Sources, Status

URL = "/api/v1/statistics/recap/screen/"


class RecapScreenTests(TestCase):
    """The screen follows the Django recap page."""

    def setUp(self):
        cache.clear()
        self.credentials = {"username": "recap-api", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.client.login(**self.credentials)
        self.month_start = timezone.localdate().replace(day=1)
        played_at = timezone.make_aware(
            datetime.combine(self.month_start, datetime.min.time()),
            timezone.get_current_timezone(),
        )
        item = Item.objects.create(
            media_id="recap-api-1",
            source=Sources.MANUAL.value,
            media_type=MediaTypes.MOVIE.value,
            title="Recap Movie",
            image="http://example.com/recap.jpg",
            runtime_minutes=125,
        )
        Movie.objects.create(
            user=self.user,
            item=item,
            status=Status.COMPLETED.value,
            progress=1,
            start_date=played_at,
            end_date=played_at,
        )

    def test_current_month(self):
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        recap = data["recap"]
        self.assertEqual(recap["month"], self.month_start.strftime("%Y-%m"))
        self.assertEqual(recap["total_time"], "2h 5min")
        self.assertEqual(
            recap["plays"], [{"media_type": "movie", "label": "Movies", "count": 1}]
        )
        self.assertEqual(recap["top"][0]["label"], "Movies")
        self.assertEqual(recap["top"][0]["entries"][0]["title"], "Recap Movie")
        self.assertIsNone(data["next_month"])
        self.assertEqual(
            data["previous_month"],
            (self.month_start - relativedelta(months=1)).strftime("%Y-%m"),
        )

    def test_previous_month_links_forward(self):
        previous = (self.month_start - relativedelta(months=1)).strftime("%Y-%m")
        data = self.client.get(URL, {"month": previous}).json()
        self.assertEqual(data["recap"]["month"], previous)
        self.assertEqual(data["next_month"], self.month_start.strftime("%Y-%m"))
        self.assertEqual(data["recap"]["plays"], [])

    def test_bad_or_future_month_is_the_current_one(self):
        future = (self.month_start + relativedelta(months=2)).strftime("%Y-%m")
        for month in ("bogus", future):
            data = self.client.get(URL, {"month": month}).json()
            self.assertEqual(data["recap"]["month"], self.month_start.strftime("%Y-%m"))

    def test_matches_the_django_page(self):
        page = self.client.get(reverse("statistics_recap"))
        data = self.client.get(URL).json()
        self.assertEqual(
            data["recap"]["total_time"], page.context["recap"]["total_time"]
        )
        self.assertEqual(data["counting"], page.context["counting"])

    def test_signed_out_is_refused(self):
        self.client.logout()
        self.assertIn(self.client.get(URL).status_code, (401, 403))
