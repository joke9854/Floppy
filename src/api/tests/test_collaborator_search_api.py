"""The web list form's collaborator search (v2 P4-O4).

GET /api/v1/lists/collaborators/search/ offers usernames as the Django list
form's select2 picker does (username contains the query).
"""

from django.contrib.auth import get_user_model
from django.test import TestCase

URL = "/api/v1/lists/collaborators/search/"


class CollaboratorSearchTests(TestCase):
    """Usernames containing the query, without the signed-in user."""

    def setUp(self):
        users = get_user_model().objects
        self.user = users.create_user(username="alice-owner", password="12345")
        for name in ("alice", "malice", "bob", "Alicia"):
            users.create_user(username=name, password="12345")
        self.client.force_login(self.user)

    def test_matches_part_of_a_username_case_insensitively(self):
        response = self.client.get(URL, {"q": "ali"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["results"], ["alice", "Alicia", "malice"])

    def test_leaves_out_the_signed_in_user(self):
        self.assertNotIn(
            "alice-owner", self.client.get(URL, {"q": "owner"}).json()["results"]
        )

    def test_empty_query_returns_nothing(self):
        self.assertEqual(self.client.get(URL, {"q": "  "}).json()["results"], [])
        self.assertEqual(self.client.get(URL).json()["results"], [])

    def test_at_most_twenty(self):
        users = get_user_model().objects
        for index in range(25):
            users.create_user(username=f"crowd{index:02d}", password="12345")
        self.assertEqual(
            len(self.client.get(URL, {"q": "crowd"}).json()["results"]), 20
        )

    def test_signed_out_is_refused(self):
        self.client.logout()
        self.assertIn(self.client.get(URL, {"q": "a"}).status_code, (401, 403))
