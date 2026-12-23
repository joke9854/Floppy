"""The web Search screen (v2 P4-M1).

`GET /api/v1/search/screen/` reads the Django Search page's own context
(`build_media_search_context`): the type chips, the source options, the
library matches, the provider results with their pagination, and the music
groups. Each result row is computed with the same template-tag functions as
`ct/search_row.html`, so the web page shows what the Django page shows.
"""

from __future__ import annotations

from django.conf import settings
from django.template.defaultfilters import slugify
from django.urls import reverse
from django.utils.translation import gettext as _
from rest_framework import serializers

from app.models import MediaTypes, Status
from app.search_views import build_command_palette, build_media_search_context
from app.templatetags import app_tags
from users.templatetags import user_tags

from .search_history import SearchHistoryEntrySerializer, history_rows


def _get(obj, key, default=None):
    """Read a field from a provider dict or a model instance."""
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _text(value) -> str | None:
    text = str(value).strip() if value not in (None, "") else ""
    return text or None


def _image(value) -> str | None:
    """Return the image URL as the music cards show it (no placeholder)."""
    if not value or value == settings.IMG_NONE:
        return None
    return str(app_tags.image_url(value) or "") or None


def _status_display(media) -> str:
    getter = getattr(media, "get_status_display", None)
    return str(getter()) if callable(getter) else ""


def _state_line(media, status, user) -> str | None:
    """Return the detail line of a tracked row (search_row.html)."""
    if status == Status.IN_PROGRESS.value:
        next_label = app_tags.ct_library_subtitle(media)
        if next_label != _status_display(media):
            return str(next_label) or None
    elif status == Status.COMPLETED.value:
        end_date = app_tags.safe_attr(media, "aggregated_end_date")
        if end_date is None:
            end_date = getattr(media, "end_date", None)
        if end_date:
            return _("Watched %(value_1)s") % {
                "value_1": user_tags.user_date_format(end_date, user),
            }
    elif status == Status.PLANNING.value and getattr(media, "created_at", None):
        return _("Added %(value_1)s") % {
            "value_1": user_tags.user_date_format(media.created_at, user),
        }
    return None


def _row(entry, user) -> dict:
    item = entry.get("item")
    media = entry.get("media")
    media_type = _get(item, "media_type")

    meta = ""
    try:
        meta = str(app_tags.media_type_readable(media_type))
    except (ValueError, KeyError):
        meta = str(media_type or "")
    year = app_tags.release_year(item, media)
    if year:
        meta = f"{meta} · {year}"

    poster = app_tags.ct_poster(item) or settings.IMG_NONE
    row = {
        "title": str(app_tags.display_title(item, user) or ""),
        "meta": meta,
        "image": str(app_tags.image_url(app_tags.tmdb_size(poster, "w92")) or ""),
        "url": str(app_tags.media_url(item) or ""),
        "tracked": media is not None,
        "status": None,
        "status_label": None,
        "state_line": None,
        "track": {
            "media_type": str(media_type or ""),
            "source": str(_get(item, "source") or ""),
            "media_id": str(_get(item, "media_id") or ""),
        },
    }
    if media is not None:
        status = getattr(media, "aggregated_status", None) or getattr(
            media,
            "status",
            "",
        )
        row["status"] = slugify(status) or None
        row["status_label"] = _status_display(media) or None
        row["state_line"] = _state_line(media, status, user)
    return row


def _local_artist(tracker, user) -> dict:
    return {
        "name": str(tracker.artist.name),
        "image": _image(getattr(tracker.artist, "image", None)),
        "url": str(app_tags.music_artist_url(tracker.artist) or ""),
        "status": slugify(tracker.status) or None,
        "score": _text(app_tags.score_display(tracker.score, user))
        if tracker.score
        else None,
    }


def _album_subtitle(album) -> str | None:
    album_credits = list(album.artist_credits.all())
    if album_credits:
        line = "".join(
            f"{credit.artist.name}"
            f"{app_tags.music_artist_join_phrase(credit.join_phrase)}"
            for credit in album_credits
        ).strip()
    elif album.artist:
        line = str(album.artist.name)
    else:
        line = ""
    if album.release_date:
        year = album.release_date.strftime("%Y")
        line = f"{line} • {year}" if line else year
    return line or None


def _local_album(tracker, user) -> dict:
    album = tracker.album
    return {
        "title": str(album.title),
        "subtitle": _album_subtitle(album),
        "image": _image(album.image),
        "url": str(app_tags.music_album_url(album) or ""),
        "status": slugify(tracker.status) or None,
        "score": _text(app_tags.score_display(tracker.score, user))
        if tracker.score
        else None,
    }


def _online_artist(artist) -> dict:
    kind = _text(_get(artist, "type"))
    begin_year = _text(_get(artist, "begin_year"))
    artist_id = _get(artist, "artist_id")
    return {
        "name": str(_get(artist, "name") or ""),
        "subtitle": " • ".join(part for part in (kind, begin_year) if part) or None,
        "disambiguation": _text(_get(artist, "disambiguation")),
        "image": _image(_get(artist, "image")),
        "url": reverse("create_artist_from_search", args=[artist_id])
        if artist_id
        else None,
    }


def _online_release(release) -> dict:
    artist_name = _text(_get(release, "artist_name"))
    release_date = _text(_get(release, "release_date"))
    parts = [part for part in (artist_name, release_date[:4] if release_date else None) if part]
    release_id = _get(release, "release_id")
    return {
        "title": str(_get(release, "title") or ""),
        "subtitle": " • ".join(parts) or None,
        "image": _image(_get(release, "image")),
        "url": reverse("create_album_from_search", args=[release_id])
        if release_id
        else None,
    }


def _music(context, user) -> dict:
    return {
        "local_artists": {
            "total": int(context.get("local_music_artists_total") or 0),
            "rows": [
                _local_artist(t, user) for t in context.get("local_music_artists", [])
            ],
        },
        "local_albums": {
            "total": int(context.get("local_music_albums_total") or 0),
            "rows": [
                _local_album(t, user) for t in context.get("local_music_albums", [])
            ],
        },
        "online_artists": [
            _online_artist(a) for a in context.get("music_online_artists", [])
        ],
        "online_releases": [
            _online_release(r) for r in context.get("music_online_releases", [])
        ],
    }


def build_search_screen(request) -> dict:
    """Return the Search screen for ``request`` (a Django request)."""
    context = build_media_search_context(request)
    user = request.user
    data = context.get("data") or {}
    media_type = context["media_type"]
    is_music = media_type == MediaTypes.MUSIC.value

    label = context.get("provider_error_label")
    error = (
        _("%(value_1)s is currently unavailable. Please try again shortly.")
        % {"value_1": label}
        if label
        else None
    )

    page = int(data.get("page") or 1)
    total_pages = int(data.get("total_pages") or 0)
    total_results = int(data.get("total_results") or 0)
    pages = app_tags.get_pagination_range(page, total_pages, 2) if total_pages > 1 else []

    local_rows = []
    if not is_music:
        local_rows = [_row(entry, user) for entry in context.get("local_results", [])]
    result_rows = []
    if not is_music:
        result_rows = [_row(entry, user) for entry in data.get("results", [])]

    return {
        "query": request.GET.get("q", ""),
        "media_type": media_type,
        "search_types": [
            {"value": str(t["value"]), "label": str(t["display"])}
            for t in app_tags.get_search_media_types(user)
        ],
        "source": context.get("source") or None,
        "source_options": [
            {"value": str(o.value), "label": str(o.label)}
            for o in context.get("source_options") or []
        ],
        "error": error,
        "local": {
            "total": int(context.get("local_results_total") or 0),
            "limit": int(context.get("local_results_limit") or 0),
            "rows": local_rows,
        },
        "results": {
            "page": page,
            "total_pages": total_pages,
            "total_results": total_results,
            "pages": pages,
            "rows": result_rows,
        },
        "music": _music(context, user) if is_music else None,
        "history": history_rows(user),
    }


def build_search_palette(request) -> dict:
    """Return the shell's search palette (v2 P4-M2) for ``request``.

    The Django palette's own results: matching pages, saved-library matches
    and the media type (with its plural label) of the online search hand-off:
    the request's ``media_type``, else the user's last search type, as the
    Django top bar's search form sends it.
    """
    context = build_command_palette(
        request,
        default_media_type=getattr(request.user, "last_search_type", "") or "",
    )
    media_type = context["media_type"]
    try:
        media_type_label = str(app_tags.media_type_readable_plural(media_type))
    except (ValueError, KeyError):
        media_type_label = str(media_type)
    return {
        "query": context["query"],
        "media_type": media_type,
        "media_type_label": media_type_label,
        "pages": [
            {
                "group": str(page["group"]),
                "title": str(page["title"]),
                "url": str(page["url"]),
            }
            for page in context["pages"]
        ],
        "library": [
            {
                "title": str(match.get("title") or ""),
                "subtitle": _text(match.get("subtitle")),
                "image": _image(match.get("image")),
                "url": str(match.get("url") or ""),
            }
            for match in context["library"]
        ],
        "history": [] if context["query"] else history_rows(request.user),
    }


class SearchOptionSerializer(serializers.Serializer):
    """The Search screen's Option."""

    value = serializers.CharField()
    label = serializers.CharField()


class SearchTrackSerializer(serializers.Serializer):
    """The Search screen's Track."""

    media_type = serializers.CharField()
    source = serializers.CharField()
    media_id = serializers.CharField()


class SearchRowSerializer(serializers.Serializer):
    """The Search screen's Row."""

    title = serializers.CharField()
    meta = serializers.CharField()
    image = serializers.CharField()
    url = serializers.CharField()
    tracked = serializers.BooleanField()
    status = serializers.CharField(allow_null=True)
    status_label = serializers.CharField(allow_null=True)
    state_line = serializers.CharField(allow_null=True)
    track = SearchTrackSerializer()


class SearchLocalSerializer(serializers.Serializer):
    """The Search screen's Local."""

    total = serializers.IntegerField()
    limit = serializers.IntegerField()
    rows = SearchRowSerializer(many=True)


class SearchResultsSerializer(serializers.Serializer):
    """The Search screen's Results."""

    page = serializers.IntegerField()
    total_pages = serializers.IntegerField()
    total_results = serializers.IntegerField(
        help_text="Results across all pages, as the provider counts them."
    )
    pages = serializers.ListField(
        child=serializers.IntegerField(allow_null=True),
        help_text="Page numbers to show; null is an ellipsis.",
    )
    rows = SearchRowSerializer(many=True)


class SearchMusicLocalArtistSerializer(serializers.Serializer):
    """The Search screen's Music local artist."""

    name = serializers.CharField()
    image = serializers.CharField(allow_null=True)
    url = serializers.CharField()
    status = serializers.CharField(allow_null=True)
    score = serializers.CharField(allow_null=True)


class SearchMusicLocalAlbumSerializer(serializers.Serializer):
    """The Search screen's Music local album."""

    title = serializers.CharField()
    subtitle = serializers.CharField(allow_null=True)
    image = serializers.CharField(allow_null=True)
    url = serializers.CharField()
    status = serializers.CharField(allow_null=True)
    score = serializers.CharField(allow_null=True)


class SearchMusicLocalArtistsSerializer(serializers.Serializer):
    """The Search screen's Music local artists."""

    total = serializers.IntegerField()
    rows = SearchMusicLocalArtistSerializer(many=True)


class SearchMusicLocalAlbumsSerializer(serializers.Serializer):
    """The Search screen's Music local albums."""

    total = serializers.IntegerField()
    rows = SearchMusicLocalAlbumSerializer(many=True)


class SearchMusicOnlineArtistSerializer(serializers.Serializer):
    """The Search screen's Music online artist."""

    name = serializers.CharField()
    subtitle = serializers.CharField(allow_null=True)
    disambiguation = serializers.CharField(allow_null=True)
    image = serializers.CharField(allow_null=True)
    url = serializers.CharField(allow_null=True)


class SearchMusicOnlineReleaseSerializer(serializers.Serializer):
    """The Search screen's Music online release."""

    title = serializers.CharField()
    subtitle = serializers.CharField(allow_null=True)
    image = serializers.CharField(allow_null=True)
    url = serializers.CharField(allow_null=True)


class SearchMusicSerializer(serializers.Serializer):
    """The Search screen's Music."""

    local_artists = SearchMusicLocalArtistsSerializer()
    local_albums = SearchMusicLocalAlbumsSerializer()
    online_artists = SearchMusicOnlineArtistSerializer(many=True)
    online_releases = SearchMusicOnlineReleaseSerializer(many=True)


class SearchScreenSerializer(serializers.Serializer):
    """The Search screen's Screen."""

    query = serializers.CharField(allow_blank=True)
    media_type = serializers.CharField()
    search_types = SearchOptionSerializer(many=True)
    source = serializers.CharField(allow_null=True)
    source_options = SearchOptionSerializer(many=True)
    error = serializers.CharField(allow_null=True)
    local = SearchLocalSerializer()
    results = SearchResultsSerializer()
    music = SearchMusicSerializer(allow_null=True)
    history = SearchHistoryEntrySerializer(many=True)


class PalettePageSerializer(serializers.Serializer):
    """A page the search palette can jump to."""

    group = serializers.CharField()
    title = serializers.CharField()
    url = serializers.CharField(help_text="The Django page's path.")


class PaletteLibrarySerializer(serializers.Serializer):
    """A saved-library match in the search palette."""

    title = serializers.CharField()
    subtitle = serializers.CharField(allow_null=True)
    image = serializers.CharField(allow_null=True)
    url = serializers.CharField(help_text="The Django page's path.")


class SearchPaletteSerializer(serializers.Serializer):
    """The shell's search palette."""

    query = serializers.CharField(allow_blank=True)
    media_type = serializers.CharField(
        help_text="The media type the online search hand-off uses.",
    )
    media_type_label = serializers.CharField()
    pages = PalettePageSerializer(many=True)
    library = PaletteLibrarySerializer(many=True)
    history = SearchHistoryEntrySerializer(
        many=True, help_text="The user's past searches; empty once something is typed."
    )
