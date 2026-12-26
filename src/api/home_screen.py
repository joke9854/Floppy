"""The v2 Home screen's data for the new web app (v2 P4-A).

`GET /api/v1/home/` keeps its client shape (groups of rows of media records)
and loses what the screen shows: Airing's day, time and tags, the catch-up
counts and the In Progress card details. This builds the screen's own shape
from the same cached sections (`app.home_sections.build_home_sections`), with
every display value worked out by the helpers the Django templates use, so the
two Homes say the same thing.

Images are the proxied, sized URLs the templates render. Backdrops are read
from the cache only: Home never waits on a provider.
"""

from __future__ import annotations

from django.apps import apps
from django.conf import settings
from django.urls import reverse
from rest_framework import serializers

from app import backdrops, episode_names, helpers
from app.episode_names import EpisodeKey
from app.models import Item, MediaTypes, Status
from app.providers import fanart
from app.templatetags import app_tags

HOURS_PER_DAY = 24


def _poster(item, size: str, srcset_sizes: str = "") -> tuple[str, str]:
    """Return a card's proxied poster URL and its srcset ("" when none)."""
    image = app_tags.ct_poster(item) or settings.IMG_NONE
    url = app_tags.image_url(app_tags.tmdb_size(image, size))
    srcset = app_tags.tmdb_srcset(image, srcset_sizes) if srcset_sizes else ""
    return url, srcset


def _release_label(item, event) -> str:
    """Return "S2 E5", the event's own number, or the media type's name."""
    if item.season_number is not None and event.content_number:
        return f"S{item.season_number} E{event.content_number}"
    if event.readable_content_number:
        return str(event.readable_content_number)
    return str(app_tags.media_type_readable(item.media_type))


def _year(item) -> int | None:
    release = getattr(item, "release_datetime", None)
    return release.year if release else None


def _duration_label(seconds: int | None) -> str | None:
    """Return "46m", "16h 40m" or, from a day up, "1d 7h"; None without a time."""
    if not seconds:
        return None
    hours = seconds // 3600
    if hours < HOURS_PER_DAY:
        return helpers.seconds_to_hm(seconds) or None
    days, hours = divmod(hours, HOURS_PER_DAY)
    return f"{days}d {hours}h" if hours else f"{days}d"


def _in_progress_key(entry) -> EpisodeKey | None:
    """Return the episode an In Progress card names."""
    if entry.target_season_number is None or entry.target_episode_number is None:
        return None
    item = entry.item
    return EpisodeKey(
        item.media_id, item.source, entry.target_season_number, entry.target_episode_number
    )


def _recent_key(entry) -> EpisodeKey | None:
    """Return the episode a Recently Watched card names."""
    item, episode = entry.item, entry.watched_episode
    if episode is None:
        return None
    return EpisodeKey(
        item.media_id, item.source, episode.season_number, episode.episode_number
    )


def _release_key(entry) -> EpisodeKey | None:
    """Return the episode a release is, or None for another kind of release."""
    item, number = entry.event.item, entry.event.content_number
    if item.media_type != MediaTypes.SEASON.value or item.season_number is None or not number:
        return None
    return EpisodeKey(item.media_id, item.source, item.season_number, number)


def _episode_names(sections: dict, user) -> dict[EpisodeKey, str]:
    """Return the names of every episode the sections show, in one query.

    Read on each request, not cached with the sections, so a name that was
    just fetched shows on the next visit.
    """
    wanted: dict[EpisodeKey, set[str]] = {}
    releases = [entry for column in sections["airing"] for entry in column]
    for key, item in (
        *((_in_progress_key(entry), entry.item) for entry in sections["in_progress"]),
        *((_recent_key(entry), entry.item) for entry in sections["recent"]),
        *(
            (_release_key(entry), entry.event.item)
            for entry in (*releases, *sections["coming_soon"])
        ),
    ):
        if key is not None:
            wanted.setdefault(key, set()).update(
                (item.title, app_tags.display_title(item, user))
            )
    return episode_names.names_for(wanted)


def _in_progress_card(entry, user, names) -> dict:
    """One In Progress card, as ct/progress_card.html renders it."""
    item, media = entry.item, entry.media
    next_episode = app_tags.ct_next_episode(entry)
    url = app_tags.ct_episode_url(
        item, entry.target_season_number, entry.target_episode_number
    )
    if not url and next_episode:
        url = app_tags.next_episode_url(item, media)
    poster, srcset = _poster(
        getattr(media, "card_image_override", None) or item, "w342", "w185,w342,w500"
    )
    backdrop = app_tags.ct_card_backdrop(item)
    percent = entry.resume_percent
    if percent is None:
        percent = app_tags.safe_attr(media, "progress_percentage") or 0
    remaining = entry.remaining_seconds or None
    time_left = episodes_left = None
    if entry.kind == "show":
        time_left = _duration_label(entry.show_left_seconds)
        episodes_left = getattr(media, "episodes_left", None) or None
    episode = None
    check = None
    if next_episode:
        episode = {
            "season_number": next_episode["season_number"],
            "episode_number": next_episode["episode_number"],
            "title": names.get(_in_progress_key(entry)),
            "runtime_label": _duration_label(60 * (entry.episode_runtime_minutes or 0)),
        }
        check = {
            "source": next_episode["source"],
            "media_id": str(next_episode["media_id"]),
            "season_number": next_episode["season_number"],
            "episode_number": next_episode["episode_number"],
            "library_media_type": next_episode.get("library_media_type") or None,
        }
    return {
        "key": item.id,
        "kind": entry.kind,
        "media_type": item.media_type,
        "title": app_tags.display_title(item, user),
        "url": url or app_tags.media_url(item),
        "poster": poster,
        "poster_srcset": srcset,
        "backdrop": (
            app_tags.image_url(app_tags.tmdb_size(backdrop, "w780")) if backdrop else None
        ),
        "progress_percent": int(percent),
        "episode": episode,
        "check": check,
        "time_left": time_left,
        "episodes_left": episodes_left,
        "remaining_seconds": remaining,
        "remaining_label": helpers.seconds_to_hm(remaining) if remaining else None,
        "is_rewatch": bool(entry.is_rewatch),
        "year": None if next_episode else _year(item),
    }


def _status_choices() -> list[dict]:
    """Return the cards' status menu, as details_screen.status_choices does."""
    return [
        {"value": value, "label": str(app_tags.media_status_readable(value))}
        for value, _label in Status.choices
    ]


def _actions(media, item) -> dict:
    """Return a poster card's hover actions: its status menu and custom lists.

    The status posts to media_status (the detail page's quick menu), so only
    the status changes; a title the user does not track yet is added through
    media_save, as the detail page does.
    """
    if media is not None:
        status_url = reverse("media_status")
        fields = {"media_type": media.item.media_type, "instance_id": str(media.id)}
        status = getattr(media, "status", None) or None
    else:
        status_url = reverse("media_save")
        fields = {
            "media_id": str(item.media_id),
            "source": str(item.source),
            "media_type": str(item.media_type),
        }
        status = None
    return {
        "status": status,
        "status_url": status_url,
        "status_fields": fields,
        "lists_url": str(app_tags.media_view_url("lists_modal", item) or ""),
    }


def _coming_soon_actions(user, releases) -> dict[int, dict]:
    """Each Coming Soon release's actions, by event id, in a few queries.

    An episode's release acts on its show, as a season is not what the user
    adds to a list or gives a status; a movie's or other title's on itself.
    """
    targets: dict[int, Item] = {}
    show_keys = set()
    for entry in releases:
        item = entry.event.item
        if item.media_type == MediaTypes.SEASON.value:
            show_keys.add((item.media_id, item.source))
        else:
            targets[entry.event.id] = item
    shows: dict[tuple[str, str], Item] = {}
    if show_keys:
        for show in Item.objects.defer("watch_providers").filter(
            media_type=MediaTypes.TV.value,
            media_id__in={media_id for media_id, _ in show_keys},
            source__in={source for _, source in show_keys},
        ).order_by("-id"):
            shows[(show.media_id, show.source)] = show
    for entry in releases:
        item = entry.event.item
        if item.media_type == MediaTypes.SEASON.value:
            targets[entry.event.id] = shows.get((item.media_id, item.source), item)

    records: dict[int, object] = {}
    by_type: dict[str, set[int]] = {}
    for item in targets.values():
        by_type.setdefault(item.media_type, set()).add(item.id)
    for media_type, item_ids in by_type.items():
        try:
            model = apps.get_model("app", media_type)
        except LookupError:
            continue
        # Oldest first, so the latest entry of a rewatched title wins.
        for record in (
            model.objects.filter(user=user, item_id__in=item_ids)
            .select_related("item")
            .defer("item__watch_providers")
            .order_by("created_at")
        ):
            records[record.item_id] = record
    return {
        event_id: _actions(records.get(item.id), item)
        for event_id, item in targets.items()
    }


def _release(entry, user, names, poster_size: str, actions: dict | None = None) -> dict:
    """One Airing This Week or Coming Soon release."""
    event = entry.event
    item = event.item
    poster, srcset = _poster(item, poster_size, "w185,w342" if poster_size == "w342" else "")
    time = app_tags.user_event_time(event, user)
    return {
        "key": event.id,
        "title": item.title,
        "url": entry.url or app_tags.media_url(item),
        "poster": poster,
        "poster_srcset": srcset,
        "day": entry.day,
        "is_today": entry.is_today,
        # user_event_time reads "at 21:00"; the screen shows just the time.
        "time": time[3:] if time else None,
        "label": _release_label(item, event),
        "episode_title": names.get(_release_key(entry)),
        "tag": entry.tag,
        "actions": actions,
    }


def _landscape(entry, user) -> tuple[str | None, str]:
    """Return a Recently Watched card's wide picture and its srcset.

    A show's is the still of the episode watched last, a movie's its landscape
    poster (fanart.tv). Without one it is the backdrop; (None, "") while there
    is none of these, so the card shows the poster, cropped. Cache only.
    """
    episode = entry.watched_episode
    image = None
    if episode:
        image = episode.still or backdrops.cached_episode_still(
            entry.item, episode.season_number, episode.episode_number, user
        )
    elif entry.item.media_type == MediaTypes.MOVIE.value:
        image = fanart.cached(entry.item, "landscape")
    image = image or app_tags.ct_card_backdrop(entry.item)
    if not image:
        return None, ""
    return (
        app_tags.image_url(app_tags.tmdb_size(image, "w500")),
        app_tags.tmdb_srcset(image, "w300,w500,w780"),
    )


def _recent_card(entry, user, names) -> dict:
    """One Recently Watched card: a wide picture with the title under it."""
    item, media = entry.item, entry.media
    if item.media_type == MediaTypes.SEASON.value:
        title = app_tags.season_card_title(item)
    else:
        title = app_tags.display_title(item, user)
    poster, srcset = _poster(item, "w342", "w185,w342,w500")
    landscape, landscape_srcset = _landscape(entry, user)
    episode = entry.watched_episode
    if entry.subtitle_override:
        subtitle = str(app_tags.ct_relative_day(entry.subtitle_override))
    else:
        year = _year(item)
        subtitle = str(year) if year else ""
    return {
        "key": item.id,
        "media_type": item.media_type,
        "title": title,
        "url": app_tags.media_url(item),
        "poster": poster,
        "poster_srcset": srcset,
        "landscape": landscape,
        "landscape_srcset": landscape_srcset,
        "episode_label": (
            f"S{episode.season_number} E{episode.episode_number}" if episode else None
        ),
        "episode_title": names.get(_recent_key(entry)),
        "subtitle": subtitle,
        "status": getattr(media, "status", None) if media is not None else None,
        "actions": _actions(media, item),
    }


def build_home_screen(user) -> dict:
    """Return the Home screen's summary and sections for ``user``."""
    from app import home_sections

    sections = home_sections.build_home_sections(user)
    app_tags.ct_prefetch_posters([*sections["in_progress"], *sections["recent"]], "item")
    airing = [entry for column in sections["airing"] for entry in column]
    coming_actions = _coming_soon_actions(user, sections["coming_soon"])
    names = _episode_names(sections, user)
    return {
        "refreshing": sections["refreshing"],
        "track_time": settings.TRACK_TIME,
        "mobile_grid_layout": user.mobile_grid_layout,
        "progress_card_layout": user.progress_card_layout,
        "summary": {
            "catch_up": sections["catch_up"],
            "catch_up_shows": sections["catch_up_shows"],
            "airing_count": sections["airing_count"],
        },
        "in_progress": [
            _in_progress_card(entry, user, names) for entry in sections["in_progress"]
        ],
        "in_progress_kinds": list(sections["in_progress_kinds"]),
        "airing": [_release(entry, user, names, "w154") for entry in airing],
        "recent": [_recent_card(entry, user, names) for entry in sections["recent"]],
        "coming_soon": [
            _release(entry, user, names, "w342", coming_actions.get(entry.event.id))
            for entry in sections["coming_soon"]
        ],
        "statuses": _status_choices(),
    }


class HomeEpisodeSerializer(serializers.Serializer):
    """The episode an In Progress card names."""

    season_number = serializers.IntegerField()
    episode_number = serializers.IntegerField()
    title = serializers.CharField(
        allow_null=True,
        help_text="The episode's own name; null when unknown (or just its number).",
    )
    runtime_label = serializers.CharField(
        allow_null=True, help_text='The episode\'s length, such as "46m".'
    )


class HomeCheckTargetSerializer(serializers.Serializer):
    """What the card's check marks watched, in the episode ensure route's terms."""

    source = serializers.CharField()
    media_id = serializers.CharField()
    season_number = serializers.IntegerField()
    episode_number = serializers.IntegerField()
    library_media_type = serializers.CharField(allow_null=True)


class HomeInProgressCardSerializer(serializers.Serializer):
    """An In Progress card."""

    key = serializers.IntegerField(help_text="The item id; stable per card.")
    kind = serializers.ChoiceField(choices=("movie", "show"))
    media_type = serializers.CharField()
    title = serializers.CharField()
    url = serializers.CharField(help_text="The Django page the card opens.")
    poster = serializers.CharField()
    poster_srcset = serializers.CharField(allow_blank=True)
    backdrop = serializers.CharField(
        allow_null=True, help_text="Cached backdrop only; null shows the poster."
    )
    progress_percent = serializers.IntegerField()
    episode = HomeEpisodeSerializer(allow_null=True)
    check = HomeCheckTargetSerializer(
        allow_null=True, help_text="Null when there is no episode to mark."
    )
    time_left = serializers.CharField(
        allow_null=True,
        help_text=(
            'All of a show\'s episodes left, such as "16h 40m" or "1d 7h"; an '
            "estimate when some episodes have no stored runtime."
        ),
    )
    episodes_left = serializers.IntegerField(
        allow_null=True, help_text="A show's released episodes left to watch."
    )
    remaining_seconds = serializers.IntegerField(allow_null=True)
    remaining_label = serializers.CharField(allow_null=True)
    is_rewatch = serializers.BooleanField()
    year = serializers.IntegerField(allow_null=True)


class HomeStatusChoiceSerializer(serializers.Serializer):
    """One status in a card's status menu."""

    value = serializers.CharField()
    label = serializers.CharField()


class HomeCardActionsSerializer(serializers.Serializer):
    """A poster card's hover actions: the status menu and custom lists."""

    status = serializers.CharField(allow_null=True, help_text="Null when untracked.")
    status_url = serializers.CharField(
        help_text="Post `status` with `status_fields` here (form fields, JSON answer)."
    )
    status_fields = serializers.DictField(child=serializers.CharField())
    lists_url = serializers.CharField(
        allow_blank=True, help_text="The custom lists dialog's data; empty when none."
    )


class HomeReleaseSerializer(serializers.Serializer):
    """A release in Airing This Week or Coming Soon."""

    key = serializers.IntegerField(help_text="The event id.")
    title = serializers.CharField()
    url = serializers.CharField()
    poster = serializers.CharField()
    poster_srcset = serializers.CharField(allow_blank=True)
    day = serializers.DateField()
    is_today = serializers.BooleanField()
    time = serializers.CharField(
        allow_null=True, help_text="In the user's time format; null when unknown."
    )
    label = serializers.CharField(help_text='"S2 E5", or the release kind.')
    episode_title = serializers.CharField(
        allow_null=True,
        help_text="The episode's own name; null when unknown (or just its number).",
    )
    tag = serializers.ChoiceField(choices=("premiere", "finale"), allow_null=True)
    actions = HomeCardActionsSerializer(
        allow_null=True, help_text="Coming Soon only; null in Airing This Week."
    )


class HomeRecentCardSerializer(serializers.Serializer):
    """A Recently Watched card."""

    key = serializers.IntegerField()
    media_type = serializers.CharField()
    title = serializers.CharField()
    url = serializers.CharField()
    poster = serializers.CharField()
    poster_srcset = serializers.CharField(allow_blank=True)
    landscape = serializers.CharField(
        allow_null=True,
        help_text=(
            "The still of the episode watched last, a movie's landscape poster, "
            "or the backdrop; null shows the poster."
        ),
    )
    landscape_srcset = serializers.CharField(allow_blank=True)
    episode_label = serializers.CharField(
        allow_null=True, help_text='The episode watched last, "S2 E5"; null for a movie.'
    )
    episode_title = serializers.CharField(
        allow_null=True,
        help_text="That episode's own name; null when unknown (or just its number).",
    )
    subtitle = serializers.CharField(
        allow_blank=True, help_text='When it was watched ("Today", "2 Nov"), else the year.'
    )
    status = serializers.CharField(allow_null=True)
    actions = HomeCardActionsSerializer()


class HomeSummarySerializer(serializers.Serializer):
    """The header counts."""

    catch_up = serializers.IntegerField(help_text="Aired episodes not yet watched.")
    catch_up_shows = serializers.IntegerField()
    airing_count = serializers.IntegerField()


class HomeScreenSerializer(serializers.Serializer):
    """The Home screen: header counts and its four sections, in order."""

    refreshing = serializers.BooleanField(
        help_text=(
            "The sections are a saved copy that is being rebuilt: read them "
            "again in a few seconds."
        )
    )
    track_time = serializers.BooleanField(
        help_text=(
            "The instance records watch times. When false a check sends the "
            "local date only, as the Django forms do."
        )
    )
    mobile_grid_layout = serializers.CharField(
        help_text='Poster cards per row on phones: "compact" (3) or "comfortable" (2).'
    )
    progress_card_layout = serializers.CharField(
        help_text=(
            'Where the In Progress cards put their check: "title" (beside the '
            'title) or "picture" (on the picture).'
        )
    )
    summary = HomeSummarySerializer()
    in_progress = HomeInProgressCardSerializer(many=True)
    in_progress_kinds = serializers.ListField(child=serializers.CharField())
    airing = HomeReleaseSerializer(many=True)
    recent = HomeRecentCardSerializer(many=True)
    coming_soon = HomeReleaseSerializer(many=True)
    statuses = HomeStatusChoiceSerializer(many=True, help_text="The cards' status menu.")
