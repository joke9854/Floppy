"""The web comic issue page's data: the Django comic issue page, as JSON.

`app.media_details_views.build_media_details_context` is the page's own
builder, so this shows the same issue as /details/comicvine/comicissue/<id>/
(`comic_issue_details.html`): the cover, the volume it belongs to, issue
number and cover date, how many times it was read, the rating, the synopsis,
the Details and Authors rows and the Collection section.
"""

from __future__ import annotations

from django.urls import NoReverseMatch, reverse
from rest_framework import serializers

from app.models import MediaTypes
from app.templatetags import app_tags
from users.appearance import resolved_detail_layouts

from .details_screen import (
    DetailCollectionSerializer,
    DetailInfoSerializer,
    DetailNamedLinkSerializer,
    DetailTrackingSerializer,
    _authors,
    _collection_entry,
    _image,
    _text,
    _tracking,
    plain_text,
)

# The page's sidebar sections (users.appearance "comic_issue"), in its order.
_SIDEBAR = ("details", "authors", "collection")


def _sections(user) -> list[str]:
    """Return the sidebar sections the user's detail layout shows, in its order."""
    layouts = resolved_detail_layouts(
        getattr(user, "detail_page_layouts", {}) if user.is_authenticated else {}
    )
    order = layouts.get("comic_issue", {}).get("sidebar", [])
    return [key for key in order if key in _SIDEBAR]


def _volume_url(media) -> str | None:
    details = media.get("details") or {}
    volume_id = _text(details.get("volume_id"))
    if not volume_id:
        return None
    try:
        return reverse(
            "media_details",
            kwargs={
                "source": media.get("source"),
                "media_type": MediaTypes.COMIC.value,
                "media_id": volume_id,
                "title": app_tags.slug(_text(details.get("volume_name")) or "title"),
            },
        )
    except NoReverseMatch:
        return None


def _collection(context, user) -> dict | None:
    """Return the Collection section, kept when empty (the page always shows it)."""
    if context.get("public_view") or not user.is_authenticated:
        return None
    entries = list(context.get("collection_entries") or [])
    if not entries and context.get("collection_entry"):
        entries = [context["collection_entry"]]
    return {
        "stats": [],
        "entries": [
            _collection_entry(entry, MediaTypes.COMIC_ISSUE.value, user)
            for entry in entries
        ],
    }


def build_issue_screen(request, source, media_id) -> dict | object:
    """Return the issue page for the web, or the page's redirect."""
    from django.http import HttpResponse

    from app.media_details_views import build_media_details_context

    built = build_media_details_context(
        request,
        source,
        MediaTypes.COMIC_ISSUE.value,
        media_id,
        "",
        secondary=False,
    )
    if isinstance(built, HttpResponse):
        return built
    context, _template = built
    media = context["media"]
    user = request.user
    details = media.get("details") or {}
    public = bool(context.get("public_view")) or not user.is_authenticated
    number = _text(details.get("issue_number"))
    volume = _text(details.get("volume_name"))
    cover_date = _text(details.get("cover_date"))
    plays = list(context.get("user_medias") or []) if not public else []
    return {
        "media_type": MediaTypes.COMIC_ISSUE.value,
        "source": _text(media.get("source")),
        "media_id": _text(media.get("media_id")),
        "title": _text(app_tags.display_title(media, user)),
        "volume_name": volume,
        "volume_url": _volume_url(media),
        "issue_number": number,
        "cover_date": cover_date,
        "cover": _image(media.get("image"), "w500"),
        "synopsis": plain_text(media.get("synopsis")),
        "read": context.get("current_instance") is not None and not public,
        "read_count": len(plays),
        "tracking": None if public else _tracking(request, context),
        "sections": _sections(user),
        "info": [
            {"label": label, "value": value}
            for label, value in (
                ("Issue number", number),
                ("Volume name", volume),
                ("Cover date", cover_date),
            )
            if value
        ],
        "authors": _authors(context),
        "collection": _collection(context, user),
        "public": public,
    }


class IssueScreenSerializer(serializers.Serializer):
    """The web comic issue page."""

    media_type = serializers.CharField(help_text="comicissue, for the track dialog.")
    source = serializers.CharField()
    media_id = serializers.CharField()
    title = serializers.CharField()
    volume_name = serializers.CharField(allow_blank=True)
    volume_url = serializers.CharField(
        allow_null=True, help_text="The volume's page, the title's link."
    )
    issue_number = serializers.CharField(allow_blank=True)
    cover_date = serializers.CharField(allow_blank=True)
    cover = serializers.CharField()
    synopsis = serializers.CharField(allow_blank=True)
    read = serializers.BooleanField(help_text="Tracked: the button says Read.")
    read_count = serializers.IntegerField(help_text="Read N times; 0 on a public view.")
    tracking = DetailTrackingSerializer(
        allow_null=True, help_text="The rating, lists and history; None when public."
    )
    sections = serializers.ListField(
        child=serializers.CharField(),
        help_text="details, authors and collection, as the user's layout shows them.",
    )
    info = DetailInfoSerializer(many=True)
    authors = DetailNamedLinkSerializer(many=True)
    collection = DetailCollectionSerializer(
        allow_null=True, help_text="Owned copies; None when public."
    )
    public = serializers.BooleanField()
