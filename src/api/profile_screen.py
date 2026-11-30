"""A user's profile for the web app (v2 P4-P3): their public lists, by tag.

Read with the Django page's own query (`lists.views_list_browse.public_profile_lists`).
Signed-out visitors see it too, as on the Django page.
"""

from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.translation import ngettext
from rest_framework import serializers

from lists.views_list_browse import public_profile_lists

from .lists_screen import ListsScreenCardSerializer, _covers


def _card(custom_list, covers) -> dict:
    """Return a profile card: covers, name and "N items" (list_grid.html), never editable here."""
    count = custom_list.items_count
    return {
        "id": custom_list.id,
        "name": custom_list.name,
        "href": reverse("list_detail", args=[custom_list.public_reference]),
        "meta": ngettext("%(value_1)s item", "%(value_1)s items", count) % {"value_1": count}
        if count
        else "",
        "watched": "",
        "is_smart": bool(custom_list.is_smart),
        "can_edit": False,
        "covers": covers.get(custom_list.id, []),
    }


def build_profile_screen(request, username: str) -> dict:
    """Return the profile; an unknown username is a 404."""
    profile_user = get_object_or_404(get_user_model(), username=username)
    public_lists, sections = public_profile_lists(profile_user)
    covers = _covers([custom_list.id for custom_list in public_lists])
    return {
        "username": profile_user.username,
        "is_own": bool(request.user.is_authenticated and request.user == profile_user),
        "sections": [
            {"tag": section["tag"], "lists": [_card(row, covers) for row in section["lists"]]}
            for section in sections
        ],
    }


class ProfileSectionSerializer(serializers.Serializer):
    """The lists with one tag ("Untagged" last)."""

    tag = serializers.CharField()
    lists = ListsScreenCardSerializer(many=True)


class ProfileScreenSerializer(serializers.Serializer):
    """A user's profile: their public lists by tag."""

    username = serializers.CharField()
    is_own = serializers.BooleanField(help_text="The signed-in user's own profile.")
    sections = ProfileSectionSerializer(many=True)
