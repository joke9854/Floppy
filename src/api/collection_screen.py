"""The web Collection page (v2 P4-O2).

`GET /api/v1/collection/screen/` returns what the Django page
(`collection_list.html`) draws, from the same query
(`collection_list_context`): the search, the type, format, resolution,
HDR, rating and completeness filters, the sort and its direction, the grid
or table layout, and one page (20) of collection entries with the partial
badge. The page edits nothing itself, as the Django page: a card opens the
web Track dialog and the Lists dialog, as the page's card does.
"""

from __future__ import annotations

from urllib.parse import urlencode

from django.conf import settings
from django.utils.translation import gettext as _
from rest_framework import serializers

from api.track_screen import TRACK_SCREEN_TYPES
from app.collection_views import COLLECTION_SORT_CHOICES, collection_list_context
from app.models import MediaTypes
from app.templatetags import app_tags
from users.templatetags.user_tags import user_date_format


def _poster(item) -> tuple[str, str]:
    image = app_tags.ct_poster(item) or settings.IMG_NONE
    return (
        app_tags.image_url(app_tags.tmdb_size(image, "w342")),
        app_tags.tmdb_srcset(image, "w185,w342") or "",
    )


def _track(item) -> dict | None:
    """Return what the card's Track button opens, as the page's (`track_modal`)."""
    kwargs = app_tags.media_view_kwargs("track_modal", item)
    if kwargs is None or kwargs["media_type"] not in TRACK_SCREEN_TYPES:
        return None
    return {
        "media_type": kwargs["media_type"],
        "source": str(kwargs["source"]),
        "media_id": str(kwargs["media_id"]),
        "season_number": kwargs.get("season_number"),
        # The page passes an episode's number beside the URL.
        "episode_number": item.episode_number
        if item.media_type == MediaTypes.EPISODE.value
        else None,
    }


def _history(item) -> str:
    """Return the card's history link, as the page's (`history?...`)."""
    if item.media_type in (MediaTypes.SEASON.value, MediaTypes.EPISODE.value):
        query = {
            "media_type": MediaTypes.TV.value,
            "media_id": item.media_id,
            "source": item.source,
        }
        if item.season_number:
            query["season_number"] = item.season_number
    else:
        query = {
            "media_type": item.media_type,
            "media_id": item.media_id,
            "source": item.source,
        }
        if item.media_type in (MediaTypes.GAME.value, MediaTypes.BOARDGAME.value):
            query["logging_style"] = "sessions"
    return f"/history?{urlencode(query)}"


def _subtitle(item, released) -> str:
    """Return the card's second line: "S02 E10" for an episode, else the year.

    The Django collection card shows only the year, so a show's episodes all
    read alike; Django's own cards use "S01 E01" where they name episodes.
    """
    if (
        item.media_type == MediaTypes.EPISODE.value
        and item.season_number is not None
        and item.episode_number is not None
    ):
        return f"S{item.season_number:02d} E{item.episode_number:02d}"
    return str(released.year) if released else ""


def _entry(entry, user) -> dict:
    item = entry.item
    poster, srcset = _poster(item)
    released = getattr(item, "release_datetime", None)
    completeness = getattr(entry, "completeness", None)
    return {
        "key": entry.id,
        "item_id": item.id,
        "media_type": item.media_type,
        "type_label": str(app_tags.media_type_readable(item.media_type)),
        "title": str(app_tags.display_title(item, user)),
        "url": str(app_tags.media_url(item)),
        "poster": poster,
        "poster_srcset": srcset,
        "year": released.year if released else None,
        "subtitle": _subtitle(item, released),
        "format": entry.media_type or "",
        "resolution": entry.resolution or "",
        "collected": user_date_format(entry.collected_at, user) or "",
        "completeness": completeness
        if completeness and completeness.get("total")
        else None,
        "track": _track(item),
        "lists_url": str(app_tags.media_view_url("lists_modal", item) or ""),
        "history_url": _history(item),
    }


def build_collection_screen(user, params, page: int) -> dict:
    """Return one page of ``user``'s Collection, as the Django page."""
    context = collection_list_context(user, params, None, page)
    page_obj = context["collection_entries"]
    filters = {
        "type": context["media_type"] or "all",
        "format": context["format_filter"] or "all",
        "resolution": context["resolution_filter"] or "all",
        "hdr": context["hdr_filter"] or "all",
        "rating": context["rating_filter"],
        "completeness": context["completeness_filter"],
    }
    return {
        "q": context["search_query"],
        "sort": context["sort_by"],
        "direction": context["direction"],
        "layout": context["layout"],
        "filters": filters,
        "filtered": bool(context["search_query"])
        or any(value != "all" for value in filters.values()),
        "page": page_obj.number,
        "has_next": page_obj.has_next(),
        "count": page_obj.paginator.count,
        "entries": [_entry(entry, user) for entry in page_obj.object_list],
        "choices": {
            "media_types": [
                {
                    "value": value,
                    "label": str(app_tags.media_type_readable_plural(value)),
                }
                for value in context["media_types"]
            ],
            "formats": context["available_formats"],
            "resolutions": context["available_resolutions"],
            "hdr": context["available_hdr"],
            "sorts": [
                {"value": value, "label": _(label)}
                for value, label in COLLECTION_SORT_CHOICES
            ],
            "completeness": context["has_tv_family_collection"],
        },
    }


class CollectionScreenChoiceSerializer(serializers.Serializer):
    """A menu choice."""

    value = serializers.CharField()
    label = serializers.CharField()


class CollectionScreenChoicesSerializer(serializers.Serializer):
    """What the page's filter and sort menus offer."""

    media_types = CollectionScreenChoiceSerializer(many=True)
    formats = serializers.ListField(child=serializers.CharField())
    resolutions = serializers.ListField(child=serializers.CharField())
    hdr = serializers.ListField(child=serializers.CharField())
    sorts = CollectionScreenChoiceSerializer(many=True)
    completeness = serializers.BooleanField(
        help_text="Whether the Completeness filter shows (a TV or anime entry exists)."
    )


class CollectionScreenFiltersSerializer(serializers.Serializer):
    """The filters in effect; `all` is none."""

    type = serializers.CharField()
    format = serializers.CharField()
    resolution = serializers.CharField()
    hdr = serializers.CharField()
    rating = serializers.CharField()
    completeness = serializers.CharField()


class CollectionScreenCompletenessSerializer(serializers.Serializer):
    """A show's or season's collected episodes (the partial badge)."""

    collected = serializers.IntegerField()
    total = serializers.IntegerField()
    is_partial = serializers.BooleanField()


class CollectionScreenTrackSerializer(serializers.Serializer):
    """What the card's Track button opens (`/api/v1/track/...`)."""

    media_type = serializers.CharField()
    source = serializers.CharField()
    media_id = serializers.CharField()
    season_number = serializers.IntegerField(allow_null=True)
    episode_number = serializers.IntegerField(allow_null=True)


class CollectionScreenEntrySerializer(serializers.Serializer):
    """A collection entry: a grid card or a table row."""

    key = serializers.IntegerField(help_text="The collection entry id.")
    item_id = serializers.IntegerField()
    media_type = serializers.CharField()
    type_label = serializers.CharField()
    title = serializers.CharField()
    url = serializers.CharField(help_text="The Django page the card opens.")
    poster = serializers.CharField()
    poster_srcset = serializers.CharField(allow_blank=True)
    year = serializers.IntegerField(allow_null=True)
    subtitle = serializers.CharField(
        allow_blank=True,
        help_text='The card\'s second line: "S02 E10" for an episode, else the year.',
    )
    format = serializers.CharField(allow_blank=True)
    resolution = serializers.CharField(allow_blank=True)
    collected = serializers.CharField(
        allow_blank=True, help_text="In the user's date format."
    )
    completeness = CollectionScreenCompletenessSerializer(allow_null=True)
    track = CollectionScreenTrackSerializer(allow_null=True)
    lists_url = serializers.CharField(allow_blank=True)
    history_url = serializers.CharField(
        allow_blank=True, help_text="The card's history (Django path)."
    )


class CollectionScreenSerializer(serializers.Serializer):
    """The Collection page, one page of entries."""

    q = serializers.CharField(allow_blank=True)
    sort = serializers.CharField()
    direction = serializers.CharField()
    layout = serializers.CharField()
    filters = CollectionScreenFiltersSerializer()
    filtered = serializers.BooleanField(
        help_text="A search or filter is on (the empty state's wording)."
    )
    page = serializers.IntegerField()
    has_next = serializers.BooleanField()
    count = serializers.IntegerField()
    entries = CollectionScreenEntrySerializer(many=True)
    choices = CollectionScreenChoicesSerializer()
