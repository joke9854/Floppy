"""A list's page for the web (v2 P4-I2, smart lists P4-I3).

GET /api/v1/lists/page/<reference>/ reads the list page's own context; it
hands read-only visitors and missing lists back to Django. Moving an item
(the page's move buttons) reorders the whole list, so the items beyond the
loaded page keep their order. A smart list carries its saved rules, which
the web posts back whole; recommendations and activity answer JSON for the
page's dialogs.
"""

import datetime
import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

import events.tasks
from app.models import Item, MediaTypes, Movie, Sources, Status
from lists.models import (
    CustomList,
    CustomListItem,
    ListActivity,
    ListActivityType,
    ListRecommendation,
)


class ListPageTests(TestCase):
    """The page follows the Django list page."""

    def setUp(self):
        self.credentials = {"username": "i2", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.client.login(**self.credentials)
        self.custom_list = CustomList.objects.create(name="Twenty", owner=self.user)
        base = timezone.now() - datetime.timedelta(days=30)
        self.items = []
        for index in range(20):
            item = Item.objects.create(
                media_id=f"i2-{index}",
                source=Sources.MANUAL.value,
                media_type=MediaTypes.MOVIE.value,
                title=f"Movie {index:02d}",
            )
            if index % 2 == 0:
                Movie.objects.create(user=self.user, item=item, status=Status.COMPLETED.value, score=7)
            CustomListItem.objects.create(
                custom_list=self.custom_list,
                item=item,
                added_by=self.user,
                date_added=base + datetime.timedelta(minutes=index),
            )
            self.items.append(item)

    def _page(self, reference, query=""):
        response = self.client.get(reverse("api_list_page", args=[reference]) + query)
        self.assertEqual(response.status_code, 200, response.content[:300])
        return response.json()

    def test_grid_follows_the_page(self):
        query = "?sort=custom&layout=grid"
        page = self.client.get(reverse("list_detail", args=[self.custom_list.id]) + query)
        screen = self._page(self.custom_list.id, query)

        self.assertTrue(screen["handled"])
        self.assertEqual(screen["list"]["items_count"], 20)
        self.assertEqual(screen["list"]["completion_percent"], page.context["completion_percent"])
        self.assertEqual(screen["layout"], "grid")
        self.assertTrue(screen["ordering"])
        self.assertEqual(len(screen["cards"]), 16)
        self.assertTrue(screen["has_next"])
        self.assertEqual([card["key"] for card in screen["cards"]], [item.id for item in page.context["items"]])
        tracked = next(card for card in screen["cards"] if card["key"] == self.items[0].id)
        untracked = next(card for card in screen["cards"] if card["key"] == self.items[1].id)
        self.assertEqual(tracked["status"], Status.COMPLETED.value)
        self.assertIsNone(untracked["status"])
        self.assertIsNotNone(screen["bulk"])
        # The Django page's bulk menus read the same dict (it was a 1-tuple).
        self.assertIsInstance(page.context["bulk_action_data"], dict)
        self.assertTrue(screen["bulk"]["statuses"])
        # The type filter names types in the plural, as the page's menu.
        self.assertIn({"value": MediaTypes.MOVIE.value, "label": "Movies"}, screen["media_types"])

    def test_recommendations_follow_the_list_settings(self):
        # A private list, or one without recommendations, offers none.
        self.assertFalse(self._page(self.custom_list.id)["list"]["can_recommend"])
        self.custom_list.visibility = "public"
        self.custom_list.save(update_fields=["visibility"])
        self.assertEqual(
            self._page(self.custom_list.id)["list"]["can_recommend"],
            self.custom_list.can_recommend(),
        )

    def test_table_has_cells(self):
        screen = self._page(self.custom_list.id, "?layout=table")
        self.assertEqual(screen["layout"], "table")
        self.assertTrue(screen["columns"])
        self.assertTrue(screen["cards"][0]["cells"])

    def test_missing_lists_go_to_django(self):
        screen = self._page("999999")
        self.assertFalse(screen["handled"])
        self.assertEqual(screen["django_url"], reverse("list_detail", args=["999999"]))

    def _as_viewer(self, *, include_notes=False):
        """Make the list public with its owner's notes, and sign in as someone else (P4-O4b)."""
        self.custom_list.visibility = "public"
        self.custom_list.include_notes = include_notes
        self.custom_list.save(update_fields=["visibility", "include_notes"])
        Movie.objects.filter(user=self.user).update(notes="Owner's note")
        viewer = get_user_model().objects.create_user(username="o4b-viewer", password="12345")
        self.client.force_login(viewer)
        return viewer

    def test_another_users_public_list_opens_view_only(self):
        self._as_viewer()
        query = "?sort=custom&layout=grid"
        page = self.client.get(reverse("list_detail", args=[self.custom_list.id]) + query)
        screen = self._page(self.custom_list.id, query)

        self.assertTrue(screen["handled"])
        self.assertFalse(page.context["can_edit"])
        self.assertFalse(screen["list"]["can_edit"])
        self.assertEqual(screen["list"]["owner"], self.user.username)
        self.assertEqual(screen["list"]["owner_url"], reverse("user_profile", args=[self.user.username]))
        # The Django page's editor-only parts (enable_bulk_select, list_ordering_enabled).
        self.assertFalse(page.context["enable_bulk_select"])
        self.assertIsNone(screen["bulk"])
        self.assertFalse(page.context["list_ordering_enabled"])
        self.assertFalse(screen["ordering"])
        urls = screen["urls"]
        for key in ("add_item", "reorder", "edit_form", "edit", "delete", "activity", "recommendations"):
            self.assertEqual(urls[key], "", key)
        self.assertTrue(urls["export"])
        self.assertTrue(urls["columns"])
        self.assertEqual([card["key"] for card in screen["cards"]], [item.id for item in page.context["items"]])

    def test_a_viewer_sees_the_owners_tracking_without_its_ids(self):
        viewer = self._as_viewer()
        screen = self._page(self.custom_list.id, "?sort=custom&layout=grid")
        tracked = next(card for card in screen["cards"] if card["key"] == self.items[0].id)
        self.assertEqual(tracked["status"], Status.COMPLETED.value)
        self.assertIsNone(tracked["track"]["instance_id"])
        self.assertEqual(tracked["next_episode_url"], "")
        reference = self.custom_list.public_reference
        self.assertTrue(tracked["url"].endswith(f"?public_view=1&public_list={reference}"))
        # The card's Add to list menu offers the viewer's own lists, not the owner's.
        self.assertEqual(screen["card_lists"], [])
        CustomList.objects.create(name="Viewer's", owner=viewer)
        labels = [row["label"] for row in self._page(self.custom_list.id)["card_lists"]]
        self.assertEqual(labels, ["Viewer's"])
        page_two = self._page(self.custom_list.id, "?sort=custom&layout=grid&page=2")
        self.assertEqual(len(page_two["cards"]), 4)
        self.assertFalse(page_two["has_next"])

    def test_a_viewer_sees_the_owners_notes_only_when_the_list_includes_them(self):
        def notes(screen):
            return [cell["text"] for card in screen["cards"] for cell in card["cells"] if cell["key"] == "notes"]

        self._as_viewer(include_notes=False)
        query = "?layout=table"
        page = self.client.get(reverse("list_detail", args=[self.custom_list.id]) + query)
        self.assertFalse(page.context["show_public_notes"])
        hidden = notes(self._page(self.custom_list.id, query))
        self.assertTrue(hidden, "the notes column is shown by default")
        self.assertNotIn("Owner's note", hidden)

        self.custom_list.include_notes = True
        self.custom_list.save(update_fields=["include_notes"])
        self.assertIn("Owner's note", notes(self._page(self.custom_list.id, query)))

    def _signed_out(self, *, include_notes=False):
        """Make the list public with its owner's notes, then sign out (P4-P4)."""
        self._as_viewer(include_notes=include_notes)
        self.client.logout()

    def test_signed_out_visitor_reads_a_public_list(self):
        """A public list opens signed out, view only, with nothing of a user's own."""
        self._signed_out()
        page = self.client.get(reverse("list_detail", args=[self.custom_list.id]))
        self.assertEqual(page.status_code, 200)

        screen = self._page(self.custom_list.id, "?sort=custom&layout=grid")

        self.assertTrue(screen["handled"])
        self.assertFalse(screen["list"]["can_edit"])
        self.assertFalse(screen["list"]["can_recommend"])
        self.assertEqual(screen["list"]["owner"], self.user.username)
        self.assertEqual(screen["card_lists"], [])
        self.assertIsNone(screen["bulk"])
        self.assertTrue(screen["urls"]["export"])
        self.assertEqual(screen["urls"]["columns"], "")
        self.assertEqual(screen["urls"]["recommend"], "")
        self.assertEqual(len(screen["cards"]), 16)
        for card in screen["cards"]:
            self.assertIsNone(card["track"]["instance_id"])

    def test_signed_out_table_hides_notes_unless_included(self):
        """The owner's notes follow include_notes, signed out too."""
        self._signed_out()
        url = reverse("api_list_page", args=[self.custom_list.id])
        hidden = self.client.get(url, {"layout": "table"})
        self.assertEqual(hidden.status_code, 200)
        self.assertNotIn("Owner's note", hidden.content.decode())

        self.custom_list.include_notes = True
        self.custom_list.save(update_fields=["include_notes"])
        shown = self.client.get(url, {"layout": "table"})
        self.assertIn("Owner's note", shown.content.decode())

    def test_signed_out_visitor_reads_a_tracked_shows_progress(self):
        """A show the owner is watching: grid and table build without a user's settings."""
        from app.models import TV, Episode, Season

        show = Item.objects.create(
            media_id="1396", source=Sources.TMDB.value, media_type=MediaTypes.TV.value, title="A Show",
        )
        tv = TV.objects.create(item=show, user=self.user, status=Status.IN_PROGRESS.value)
        season_item = Item.objects.create(
            media_id="1396", source=Sources.TMDB.value, media_type=MediaTypes.SEASON.value,
            season_number=1, title="A Show",
        )
        season = Season.objects.create(
            item=season_item, related_tv=tv, user=self.user, status=Status.IN_PROGRESS.value,
        )
        for number in (1, 2):
            episode = Item.objects.create(
                media_id="1396", source=Sources.TMDB.value, media_type=MediaTypes.EPISODE.value,
                season_number=1, episode_number=number, title=f"Episode {number}",
            )
            Episode.objects.create(item=episode, related_season=season, end_date=timezone.now())
        CustomListItem.objects.create(custom_list=self.custom_list, item=show)
        self._signed_out()

        for layout in ("grid", "table"):
            screen = self._page(self.custom_list.id, f"?layout={layout}&sort=custom&type=tv")
            self.assertTrue(screen["handled"], layout)
            self.assertEqual([card["title"] for card in screen["cards"]], ["A Show"], layout)
            self.assertIsNone(screen["cards"][0]["track"]["instance_id"], layout)

    def test_signed_out_visitor_gets_a_smart_lists_summary_only(self):
        """A public smart list opens signed out, rules hidden, as for a signed-in viewer."""
        smart = self._smart_list()
        smart.visibility = "public"
        smart.save(update_fields=["visibility"])
        self.client.logout()

        for layout in ("grid", "table"):
            screen = self._page(smart.id, f"?layout={layout}")
            self.assertTrue(screen["handled"], layout)
            self.assertFalse(screen["list"]["can_edit"], layout)
            self.assertEqual(screen["smart"]["save_url"], "", layout)
            self.assertEqual(screen["smart"]["rules"]["status"], [], layout)
            self.assertEqual(screen["card_lists"], [], layout)

    def test_signed_out_private_and_missing_lists_look_the_same(self):
        """Signed out, a private list answers exactly as a missing one."""
        self._signed_out()
        self.custom_list.visibility = "private"
        self.custom_list.save(update_fields=["visibility"])

        private = self.client.get(reverse("api_list_page", args=[self.custom_list.id]))
        missing = self.client.get(reverse("api_list_page", args=[999999]))

        self.assertEqual(private.status_code, 404)
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(private.json(), missing.json())

    def test_tokens_cannot_read_list_pages(self):
        """Scope NEVER: no token reads a list page, public or not."""
        self.custom_list.visibility = "public"
        self.custom_list.save(update_fields=["visibility"])
        from integrations.models import IntegrationToken

        _, raw = IntegrationToken.generate(user=self.user, name="every scope", scopes=["*"])
        self.client.logout()
        response = self.client.get(
            reverse("api_list_page", args=[self.custom_list.id]),
            HTTP_X_API_KEY=raw,
        )
        # A valid token, refused (not an unknown key's 401).
        self.assertEqual(response.status_code, 403)

    def test_private_lists_of_others_are_not_found(self):
        self._as_viewer()
        self.custom_list.visibility = "private"
        self.custom_list.save(update_fields=["visibility"])
        response = self.client.get(reverse("api_list_page", args=[self.custom_list.id]))
        self.assertEqual(response.status_code, 404)

    def test_a_collaborator_edits(self):
        viewer = self._as_viewer()
        self.custom_list.collaborators.add(viewer)
        screen = self._page(self.custom_list.id, "?sort=custom")
        self.assertTrue(screen["list"]["can_edit"])
        self.assertEqual(screen["list"]["owner"], "")
        self.assertIsNotNone(screen["bulk"])
        self.assertTrue(screen["ordering"])
        self.assertTrue(screen["urls"]["edit"])

    def test_a_viewer_gets_a_smart_lists_summary_only(self):
        smart = self._smart_list()
        smart.visibility = "public"
        smart.save(update_fields=["visibility"])
        self._as_viewer()
        screen = self._page(smart.id)
        self.assertTrue(screen["handled"])
        self.assertFalse(screen["list"]["can_edit"])
        summary = {chip["label"]: chip["value"] for chip in screen["smart"]["summary"]}
        self.assertEqual(summary["Rating:"], "Rated")
        self.assertEqual(screen["smart"]["save_url"], "")
        self.assertEqual(screen["smart"]["rules"]["status"], [])
        self.assertEqual(screen["smart"]["lists"], [])

    def test_moving_an_item_keeps_the_rest_in_order(self):
        before = list(
            CustomListItem.objects.filter(custom_list=self.custom_list)
            .order_by("date_added", "id")
            .values_list("item_id", flat=True)
        )
        moved = before[3]
        response = self.client.post(
            reverse("list_reorder_item", args=[self.custom_list.id]),
            {"item_id": moved, "action": "first"},
        )
        self.assertEqual(response.status_code, 204)
        after = list(
            CustomListItem.objects.filter(custom_list=self.custom_list)
            .order_by("date_added", "id")
            .values_list("item_id", flat=True)
        )
        self.assertEqual(after[0], moved)
        self.assertEqual(after[1:], [item_id for item_id in before if item_id != moved])
        # Beyond the first page (16), nothing moved.
        self.assertEqual(after[16:], before[16:])

    def _smart_list(self):
        smart = CustomList.objects.create(
            name="Smart",
            owner=self.user,
            is_smart=True,
            smart_media_types=[MediaTypes.MOVIE.value],
            smart_filters={"status": [Status.COMPLETED.value], "rating": "rated", "search": "Movie"},
        )
        smart.sync_smart_items()
        return smart

    def test_smart_list_carries_its_rules_and_items(self):
        smart = self._smart_list()
        page = self.client.get(reverse("list_detail", args=[smart.id]))
        screen = self._page(smart.id)

        self.assertTrue(screen["handled"])
        self.assertEqual(screen["list"]["items_count"], page.context["items_count"])
        self.assertEqual(screen["list"]["items_count"], 10)
        self.assertEqual(
            [card["key"] for card in screen["cards"]],
            [item.id for item in page.context["items"]],
        )
        rules = screen["smart"]["rules"]
        self.assertEqual(rules["media_types"], [MediaTypes.MOVIE.value])
        self.assertEqual(rules["status"], [Status.COMPLETED.value])
        self.assertEqual(rules["rating"], "rated")
        summary = {chip["label"]: chip["value"] for chip in screen["smart"]["summary"]}
        self.assertEqual(summary["Types:"], "Movie")
        self.assertEqual(summary["Rating:"], "Rated")
        self.assertEqual(summary["Search:"], "\u201cMovie\u201d")
        self.assertEqual(screen["urls"]["add_item"], "")
        self.assertFalse(any(row["value"] == str(smart.id) for row in screen["smart"]["lists"]))

    def test_posting_the_rules_back_changes_nothing(self):
        from lists import smart_rules

        def rules(custom_list):
            # What the rules mean: a save writes every key, with its default.
            return smart_rules.normalize_rule_payload(
                {"media_types": custom_list.smart_media_types, **custom_list.smart_filters},
                custom_list.owner,
            )

        smart = self._smart_list()
        before = (rules(smart), list(smart.smart_media_types), set(smart.items.values_list("id", flat=True)))
        screen = self._page(smart.id)
        response = self.client.post(
            screen["smart"]["save_url"],
            data=json.dumps(screen["smart"]["rules"]),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        smart.refresh_from_db()
        self.assertEqual(rules(smart), before[0])
        self.assertEqual(smart.smart_media_types, before[1])
        self.assertEqual(set(smart.items.values_list("id", flat=True)), before[2])

    def test_recommendations_and_activity_answer_json(self):
        self.custom_list.visibility = "public"
        self.custom_list.allow_recommendations = True
        self.custom_list.save(update_fields=["visibility", "allow_recommendations"])
        extra = Item.objects.create(
            media_id="i3-rec",
            source=Sources.MANUAL.value,
            media_type=MediaTypes.MOVIE.value,
            title="Recommended",
        )
        approve = ListRecommendation.objects.create(custom_list=self.custom_list, item=extra, anonymous_name="Kim")
        deny = ListRecommendation.objects.create(custom_list=self.custom_list, item=self.items[0], note="Again")
        json_headers = {"HTTP_ACCEPT": "application/json"}

        listed = self.client.get(reverse("list_recommendations", args=[self.custom_list.id]), **json_headers)
        rows = {row["id"]: row for row in listed.json()["recommendations"]}
        self.assertEqual(rows[approve.id]["recommender"], "Kim")
        self.assertEqual(rows[deny.id]["note"], "Again")

        approved = self.client.post(rows[approve.id]["approve_url"], **json_headers)
        self.assertEqual(approved.json()["added"], True)
        self.assertTrue(self.custom_list.items.filter(id=extra.id).exists())
        denied = self.client.post(rows[deny.id]["deny_url"], **json_headers)
        self.assertTrue(denied.json()["done"])
        self.assertFalse(ListRecommendation.objects.filter(custom_list=self.custom_list).exists())

        activity = self.client.get(reverse("list_activity", args=[self.custom_list.id]), **json_headers)
        types = [row["type"] for row in activity.json()["activities"]]
        # Each row says how long ago, as the page does.
        self.assertTrue(all(row["ago"].endswith(" ago") for row in activity.json()["activities"]))
        self.assertIn(ListActivityType.RECOMMENDATION_APPROVED, types)
        self.assertIn(ListActivityType.RECOMMENDATION_DENIED, types)
        self.assertEqual(
            len(types), ListActivity.objects.filter(custom_list=self.custom_list).count()
        )
        # The pages still answer HTML.
        self.assertEqual(
            self.client.get(reverse("list_activity", args=[self.custom_list.id]))["Content-Type"].split(";")[0],
            "text/html",
        )
