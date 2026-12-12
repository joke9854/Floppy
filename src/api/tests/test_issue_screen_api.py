"""The web comic issue page API against the Django comic issue page."""

import copy
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, TestCase
from django.urls import reverse

from app.models import CollectionEntry, ComicIssue, Item, MediaTypes, Sources, Status

ISSUE = {
    "media_id": "4000-7",
    "source": Sources.COMICVINE.value,
    "media_type": MediaTypes.COMIC_ISSUE.value,
    "title": "Test Volume #7: The Pass",
    "max_progress": 1,
    "image": "https://images.example/issue7.jpg",
    "synopsis": "<p>Roland at <b>the pass</b>.</p>",
    "genres": None,
    "details": {
        "issue_number": "7",
        "volume_name": "Test Volume",
        "volume_id": "4050-1",
        "cover_date": "2020-01-07",
    },
    "related": {"recommendations": []},
}


def _metadata(*_args, **_kwargs):
    return copy.deepcopy(ISSUE)


@patch("app.providers.services.get_media_metadata", side_effect=_metadata)
class IssueScreenApiTests(TestCase):
    """The API answers with the issue page's own data."""

    def setUp(self):
        cache.clear()
        self.user = get_user_model().objects.create_user(username="issue", password="x")
        self.client.force_login(self.user)
        self.url = reverse("api_issue_screen", args=["comicvine", "4000-7"])

    def _item(self):
        item, _ = Item.objects.get_or_create(
            media_id="4000-7",
            source=Sources.COMICVINE.value,
            media_type=MediaTypes.COMIC_ISSUE.value,
            defaults={"title": ISSUE["title"], "image": ISSUE["image"]},
        )
        return item

    def test_untracked_issue(self, _metadata_mock):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200, response.content[:300])
        data = response.json()
        self.assertEqual(data["media_type"], "comicissue")
        self.assertEqual(data["volume_name"], "Test Volume")
        self.assertEqual(data["volume_url"], "/details/comicvine/comic/4050-1/test-volume")
        self.assertEqual(data["issue_number"], "7")
        self.assertEqual(data["cover_date"], "2020-01-07")
        self.assertEqual(data["synopsis"], "Roland at the pass.")
        self.assertFalse(data["read"])
        self.assertEqual(data["read_count"], 0)
        self.assertFalse(data["public"])
        self.assertIsNone(data["tracking"]["score_url"])
        self.assertTrue(data["tracking"]["lists_url"])
        self.assertEqual(data["sections"], ["details", "authors", "collection"])
        self.assertEqual(
            [row["label"] for row in data["info"]],
            ["Issue number", "Volume name", "Cover date"],
        )
        # Like the page, the section stays with nothing collected (its "+" adds a copy).
        self.assertEqual(data["collection"], {"stats": [], "entries": []})

    def test_read_issue_with_a_copy(self, _metadata_mock):
        item = self._item()
        ComicIssue.objects.create(item=item, user=self.user, status=Status.COMPLETED.value)
        CollectionEntry.objects.create(item=item, user=self.user, media_type="paperback")

        data = self.client.get(self.url).json()

        self.assertTrue(data["read"])
        self.assertEqual(data["read_count"], 1)
        self.assertTrue(data["tracking"]["score_url"].startswith("/update-score/comicissue/"))
        self.assertEqual(len(data["collection"]["entries"]), 1)

    def test_layout_hides_a_section(self, _metadata_mock):
        self.user.detail_page_layouts = {
            "comic_issue": {"sidebar": ["collection", "details"]}
        }
        self.user.save(update_fields=["detail_page_layouts"])

        data = self.client.get(self.url).json()

        self.assertEqual(data["sections"], ["collection", "details"])

    def test_public_view_and_signed_out_have_no_tracking(self, _metadata_mock):
        ComicIssue.objects.create(
            item=self._item(), user=self.user, status=Status.COMPLETED.value
        )
        for query in ({"public_view": "1"}, None):
            if query is None:
                self.client.logout()
            data = self.client.get(self.url, query or {}).json()

            self.assertTrue(data["public"])
            self.assertIsNone(data["tracking"])
            self.assertIsNone(data["collection"])
            self.assertFalse(data["read"])
            self.assertEqual(data["read_count"], 0)
            self.assertEqual(data["volume_name"], "Test Volume")

    def test_collection_form_takes_an_issue(self, _metadata_mock):
        response = self.client.get(
            reverse("api_collection_form", args=["comicissue", "comicvine", "4000-7"])
        )

        self.assertEqual(response.status_code, 200, response.content[:300])
        self.assertTrue(response.json()["save_url"])

    def test_integration_tokens_cannot_call_it(self, _metadata_mock):
        from integrations.models import IntegrationToken

        _, raw = IntegrationToken.generate(user=self.user, name="issue", scopes=["catalog:read"])
        response = Client().get(self.url, HTTP_X_API_KEY=raw)

        self.assertEqual(response.status_code, 403)
