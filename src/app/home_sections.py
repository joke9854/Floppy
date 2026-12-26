"""Fixed CineTrack Home sections (v2 Home).

In Progress, Airing This Week, Recently Watched and Coming Soon, in that order.
They read only local data (watch history and calendar events), are cached per
user per day with the Home cache keys, and are cleared by the same writes
(``clear_home_row_cache_for_user``).
"""

import logging
import time
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import NamedTuple

from django.apps import apps
from django.conf import settings
from django.core.cache import cache
from django.db.models import Count, Max, Q
from django.urls import reverse
from django.utils import timezone

from app.activity_builders import _annotate_home_card_images
from app.cache_utils import (
    HOME_ROW_CACHE_PREFIX,
    HOME_ROW_CACHE_TTL,
    HOME_SECTIONS_KEEP_SECONDS,
    home_row_generation,
    register_home_row_cache_key,
)
from app.models import (
    TV,
    Anime,
    BasicMedia,
    Episode,
    Item,
    MediaTypes,
    Movie,
    PlaybackProgress,
    Season,
    Sources,
    Status,
)
from app.models.episode_runtimes import prefill_episode_runtime_index
from app.models.manager import released_episode_breakdowns
from app.models.media import RUNTIME_UNKNOWN_AIRED
from app.services.item_merge import dedupe_cross_provider_items
from app.templatetags.app_tags import slug
from events.models import Event
from events.notifications import annotate_finale_events

logger = logging.getLogger(__name__)

IN_PROGRESS_SHOW_STATUSES = (
    Status.IN_PROGRESS.value,
    Status.PLANNING.value,
    Status.COMPLETED.value,
)
IN_PROGRESS_MOVIE_STATUSES = (Status.IN_PROGRESS.value, Status.PLANNING.value)
# Enough for a long backlog of shows in progress (97 on one real library).
IN_PROGRESS_LIMIT = 50
# A movie resumes after the first two minutes and before its last 5%: earlier is
# a false start, later is as good as finished.
MOVIE_RESUME_MIN_SECONDS = 120
MOVIE_RESUME_MAX_FRACTION = 0.95
AIRING_LIMIT = 6
COMING_SOON_DAYS = 90
COMING_SOON_LIMIT = 12
RECENT_LIMIT = 12
# Episode rows scanned for Recently Watched: binges repeat a show, so the
# scan is wider than the shelf, but bounded.
RECENT_EPISODE_SCAN = 300
# How long one queued rebuild keeps others from being queued.
REFRESH_AGAIN_SECONDS = 60
HOME_CARD_UNREAD_ITEM_FIELDS = ("watch_providers",)


class WatchedEpisode(NamedTuple):
    """The episode a Recently Watched card names, and its still when it has one."""

    season_number: int
    episode_number: int
    still: str | None


@dataclass
class HomeRowEntry:
    """One Home card: a tracked (or untracked) item and its media record."""

    item: Item
    media: object | None = None
    use_podcast_show: bool = False
    podcast_show: object | None = None
    show_progress_controls: bool = True
    subtitle_override: object | None = None
    # Movies in In Progress: the resume position as a percentage of the runtime.
    resume_percent: int | None = None
    # Shows in Recently Watched: the episode watched last.
    watched_episode: WatchedEpisode | None = None


class _PartWatched(NamedTuple):
    """A show's latest part-watched episode, as the In Progress row reads it."""

    updated_at: datetime
    item_id: int
    season_number: int | None
    episode_number: int | None
    position_seconds: int
    duration_seconds: int | None


@dataclass
class ContinueEntry(HomeRowEntry):
    """An In Progress card: the Home card plus the episode it points at and its progress."""

    # Shows: the episode the card names (its part-watched episode, else the next one).
    target_item_id: int | None = None
    target_season_number: int | None = None
    target_episode_number: int | None = None
    target_title: str | None = None
    position_seconds: int | None = None
    duration_seconds: int | None = None
    # Duration minus position, when the runtime is known.
    remaining_seconds: int | None = None
    # Shows: the named episode's runtime, and what is left of the show (less the
    # part already played). None when no runtime is known.
    episode_runtime_minutes: int | None = None
    show_left_seconds: int | None = None
    watched_count: int | None = None
    released_count: int | None = None
    is_rewatch: bool = False
    last_activity: datetime | None = None

    @property
    def kind(self) -> str:
        """Return "movie" or "show", the row's type filter."""
        return "movie" if self.item.media_type == MediaTypes.MOVIE.value else "show"

    def check_target(self) -> dict | None:
        """Return the episode the card's check marks watched, in episode_save's fields."""
        if self.target_season_number is None or self.target_episode_number is None:
            return None
        return {
            "media_id": self.item.media_id,
            "source": self.item.source,
            "season_number": self.target_season_number,
            "episode_number": self.target_episode_number,
            "library_media_type": self.item.library_media_type,
            "episode_title": self.target_title,
        }


@dataclass
class AiringEntry:
    """One release in Airing This Week or Coming Soon."""

    event: Event
    day: date
    is_today: bool
    tag: str | None  # "premiere", "finale" or None
    url: str | None = None  # the episode's page, when the release is one


def _airing_url(event: Event) -> str | None:
    """Return the released episode's detail URL, or None for other releases."""
    item = event.item
    if (
        item.media_type != MediaTypes.SEASON.value
        or item.season_number is None
        or event.content_number is None
    ):
        return None
    name = (
        "anime_episode_details"
        if item.library_media_type == MediaTypes.ANIME.value
        else "episode_details"
    )
    return reverse(
        name,
        kwargs={
            "source": item.source,
            "media_id": item.media_id,
            "title": slug(item.title) or "item",
            "season_number": item.season_number,
            "episode_number": event.content_number,
        },
    )


def _airing_entries(events: list[Event], today: date) -> list[AiringEntry]:
    entries = []
    # The notifications' rule: a season's highest known episode is its finale.
    for event in annotate_finale_events(events):
        tag = None
        if event.content_number == 1:
            tag = "premiere"
        elif event._is_season_finale:
            tag = "finale"
        day = timezone.localtime(event.datetime).date()
        entries.append(
            AiringEntry(event, day, day == today, tag, _airing_url(event)),
        )
    return entries


def _airing_this_week(user, today: date, scope) -> tuple[list[AiringEntry], int]:
    """Return the next AIRING_LIMIT releases this week and the week's total."""
    queryset = Event.objects.get_user_events(
        user, today, today + timedelta(days=6), scope
    )
    events = list(queryset[:AIRING_LIMIT])
    total = len(events) if len(events) < AIRING_LIMIT else queryset.count()
    return _airing_entries(events, today), total


def _title_key(media_type: str, media_id: str, item_id: int) -> tuple:
    """Return the key that makes a show one title (its seasons share it)."""
    if media_type == MediaTypes.SEASON.value:
        return ("show", media_id)
    return ("item", item_id)


def _coming_soon(user, today: date, scope) -> list[AiringEntry]:
    """Upcoming releases after this week, soonest first, one per title.

    A title that airs this week is left out, so it never shows in both.
    """
    week = Event.objects.get_user_events(user, today, today + timedelta(days=6), scope)
    airing_keys = {
        _title_key(media_type, media_id, item_id)
        for media_type, media_id, item_id in week.values_list(
            "item__media_type",
            "item__media_id",
            "item_id",
        )
    }
    upcoming = Event.objects.get_user_events(
        user,
        today + timedelta(days=7),
        today + timedelta(days=COMING_SOON_DAYS),
        scope,
    )
    seen = set()
    events = []
    for event in upcoming:
        key = _title_key(event.item.media_type, event.item.media_id, event.item_id)
        if key in airing_keys or key in seen:
            continue
        seen.add(key)
        events.append(event)
        if len(events) >= COMING_SOON_LIMIT:
            break
    return _airing_entries(events, today)


def build_continue_watching(user) -> list[ContinueEntry]:
    """Return the In Progress row: shows and movies with real progress, latest first.

    A show needs a watched episode and a released episode still unwatched, or
    a part-watched episode. A Planning show qualifies only through a
    part-watched episode; a Completed show only through a newer released
    episode. A show in an open rewatch pass qualifies while its rewatch still
    has a next episode. Every show must also have a next (or part-watched)
    episode in a tracked season, the one its card marks. A flat anime
    (tracked by count, no episodes) needs progress above zero and below its
    released episodes; Planning never
    qualifies. A movie needs a resume position between MOVIE_RESUME_MIN_SECONDS
    and MOVIE_RESUME_MAX_FRACTION of its runtime; a Completed movie with one is a
    rewatch. Paused and Dropped titles never show. Reads local data only: no
    provider calls.
    """
    now = timezone.now()
    earliest = datetime.min.replace(tzinfo=UTC)

    # Keys are (media_id, source), the order released_episode_breakdowns uses.
    shows: dict[tuple[str, str], tuple[int, str]] = {}
    for model in (TV, Anime):
        for item_id, media_id, source, status in model.objects.filter(
            user=user,
            status__in=IN_PROGRESS_SHOW_STATUSES,
            item__media_type=MediaTypes.TV.value,
        ).values_list("item_id", "item__media_id", "item__source", "status"):
            shows[(media_id, source)] = (item_id, status)
    media_ids = {media_id for media_id, _source in shows}

    watched: dict[tuple[str, str], dict[int, set[int]]] = defaultdict(
        lambda: defaultdict(set)
    )
    activity: dict[tuple[str, str], datetime] = {}
    part_target: dict[tuple[str, str], _PartWatched] = {}
    rewatching: set[tuple[str, str]] = set()
    released: dict[tuple[str, str], dict[int, int]] = {}
    if shows:
        episode_rows = (
            Episode.objects.filter(
                related_season__user=user,
                related_season__item__media_id__in=media_ids,
                item__episode_number__isnull=False,
            )
            .exclude(related_season__item__season_number=0)
            .order_by()
            .values(
                "related_season__item__media_id",
                "related_season__item__source",
                "related_season__item__season_number",
                "item__episode_number",
            )
            .annotate(last_end=Max("end_date"))
        )
        for row in episode_rows:
            key = (
                row["related_season__item__media_id"],
                row["related_season__item__source"],
            )
            watched[key][row["related_season__item__season_number"]].add(
                row["item__episode_number"]
            )
            if row["last_end"] is not None:
                activity[key] = max(activity.get(key, earliest), row["last_end"])

        tracked: dict[tuple[str, str], set[int]] = defaultdict(set)
        for media_id, source, season_number, rewatch_started_at, season_status in (
            Season.objects.filter(user=user, item__media_id__in=media_ids)
            .order_by()
            .values_list(
                "item__media_id",
                "item__source",
                "item__season_number",
                "rewatch_started_at",
                "status",
            )
        ):
            tracked[(media_id, source)].add(season_number)
            # TV.is_rewatching's rule: an open pass on a season that is not Dropped.
            if rewatch_started_at is not None and season_status != Status.DROPPED.value:
                rewatching.add((media_id, source))
        released = released_episode_breakdowns(shows, now, tracked)

        part_rows = (
            PlaybackProgress.objects.filter(
                user=user,
                completed=False,
                position_seconds__gt=0,
                item__media_type=MediaTypes.EPISODE.value,
                item__media_id__in=media_ids,
            )
            .order_by()
            .values_list(
                "item__media_id",
                "item__source",
                "updated_at",
                "item_id",
                "item__season_number",
                "item__episode_number",
                "position_seconds",
                "duration_seconds",
            )
        )
        part_rows = list(part_rows)
        # A position older than a recorded watch of that episode is stale: the
        # player never sent completed=True, but the episode has been marked watched.
        last_watched = dict(
            Episode.objects.filter(
                related_season__user=user,
                item_id__in={row[3] for row in part_rows},
                end_date__isnull=False,
            )
            .values("item_id")
            .annotate(last=Max("end_date"))
            .values_list("item_id", "last")
        ) if part_rows else {}
        for media_id, source, *fields in part_rows:
            key = (media_id, source)
            part = _PartWatched(*fields)
            watched_at = last_watched.get(part.item_id)
            if watched_at is not None and watched_at >= part.updated_at:
                continue
            if key not in part_target or part.updated_at > part_target[key].updated_at:
                part_target[key] = part

    candidates: dict[int, datetime] = {}
    show_counts: dict[int, tuple[int, int]] = {}
    for key, (item_id, status) in shows.items():
        played = watched.get(key, {})
        released_total = sum(released.get(key, {}).values())
        # Released episodes with no watch yet, season by season; episodes count from 1.
        unwatched = sum(
            count - sum(1 for number in played.get(season, ()) if number <= count)
            for season, count in released.get(key, {}).items()
        )
        partial = key in part_target
        if status == Status.PLANNING.value:
            qualifies = partial
        elif status == Status.COMPLETED.value:
            qualifies = unwatched > 0
        else:
            qualifies = partial or (bool(played) and unwatched > 0)
        # An open rewatch keeps its show in the row even when every released episode
        # already has a play; the target check later drops it once the pass is done.
        in_rewatch = key in rewatching and not qualifies
        if qualifies or in_rewatch:
            part = part_target.get(key)
            candidates[item_id] = max(
                (
                    stamp
                    for stamp in (activity.get(key), part.updated_at if part else None)
                    if stamp
                ),
                default=earliest,
            )
            show_counts[item_id] = (released_total - unwatched, released_total)

    flat_anime = list(
        Anime.objects.filter(
            user=user,
            status__in=(Status.IN_PROGRESS.value, Status.COMPLETED.value),
            item__media_type=MediaTypes.ANIME.value,
            progress__gt=0,
        ).select_related("item")
    )
    if flat_anime:
        # The events-derived released count; no provider call on Home.
        BasicMedia.objects.annotate_max_progress(
            flat_anime, MediaTypes.ANIME.value, cached_only=True
        )
        for record in flat_anime:
            if record.max_progress and record.progress < record.max_progress:
                candidates[record.item_id] = earliest

    resume: dict[int, tuple[int, int | None]] = {}
    resume_at: dict[int, datetime] = {}
    for item_id, position, duration, updated_at in (
        PlaybackProgress.objects.filter(
            user=user,
            completed=False,
            position_seconds__gte=MOVIE_RESUME_MIN_SECONDS,
            item__media_type=MediaTypes.MOVIE.value,
        )
        .order_by()
        .values_list("item_id", "position_seconds", "duration_seconds", "updated_at")
    ):
        if duration and position > duration * MOVIE_RESUME_MAX_FRACTION:
            continue
        resume[item_id] = (position, duration)
        resume_at[item_id] = updated_at
    movie_status: dict[int, str] = {}
    if resume:
        # A Completed movie with a resume position is a rewatch; it is the only
        # Completed movie that reaches the row.
        movie_status = dict(
            Movie.objects.filter(
                user=user,
                item_id__in=list(resume),
                status__in=(*IN_PROGRESS_MOVIE_STATUSES, Status.COMPLETED.value),
            ).values_list("item_id", "status")
        )
        # A position no newer than the movie's last finished play is stale (the
        # player never sent completed=True), not a rewatch.
        finished_at = dict(
            Movie.objects.filter(user=user, item_id__in=list(resume), end_date__isnull=False)
            .values("item_id")
            .annotate(last=Max("end_date"))
            .values_list("item_id", "last")
        )
        resume = {
            item_id: value
            for item_id, value in resume.items()
            if item_id in movie_status
            and not (
                finished_at.get(item_id) is not None
                and finished_at[item_id] >= resume_at[item_id]
            )
        }
        candidates.update({item_id: resume_at[item_id] for item_id in resume})

    if not candidates:
        return []
    items = dedupe_cross_provider_items(
        list(Item.objects.filter(id__in=candidates).defer(*HOME_CARD_UNREAD_ITEM_FIELDS)),
        getattr(user, "tv_metadata_source_default", Sources.TMDB.value),
    )
    media_lookup = _media_lookup_for_items(user, items)
    entries = []
    for item in items:
        media = media_lookup.get(item.id)
        if media is None:
            continue
        entry = ContinueEntry(item=item, media=media)
        stamps = (candidates[item.id], getattr(media, "progressed_at", None))
        entry.last_activity = max((stamp for stamp in stamps if stamp), default=earliest)
        if item.media_type == MediaTypes.MOVIE.value:
            position, duration = resume[item.id]
            entry.position_seconds = position
            entry.duration_seconds = duration
            entry.remaining_seconds = duration - position if duration else None
            entry.resume_percent = (
                min(100, round(100 * position / duration)) if duration else 0
            )
            entry.is_rewatch = movie_status[item.id] == Status.COMPLETED.value
        else:
            key = (item.media_id, item.source)
            _point_show_at_episode(entry, media, part_target.get(key))
            if entry.target_episode_number is None:
                _point_show_past_last_watched(
                    entry, media, watched.get(key, {}), released.get(key, {})
                )
            # The counts above are a cheap prefilter: absolute-numbered seasons
            # (Naruto S4 is E159-E220) and released seasons the user does not
            # track make them overcount. A show card needs an episode to mark.
            if (
                item.media_type == MediaTypes.TV.value
                and entry.target_episode_number is None
            ):
                continue
            entry.is_rewatch = bool(getattr(media, "is_rewatching", False))
            entry.watched_count, entry.released_count = show_counts.get(
                item.id, (None, None)
            )
        entries.append(entry)
    _attach_episode_items(entries)
    entries.sort(key=lambda entry: entry.last_activity, reverse=True)
    entries = entries[:IN_PROGRESS_LIMIT]
    _attach_show_times(entries)
    return entries


def _point_show_at_episode(entry, media, part: _PartWatched | None) -> None:
    """Aim a show's card at its part-watched episode, else at its next episode."""
    if (
        part is not None
        and part.season_number is not None
        and part.episode_number is not None
    ):
        entry.target_item_id = part.item_id
        entry.target_season_number = part.season_number
        entry.target_episode_number = part.episode_number
        entry.position_seconds = part.position_seconds
        entry.duration_seconds = part.duration_seconds
        if part.duration_seconds:
            entry.remaining_seconds = max(0, part.duration_seconds - part.position_seconds)
            entry.resume_percent = min(
                100, round(100 * part.position_seconds / part.duration_seconds)
            )
        return
    # The rule ct_next_episode used before the card carried its own target.
    if getattr(media, "seasons", None) is None or not callable(
        getattr(media, "next_episode_target", None)
    ):
        return
    target = media.next_episode_target()
    if target is None:
        return
    season, episode_number = target
    season_number = season.item.season_number
    if season_number is None or episode_number is None:
        return
    entry.target_season_number = season_number
    entry.target_episode_number = episode_number


def _point_show_past_last_watched(
    entry, media, played: dict[int, set[int]], released: dict[int, int]
) -> None:
    """Aim a show's card at the episode after its last watched one, when released.

    next_episode_target reads released episodes from season Events only; this
    also sees episodes known by their release date. It never reaches behind
    the last watched episode, so an absolute-numbered season (Naruto S4 is
    E159-E220) gains no phantom E1-E158.
    """
    seasons = getattr(media, "seasons", None)
    if seasons is None:
        return
    skipped = {Status.DROPPED.value, Status.PAUSED.value}
    for season in sorted(seasons.all(), key=lambda season: season.item.season_number or 0):
        season_number = season.item.season_number
        if not season_number or season.status in skipped:
            continue
        numbers = played.get(season_number)
        if not numbers:
            continue
        next_number = max(numbers) + 1
        if next_number <= released.get(season_number, 0):
            entry.target_season_number = season_number
            entry.target_episode_number = next_number
            return


def _attach_episode_items(entries: list[ContinueEntry]) -> None:
    """Fill each show target's episode Item id and title from the library, in one query."""
    targets = [entry for entry in entries if entry.target_episode_number is not None]
    if not targets:
        return
    query = Q()
    for entry in targets:
        query |= Q(
            media_id=entry.item.media_id,
            source=entry.item.source,
            season_number=entry.target_season_number,
            episode_number=entry.target_episode_number,
        )
    episodes = {
        (episode.media_id, episode.source, episode.season_number, episode.episode_number): episode
        for episode in Item.objects.filter(query, media_type=MediaTypes.EPISODE.value).only(
            "id", "media_id", "source", "season_number", "episode_number", "title"
        )
    }
    for entry in targets:
        episode = episodes.get(
            (
                entry.item.media_id,
                entry.item.source,
                entry.target_season_number,
                entry.target_episode_number,
            )
        )
        if episode is None:
            continue
        entry.target_item_id = entry.target_item_id or episode.id
        entry.target_title = episode.title or None


def _attach_show_times(entries: list[ContinueEntry]) -> None:
    """Fill each show's episode runtime and time left, in one query.

    The time left covers ``media.episodes_left`` with the Library's sum; episodes
    without a stored runtime count as the average of the known ones. A show with
    no runtime at all gets none rather than a made-up total.
    """
    shows = [entry for entry in entries if entry.item.media_type != MediaTypes.MOVIE.value]
    prefill_episode_runtime_index([entry.media for entry in shows])
    for entry in shows:
        media, item = entry.media, entry.item
        index = getattr(media, "_episode_runtime_index", None) or {}
        episode_runtimes = dict(index.get(entry.target_season_number, ()))
        known = [runtime for season in index.values() for _number, runtime in season]
        typical = None
        if item.runtime_minutes and item.runtime_minutes < RUNTIME_UNKNOWN_AIRED:
            typical = item.runtime_minutes
        elif known:
            typical = round(sum(known) / len(known))
        if entry.target_episode_number is not None:
            entry.episode_runtime_minutes = episode_runtimes.get(
                entry.target_episode_number, typical
            )
        episodes_left = getattr(media, "episodes_left", 0) or 0
        if typical and episodes_left:
            minutes = media._calc_unwatched_runtime_from_items(episodes_left)
            seconds = 60 * (minutes or episodes_left * typical)
            if _counts_as_left(entry):
                seconds -= entry.position_seconds or 0
            entry.show_left_seconds = max(0, seconds) or None
        # The entries are cached, and a long show has many episodes.
        if hasattr(media, "_episode_runtime_index"):
            del media._episode_runtime_index


def _counts_as_left(entry: ContinueEntry) -> bool:
    """Whether the card's episode is one of the show's episodes left."""
    if entry.target_episode_number is None:
        return False
    breakdown = getattr(entry.media, "released_episode_breakdown", None) or {}
    before = sum(
        count
        for season_number, count in breakdown.items()
        if season_number < entry.target_season_number
    )
    return before + entry.target_episode_number > entry.media.progress


def _media_lookup_for_items(
    user,
    items: list[Item],
    *,
    status_filter: list[str] | None = None,
) -> dict[int, object]:
    """Map item ids to the user's media record, with statuses and progress set."""
    status_filter = status_filter or []
    items_by_media_type: dict[str, list[Item]] = defaultdict(list)
    for item in items:
        items_by_media_type[item.media_type].append(item)

    lookup: dict[int, object] = {}
    for actual_media_type, type_items in items_by_media_type.items():
        model = apps.get_model("app", actual_media_type)
        item_ids = [item.id for item in type_items]
        if actual_media_type == MediaTypes.EPISODE.value:
            queryset = (
                model.objects.filter(
                    related_season__user=user,
                    item_id__in=item_ids,
                )
                .select_related("item")
                .defer(*(f"item__{field}" for field in HOME_CARD_UNREAD_ITEM_FIELDS))
            )
        else:
            queryset = (
                model.objects.filter(
                    user=user,
                    item_id__in=item_ids,
                )
                .select_related("item")
                .defer(*(f"item__{field}" for field in HOME_CARD_UNREAD_ITEM_FIELDS))
            )
        if actual_media_type == MediaTypes.PODCAST.value:
            queryset = queryset.select_related("show", "episode")
        if actual_media_type == MediaTypes.MUSIC.value:
            queryset = queryset.select_related("album")
        # list_mode: a show's episodes with only the fields its progress reads.
        queryset = BasicMedia.objects._apply_prefetch_related(
            queryset, actual_media_type, list_mode=True
        )
        media_entries = list(queryset)

        grouped_entries: dict[int, list[object]] = defaultdict(list)
        for media_entry in media_entries:
            grouped_entries[media_entry.item_id].append(media_entry)

        candidate_entries = []
        for entries in grouped_entries.values():
            entries = sorted(  # noqa: PLW2901  # deliberate in-loop normalisation
                entries, key=lambda entry: entry.created_at, reverse=True
            )
            primary_entry = entries[0]
            if actual_media_type != MediaTypes.PODCAST.value and len(entries) > 1:
                BasicMedia.objects._aggregate_item_data(primary_entry, entries)
            candidate_entries.append(primary_entry)

        if candidate_entries:
            BasicMedia.objects.annotate_max_progress(
                candidate_entries, actual_media_type
            )
            if actual_media_type == MediaTypes.SEASON.value:
                for primary_entry in candidate_entries:
                    if len(grouped_entries.get(primary_entry.item_id, [])) != 1:
                        continue
                    effective_status = (
                        primary_entry.derived_status_from_episode_progress()
                    )
                    if (
                        effective_status == Status.COMPLETED.value
                        and primary_entry.status != Status.COMPLETED.value
                    ):
                        primary_entry.promote_to_completed_if_fully_watched(
                            max_progress=getattr(primary_entry, "max_progress", None),
                        )
                    primary_entry.status = effective_status
                    primary_entry.aggregated_status = effective_status
            _annotate_home_card_images(candidate_entries)

            for primary_entry in candidate_entries:
                latest_status = getattr(
                    primary_entry, "aggregated_status", None
                ) or getattr(primary_entry, "status", None)
                if status_filter and latest_status not in status_filter:
                    continue
                if actual_media_type == MediaTypes.PODCAST.value:
                    primary_entry.use_podcast_show = bool(
                        getattr(primary_entry, "show", None)
                    )
                lookup[primary_entry.item_id] = primary_entry

    return lookup


def _watched_episode(episode, media) -> WatchedEpisode | None:
    """Return the episode a Recently Watched card names, with its own still.

    An episode whose still Floppy never got can hold its show's or season's
    poster, which is not a picture of the episode.
    """
    item = episode.item
    if item is None or item.season_number is None or item.episode_number is None:
        return None
    posters = {settings.IMG_NONE, media.item.image, episode.related_season.item.image}
    still = item.image if item.image and item.image not in posters else None
    return WatchedEpisode(item.season_number, item.episode_number, still)


def _recently_watched(user) -> list[HomeRowEntry]:
    """Return the latest watch of each show and movie, newest first."""
    # Keyed by title, so a show appears once with its latest episode's time.
    watched: dict[tuple[str, int], tuple[datetime, object, WatchedEpisode | None]] = {}
    # Ids first: a binge is hundreds of episodes of the same few shows.
    latest: dict[int, int] = {}
    for episode_id, tv_item_id, season_item_id in (
        Episode.objects.filter(related_season__user=user, end_date__isnull=False)
        .order_by("-end_date")
        .values_list(
            "id", "related_season__related_tv__item_id", "related_season__item_id"
        )[:RECENT_EPISODE_SCAN]
    ):
        latest.setdefault(tv_item_id or season_item_id, episode_id)
        if len(latest) >= RECENT_LIMIT:
            break
    episodes = (
        Episode.objects.filter(id__in=latest.values())
        .select_related("item", "related_season__item", "related_season__related_tv__item")
        .defer(
            *(
                f"{item}__{field}"
                for item in ("item", "related_season__item", "related_season__related_tv__item")
                for field in HOME_CARD_UNREAD_ITEM_FIELDS
            )
        )
        .order_by("-end_date")
    )
    for episode in episodes:
        season = episode.related_season
        media = season.related_tv or season
        if ("tv", media.item_id) not in watched and isinstance(media, TV):
            # Episodes come newest first, so this is the show's latest watch:
            # exactly TV.end_date. Filling the cached_property here keeps the
            # card's status chip from querying every season on each render
            # (the value is pickled with the cached sections).
            media.__dict__["end_date"] = episode.end_date
        watched.setdefault(
            ("tv", media.item_id),
            (episode.end_date, media, _watched_episode(episode, media)),
        )
    movies = (
        Movie.objects.filter(user=user, end_date__isnull=False)
        .exclude(status=Status.PLANNING.value)
        .select_related("item")
        .defer(*(f"item__{field}" for field in HOME_CARD_UNREAD_ITEM_FIELDS))
        .order_by("-end_date")[:RECENT_LIMIT]
    )
    for movie in movies:
        watched.setdefault(("movie", movie.item_id), (movie.end_date, movie, None))
    recent = sorted(watched.values(), key=lambda pair: pair[0], reverse=True)
    return [
        HomeRowEntry(
            item=media.item,
            media=media,
            show_progress_controls=False,
            subtitle_override=timezone.localtime(watched_at).date(),
            watched_episode=episode,
        )
        for watched_at, media, episode in recent[:RECENT_LIMIT]
    ]


def _catch_up(user, now: datetime) -> tuple[int, int]:
    """Aired episodes not yet watched across in-progress seasons, and their shows."""
    seasons = {
        season_id: (item_id, tv_id)
        for season_id, item_id, tv_id in Season.objects.filter(
            user=user,
            status=Status.IN_PROGRESS.value,
        )
        # Same exclusions as the In Progress row, so the header and the row agree.
        .exclude(related_tv__status__in=(Status.DROPPED.value, Status.PAUSED.value))
        .values_list("id", "item_id", "related_tv_id")
    }
    if not seasons:
        return 0, 0
    aired = dict(
        Event.objects.filter(
            item_id__in=[item_id for item_id, _tv_id in seasons.values()],
            content_number__isnull=False,
            datetime__lte=now,
        )
        .values("item_id")
        .annotate(n=Count("content_number", distinct=True))
        .values_list("item_id", "n"),
    )
    watched = dict(
        Episode.objects.filter(related_season_id__in=seasons)
        .values("related_season_id")
        .annotate(n=Count("item__episode_number", distinct=True))
        .values_list("related_season_id", "n"),
    )
    episodes = 0
    shows = set()
    for season_id, (item_id, tv_id) in seasons.items():
        left = max(0, aired.get(item_id, 0) - watched.get(season_id, 0))
        if left:
            episodes += left
            shows.add(tv_id or f"season-{season_id}")
    return episodes, len(shows)


def _sections_cache_key(user, today) -> str:
    return f"{HOME_ROW_CACHE_PREFIX}_{user.id}_v9_sections_{today.isoformat()}"


def _in_progress_section(user) -> dict:
    in_progress = build_continue_watching(user)
    return {
        "in_progress": in_progress,
        # The filter pills show only when both kinds are present.
        "in_progress_kinds": sorted(
            {
                "movie" if entry.item.media_type == MediaTypes.MOVIE.value else "show"
                for entry in in_progress
            }
        ),
    }


def refresh_in_progress_section(user) -> dict:
    """Rebuild only the In Progress row and update it in the cached sections.

    The Home refresh after a change (a check on a card, Now Playing ending)
    needs this one row. Rebuilding every section, Airing and Coming Soon
    included, cost several heavy event queries for a row that did not change.
    """
    section = _in_progress_section(user)
    _lighten(section["in_progress"])
    cache_key = _sections_cache_key(user, timezone.localdate())
    saved = cache.get(cache_key)
    if saved is not None:
        saved["sections"].update(section)
        cache.set(cache_key, saved, HOME_SECTIONS_KEEP_SECONDS)
    return section


def build_home_sections(user) -> dict:
    """Return the v2 Home sections for a user, cached with the Home rows.

    A write clears them, so the next visit builds them. Sections that are only
    old (HOME_ROW_CACHE_TTL) are returned as they are with ``refreshing`` set,
    and rebuilt in the background.
    """
    saved = cache.get(_sections_cache_key(user, timezone.localdate()))
    if saved is None:
        return {**rebuild_home_sections(user), "refreshing": False}
    refreshing = (
        time.time() - saved["built_at"] > HOME_ROW_CACHE_TTL and _rebuild_later(user)
    )
    return {**saved["sections"], "refreshing": refreshing}


def sections_are_fresh(user) -> bool:
    """Return whether the saved sections need no rebuild yet."""
    saved = cache.get(_sections_cache_key(user, timezone.localdate()))
    return saved is not None and time.time() - saved["built_at"] <= HOME_ROW_CACHE_TTL


def _rebuild_later(user) -> bool:
    """Queue one rebuild of the user's sections; False when it can't be queued."""
    from app.tasks import refresh_home_sections

    lock = f"home_sections_refresh_queued_{user.id}"
    if cache.add(lock, value=True, timeout=REFRESH_AGAIN_SECONDS):
        try:
            refresh_home_sections.delay(user.id)
        except Exception:  # deliberate best-effort; the saved sections still show
            logger.warning("Home sections refresh not queued user_id=%s", user.id)
            cache.delete(lock)
            return False
    return True


def _lighten(entries) -> None:
    """Drop what the cards never read from the records about to be saved.

    A show came with every season and episode it has, so a visit unpacked
    thousands of records to draw fifty cards. The one count read from them is
    kept (completed_episode_count is cached on the record); anything else
    still works, by reading the database.
    """
    for entry in entries:
        media = entry.media
        if media is not None:
            if entry.item.media_type in (MediaTypes.TV.value, MediaTypes.ANIME.value):
                getattr(media, "completed_episode_count", None)
            media.__dict__.pop("_prefetched_objects_cache", None)
        entry.item.__dict__.pop("watch_providers", None)


def rebuild_home_sections(user) -> dict:
    """Build the sections from the library and save them."""
    today = timezone.localdate()
    generation = home_row_generation(user.id)
    scope = Event.objects.user_event_scope(user)
    airing, airing_count = _airing_this_week(user, today, scope)
    catch_up, catch_up_shows = _catch_up(user, timezone.now())
    sections = {
        **_in_progress_section(user),
        # Two columns of three on desktop (A1); phones show the first.
        "airing": [column for column in (airing[:3], airing[3:]) if column],
        "airing_count": airing_count,
        "recent": _recently_watched(user),
        "coming_soon": _coming_soon(user, today, scope),
        "catch_up": catch_up,
        "catch_up_shows": catch_up_shows,
    }
    _lighten([*sections["in_progress"], *sections["recent"]])
    # A write during the build cleared the rows: what was read may be older.
    if home_row_generation(user.id) == generation:
        cache_key = _sections_cache_key(user, today)
        cache.set(
            cache_key,
            {"built_at": time.time(), "sections": sections},
            HOME_SECTIONS_KEEP_SECONDS,
        )
        register_home_row_cache_key(user.id, cache_key)
    return sections
