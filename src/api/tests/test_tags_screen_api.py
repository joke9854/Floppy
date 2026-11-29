"""The web Tags page (v2 P4-O1).

GET /api/v1/tags/screen/ feeds the web page from the same rows as the Django
Tags page; deleting posts to the Django `tag_delete` view.
"""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from app.models import Item, ItemTag, MediaTypes, Sources, Tag

URL = "/api/v1/tags/screen/"


class TagsScreenTests(TestCase):
    """The screen lists the user's tags as the Django page does."""

    def setUp(self):
        self.credentials = {"username": "tags-api", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.client.login(**self.credentials)

    def _item(self, media_id, media_type, title):
        return Item.objects.create(
            media_id=media_id,
            source=Sources.TMDB.value,
            media_type=media_type,
            title=title,
            image="http://example.com/image.jpg",
        )

    def _tagged(self):
        movie = self._item("1", MediaTypes.MOVIE.value, "Movie One")
        movie2 = self._item("2", MediaTypes.MOVIE.value, "Movie Two")
        show = self._item("3", MediaTypes.TV.value, "Show One")
        favorite = Tag.objects.create(user=self.user, name="favorite")
        busy = Tag.objects.create(user=self.user, name="Busy")
        Tag.objects.create(user=self.user, name="Unused")
        for item in (movie, movie2, show):
            ItemTag.objects.create(tag=busy, item=item)
        ItemTag.objects.create(tag=favorite, item=movie)
        return busy, favorite

    def test_lists_tags_by_name_with_type_chips(self):
        busy, _favorite = self._tagged()
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["sort"], "name")
        self.assertEqual(
            [tag["name"] for tag in data["tags"]], ["Busy", "favorite", "Unused"]
        )
        first = data["tags"][0]
        self.assertEqual(first["id"], busy.id)
        self.assertEqual(first["item_count"], 3)
        chips = {chip["media_type"]: chip for chip in first["types"]}
        self.assertEqual(chips["movie"]["count"], 2)
        self.assertEqual(chips["tv"]["count"], 1)
        self.assertEqual(chips["tv"]["label"], "TV Show")
        self.assertEqual(chips["movie"]["url"], "/medialist/movie?tag=Busy")
        self.assertEqual(data["tags"][2]["types"], [])

    def test_sorts_by_use(self):
        self._tagged()
        data = self.client.get(URL, {"sort": "count"}).json()
        self.assertEqual(data["sort"], "count")
        self.assertEqual(
            [tag["name"] for tag in data["tags"]], ["Busy", "favorite", "Unused"]
        )
        self.assertEqual([tag["item_count"] for tag in data["tags"]], [3, 1, 0])

    def test_unknown_sort_falls_back_to_name(self):
        self._tagged()
        self.assertEqual(self.client.get(URL, {"sort": "bogus"}).json()["sort"], "name")

    def test_only_own_tags(self):
        other = get_user_model().objects.create_user(username="other", password="12345")
        Tag.objects.create(user=other, name="Theirs")
        Tag.objects.create(user=self.user, name="Mine")
        names = [tag["name"] for tag in self.client.get(URL).json()["tags"]]
        self.assertEqual(names, ["Mine"])

    def test_matches_the_django_page(self):
        self._tagged()
        page = self.client.get(reverse("tag_index"), {"sort": "count"})
        django_names = [tag.name for tag in page.context["tags"]]
        api_names = [
            tag["name"]
            for tag in self.client.get(URL, {"sort": "count"}).json()["tags"]
        ]
        self.assertEqual(api_names, django_names)

    def test_signed_out_is_refused(self):
        self.client.logout()
        self.assertIn(self.client.get(URL).status_code, (401, 403))

    def test_delete_from_the_page_answers_ok(self):
        busy, _favorite = self._tagged()
        response = self.client.post(reverse("tag_delete"), {"tag_id": busy.id})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Tag.objects.filter(id=busy.id).exists())
        names = [tag["name"] for tag in self.client.get(URL).json()["tags"]]
        self.assertNotIn("Busy", names)
