"""The web Create Custom Entry page (v2 P4-M3a).

`GET /api/v1/create/screen/` returns what the Django page (`create_entry.html`)
draws its form from: the media types, the statuses and the user's score
scale. `GET /api/v1/create/parents/` is its parent TV show and season
search. The form itself posts to the Django view, which answers JSON for
`Accept: application/json` (helpers.answers_json).
"""

from __future__ import annotations

from django.utils.translation import gettext as _
from rest_framework import serializers

from app.models import MediaTypes, Status
from app.templatetags import app_tags
from app.views import parent_season_matches, parent_tv_matches

PARENT_KINDS = ("tv", "season")


def build_create_screen(user) -> dict:
    """Return the Create Custom Entry form's choices for ``user``."""
    return {
        "media_types": [
            {"value": value, "label": str(app_tags.media_type_readable(value))}
            for value in MediaTypes.values
        ],
        # The Django page lists the stored values as they are.
        "statuses": [{"value": value, "label": value} for value in Status.values],
        "score_max": app_tags.rating_scale_max(user),
    }


def build_create_parents(user, kind: str, query: str) -> list[dict]:
    """Return the parent search's matches, as the Django page lists them.

    Nothing below two characters, as the page. ``label`` is the row and
    ``selected`` what the field shows once one is picked.
    """
    query = query.strip()
    if len(query) <= 1:
        return []
    if kind == "season":
        return [
            {
                "id": season.id,
                "label": _("%(value_1)s - Season %(value_2)s")
                % {
                    "value_1": season.item.title,
                    "value_2": season.item.season_number,
                },
                "selected": f"Season {season.item.season_number} of {season.item.title}",
            }
            for season in parent_season_matches(user, query)
        ]
    return [
        {"id": tv.id, "label": tv.item.title, "selected": tv.item.title}
        for tv in parent_tv_matches(user, query)
    ]


class CreateOptionSerializer(serializers.Serializer):
    """A choice in the Create Custom Entry form."""

    value = serializers.CharField()
    label = serializers.CharField()


class CreateScreenSerializer(serializers.Serializer):
    """The Create Custom Entry form's choices."""

    media_types = CreateOptionSerializer(many=True)
    statuses = CreateOptionSerializer(many=True)
    score_max = serializers.IntegerField()


class CreateParentSerializer(serializers.Serializer):
    """A parent TV show or season match."""

    id = serializers.IntegerField(help_text="Post it as `parent_tv` or `parent_season`.")
    label = serializers.CharField()
    selected = serializers.CharField()


class CreateParentsSerializer(serializers.Serializer):
    """The parent search's matches."""

    results = CreateParentSerializer(many=True)
