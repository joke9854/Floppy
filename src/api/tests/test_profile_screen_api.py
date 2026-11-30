"""The web profile (v2 P4-P3): a user's public lists by tag, signed in or out."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from lists.models import CustomList


class ProfileScreenApiTests(TestCase):
    """The profile lists what the Django profile lists."""

    def setUp(self):
        """One owner with tagged, untagged and private lists."""
        self.owner = get_user_model().objects.create_user(username="p3-owner", password="12345")
        self.watch = CustomList.objects.create(
            name="Horror", owner=self.owner, visibility="public", tags=["Seasonal"],
        )
        self.plain = CustomList.objects.create(name="Plain", owner=self.owner, visibility="public")
        CustomList.objects.create(name="Secret", owner=self.owner, visibility="private")
        self.url = reverse("api_profile_screen", args=[self.owner.username])

    def test_signed_out_visitor_sees_the_pages_lists(self):
        """Signed out, as the Django page: public lists only, tags first, Untagged last."""
        page = self.client.get(reverse("user_profile", args=[self.owner.username]))
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["username"], "p3-owner")
        self.assertFalse(data["is_own"])
        self.assertEqual(
            [(section["tag"], [card["name"] for card in section["lists"]]) for section in data["sections"]],
            [
                (section["tag"], [row.name for row in section["lists"]])
                for section in page.context["tag_sections"]
            ],
        )
        self.assertEqual([section["tag"] for section in data["sections"]], ["Seasonal", "Untagged"])
        card = data["sections"][0]["lists"][0]
        self.assertEqual(card["href"], reverse("list_detail", args=[self.watch.public_reference]))
        self.assertFalse(card["can_edit"])
        self.assertEqual(card["meta"], "")

    def test_own_profile_says_so(self):
        """The signed-in owner's own profile."""
        self.client.force_login(self.owner)

        self.assertTrue(self.client.get(self.url).json()["is_own"])

    def test_unknown_user_is_a_404(self):
        """No such username."""
        response = self.client.get(reverse("api_profile_screen", args=["nobody-here"]))

        self.assertEqual(response.status_code, 404)

    def test_tokens_cannot_read_it(self):
        """Scope NEVER: no token reads a profile."""
        from integrations.models import IntegrationToken

        _, raw = IntegrationToken.generate(user=self.owner, name="every scope", scopes=["*"])
        response = self.client.get(self.url, HTTP_X_API_KEY=raw)

        # A valid token, refused (not an unknown key's 401).
        self.assertEqual(response.status_code, 403)
