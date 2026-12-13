"""A list's Add New Item and Add Recommendation pages on the web (v2 P4-M3b/c).

`GET /api/v1/lists/<id>/search/?mode=add|recommend` reads what the Django
pages (`lists/add_item.html`, `lists/recommend_item.html`) and their search
(`search_for_list`) show; `.../search/preview/` is a result's details dialog
(`preview_for_list`). Adding and recommending post to the Django views, which
answer JSON for `Accept: application/json` (helpers.answers_json).
"""

from __future__ import annotations

from django.conf import settings
from django.contrib.humanize.templatetags.humanize import intcomma
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.template.defaultfilters import slugify
from django.utils.translation import gettext as _
from rest_framework import serializers

from app.templatetags import app_tags
from lists.models import CustomList
from lists.views_helpers import preview_for_list, search_for_list
from users.templatetags import user_tags

MODES = ("add", "recommend")
# The Django pages search from two characters.
MIN_QUERY_LENGTH = 2
SMART_LIST_ERROR = (
    "Smart lists update from their rules and do not support manual additions."
)


def list_for_mode(request, list_id, mode: str) -> CustomList:
    """Return the list when this user may use ``mode`` on it, else 404.

    As the Django pages: adding needs edit rights; recommending needs a
    list that takes recommendations.
    """
    custom_list = get_object_or_404(
        CustomList.objects.select_related("owner").prefetch_related("collaborators"),
        id=list_id,
    )
    if mode == "add" and not custom_list.user_can_edit(request.user):
        raise Http404
    if mode == "recommend" and not custom_list.can_recommend():
        raise Http404
    return custom_list


def _readable(media_type) -> str:
    try:
        return str(app_tags.media_type_readable(media_type))
    except (ValueError, KeyError):
        return str(media_type or "")


def _result(entry, user) -> dict:
    item = entry.get("item") or {}
    media = entry.get("media")
    poster = app_tags.ct_poster(item) or settings.IMG_NONE
    status = None
    status_label = None
    if media is not None:
        raw = getattr(media, "aggregated_status", None) or getattr(media, "status", "")
        status = slugify(raw) or None
        getter = getattr(media, "get_status_display", None)
        status_label = str(getter()) if callable(getter) else None
    return {
        "title": str(app_tags.display_title(item, user) or item.get("title") or ""),
        "year": str(app_tags.release_year(item, media) or "") or None,
        "image": str(app_tags.image_url(app_tags.tmdb_size(poster, "w342")) or ""),
        "media_type": str(item.get("media_type") or ""),
        "source": str(item.get("source") or ""),
        "media_id": str(item.get("media_id") or ""),
        "status": status,
        "status_label": status_label,
        "already_in_list": bool(item.get("already_in_list")),
        "already_recommended": bool(item.get("already_recommended")),
    }


def build_list_search(request, custom_list, mode: str) -> dict:
    """Return the page and its search for ``request``'s query."""
    user = request.user
    enabled = list(user.get_enabled_media_types())
    media_type = request.GET.get("media_type") or (enabled[0] if enabled else "tv")
    if enabled and media_type not in enabled:
        media_type = enabled[0]
    query = request.GET.get("q", "").strip()
    try:
        page = max(int(request.GET.get("page", 1)), 1)
    except (TypeError, ValueError):
        page = 1

    results: list[dict] = []
    total_pages = 1
    error = None
    if mode == "add" and custom_list.is_smart:
        error = SMART_LIST_ERROR
    elif len(query) >= MIN_QUERY_LENGTH:
        found = search_for_list(
            request,
            custom_list,
            media_type,
            query,
            page,
            recommend=mode == "recommend",
        )
        results = [_result(entry, user) for entry in found["results"]]
        total_pages = int(found["total_pages"] or 1)
        error = found["error"]

    return {
        "list": {
            "id": custom_list.id,
            "name": custom_list.name,
            "url": f"/list/{custom_list.public_reference}",
            "smart": custom_list.is_smart,
        },
        "mode": mode,
        "media_types": [{"value": value, "label": _readable(value)} for value in enabled],
        "media_type": media_type,
        "query": query,
        "page": page,
        "total_pages": total_pages,
        "error": error,
        "results": results,
    }


def _date_line(metadata, user) -> str | None:
    details = metadata.get("details") or {}
    for value in (
        details.get("first_air_date"),
        details.get("release_date"),
        metadata.get("first_air_date"),
        metadata.get("release_date"),
    ):
        if value:
            return str(user_tags.user_date_format(value, user))
    year = metadata.get("year")
    return str(year) if year else None


# The Details grid, in the page's order.
DETAIL_FIELDS = (
    ("status", "Status:"),
    ("format", "Format:"),
    ("episodes", "Episodes:"),
    ("seasons", "Seasons:"),
    ("runtime", "Runtime:"),
    ("chapters", "Chapters:"),
    ("volumes", "Volumes:"),
    ("pages", "Pages:"),
)


def build_list_preview(request, custom_list, mode: str) -> dict:
    """Return a result's details dialog; the provider's errors propagate."""
    media_type = request.GET.get("media_type", "")
    media_id = request.GET.get("media_id", "")
    source = request.GET.get("source", "")
    metadata, already_in_list, already_recommended = preview_for_list(
        custom_list,
        media_type,
        media_id,
        source,
        recommend=mode == "recommend",
    )
    details = metadata.get("details") or {}
    score_count = metadata.get("score_count")
    score = metadata.get("score")
    return {
        "title": str(metadata.get("title") or ""),
        "media_type": media_type,
        "media_type_label": _readable(media_type),
        "media_id": media_id,
        "source": source,
        "image": str(app_tags.image_url(metadata.get("image") or settings.IMG_NONE) or ""),
        "date": _date_line(metadata, request.user),
        "has_score": score_count is not None,
        "score": None if score is None else str(score),
        "score_count": None if score_count is None else str(intcomma(score_count)),
        "genres": [str(genre) for genre in metadata.get("genres") or []],
        "synopsis": str(metadata.get("synopsis") or "") or None,
        "details": [
            {"label": _(label), "value": str(details[key])}
            for key, label in DETAIL_FIELDS
            if details.get(key)
        ],
        "studios": [str(studio) for studio in details.get("studios") or []],
        "already_in_list": already_in_list,
        "already_recommended": already_recommended,
    }


class ListSearchOptionSerializer(serializers.Serializer):
    """A media type choice."""

    value = serializers.CharField()
    label = serializers.CharField()


class ListSearchListSerializer(serializers.Serializer):
    """The list the page adds to."""

    id = serializers.IntegerField()
    name = serializers.CharField()
    url = serializers.CharField(help_text="The list's Django page.")
    smart = serializers.BooleanField(
        help_text="A smart list: Add New Item sends you back to the list, as on Django."
    )


class ListSearchResultSerializer(serializers.Serializer):
    """A provider search result card."""

    title = serializers.CharField(allow_blank=True)
    year = serializers.CharField(allow_null=True)
    image = serializers.CharField()
    media_type = serializers.CharField()
    source = serializers.CharField()
    media_id = serializers.CharField()
    status = serializers.CharField(allow_null=True)
    status_label = serializers.CharField(allow_null=True)
    already_in_list = serializers.BooleanField()
    already_recommended = serializers.BooleanField()


class ListSearchSerializer(serializers.Serializer):
    """A list's Add New Item or Add Recommendation page."""

    list = ListSearchListSerializer()
    mode = serializers.CharField(help_text="`add` or `recommend`.")
    media_types = ListSearchOptionSerializer(many=True)
    media_type = serializers.CharField()
    query = serializers.CharField(allow_blank=True)
    page = serializers.IntegerField()
    total_pages = serializers.IntegerField()
    error = serializers.CharField(allow_null=True)
    results = ListSearchResultSerializer(many=True)


class ListPreviewDetailSerializer(serializers.Serializer):
    """A row of the Details grid."""

    label = serializers.CharField()
    value = serializers.CharField()


class ListPreviewSerializer(serializers.Serializer):
    """A search result's details dialog."""

    title = serializers.CharField(allow_blank=True)
    media_type = serializers.CharField()
    media_type_label = serializers.CharField()
    media_id = serializers.CharField()
    source = serializers.CharField()
    image = serializers.CharField()
    date = serializers.CharField(allow_null=True)
    has_score = serializers.BooleanField()
    score = serializers.CharField(allow_null=True)
    score_count = serializers.CharField(allow_null=True)
    genres = serializers.ListField(child=serializers.CharField())
    synopsis = serializers.CharField(allow_null=True)
    details = ListPreviewDetailSerializer(many=True)
    studios = serializers.ListField(child=serializers.CharField())
    already_in_list = serializers.BooleanField()
    already_recommended = serializers.BooleanField()
