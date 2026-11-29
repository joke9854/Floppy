"""The web Tags page (v2 P4-O1).

`GET /api/v1/tags/screen/?sort=name|count` returns what the Django page
(`tag_index.html`) draws: the user's tags with their item counts and, per
Library type that uses them, a chip linking to that type's list filtered
by the tag. Deleting posts to the Django `tag_delete` view, as the page.
"""

from __future__ import annotations

from rest_framework import serializers

from app.tag_views import TAG_INDEX_SORTS, tag_index_rows
from app.templatetags import app_tags


def build_tags_screen(user, sort: str) -> dict:
    """Return the Tags page for ``user``, sorted by name or by use."""
    sort = sort if sort in TAG_INDEX_SORTS else "name"
    return {
        "sort": sort,
        "tags": [
            {
                "id": tag.id,
                "name": tag.name,
                "item_count": tag.item_count,
                # The Django page shows the stored value title-cased ("Tv");
                # the web shows the readable type, as its other screens.
                "types": [
                    {
                        "media_type": entry["media_type"],
                        "label": str(app_tags.media_type_readable(entry["media_type"])),
                        "count": entry["count"],
                        "url": entry["url"],
                    }
                    for entry in tag.type_breakdown
                ],
            }
            for tag in tag_index_rows(user, sort)
        ],
    }


class TagsScreenTypeSerializer(serializers.Serializer):
    """One Library type that uses a tag, as the page's chip."""

    media_type = serializers.CharField()
    label = serializers.CharField()
    count = serializers.IntegerField()
    url = serializers.CharField(
        help_text="Django's list of that type filtered by the tag."
    )


class TagsScreenTagSerializer(serializers.Serializer):
    """One of the user's tags."""

    id = serializers.IntegerField()
    name = serializers.CharField()
    item_count = serializers.IntegerField()
    types = TagsScreenTypeSerializer(many=True)


class TagsScreenSerializer(serializers.Serializer):
    """The Tags page."""

    sort = serializers.CharField(help_text="`name` or `count` (most used first).")
    tags = TagsScreenTagSerializer(many=True)
