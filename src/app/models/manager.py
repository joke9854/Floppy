# ruff: noqa: S608, S610
# This module hand-writes the case-insensitive JSON-array match the ORM cannot
# express across postgres and sqlite. Every identifier goes through
# connection.ops.quote_name() and the only user value is bound via params.
import contextlib
import datetime
import logging
from collections import defaultdict

from django.apps import apps
from django.db import connection, models
from django.db.models import (
    Case,
    Count,
    Exists,
    F,
    Max,
    Min,
    OuterRef,
    Prefetch,
    Q,
    Subquery,
    Sum,
    When,
    Window,
)
from django.db.models.fields.json import KeyTransform
from django.db.models.functions import Lower, RowNumber
from django.utils import timezone

import events
import users
from app.models.choices import MediaTypes, Sources, Status
from app.models.discovery import ItemTag
from app.models.item import Item

logger = logging.getLogger(__name__)

MIN_PLAUSIBLE_YEAR = 1900

# FORK (#1004): sort keys the SQL fast path (get_media_list(sql_limit=...))
# can express directly. Split into raw-column sorts (never touched by
# _aggregate_item_data, so the deduped row's own column already matches the
# Python API path's `_sort_value` semantics) and aggregated sorts (need a
# window annotation mirroring _aggregate_item_data's cross-entry semantics
# to match _sort_value's aggregated_start_date/aggregated_end_date/
# aggregated_score/aggregated_progress exactly). Kept here, not in
# media_list_pagination.py, since this module is the only place that knows
# how each key is actually satisfied in SQL.
SQL_SORTABLE_RAW_FIELDS = {
    "": "item__title",
    "title": "item__title",
    "date_added": "created_at",
    "added": "created_at",
    "created_at": "created_at",
    "release_date": "item__release_datetime",
    "release_datetime": "item__release_datetime",
    "critic_rating": "item__provider_rating",
    "popularity": "item__trakt_popularity_rank",
    "id": "item__media_id",
    "itemid": "item__media_id",
    "mediaid": "item__media_id",
    "source": "item__source",
    "type": "item__media_type",
}
SQL_SORTABLE_AGGREGATED_KEYS = frozenset(
    {"start_date", "started", "end_date", "ended", "score", "progress", "plays"},
)
SQL_SORTABLE_KEYS = frozenset(SQL_SORTABLE_RAW_FIELDS) | SQL_SORTABLE_AGGREGATED_KEYS

_MEDIA_LIST_DEFERRED_ITEM_FIELDS = (
    "item__isbn",
    "item__creators",
    "item__provider_keywords",
    "item__provider_external_ids",
    "item__provider_certification",
    "item__provider_collection_id",
    "item__provider_collection_name",
    "item__provider_game_lengths_match",
    "item__provider_game_lengths_fetched_at",
    "item__trakt_popularity_fetched_at",
    "item__metadata_fetched_at",
    "item__themes",
    "item__provider_popularity",
    "item__provider_rating_count",
    "item__trakt_rating",
    "item__trakt_rating_count",
    "item__trakt_popularity_score",
    "item__publishers",
    "item__source_material",
    "item__series_name",
)


# What a list never reads of a season's own item: its JSON columns.
LIST_UNREAD_SEASON_ITEM_FIELDS = tuple(
    field.name for field in Item._meta.concrete_fields if isinstance(field, models.JSONField)
)


def _media_list_deferred_item_fields(*, needs_watch_providers):
    """Return the item columns a media list never reads.

    watch_providers is the largest column on the table -- TMDB's availability
    for every region it knows, around 146 KiB a title -- and no media-list
    template renders it; only the detail page does. Loading it for a page of
    entries cost ~590 MiB of JSON decoding on a 1,400-title library. The one
    list-side reader is the provider filter, so it is kept only when that
    filter is active. Deferring is also the safe way round: an unforeseen
    reader loads the column late rather than seeing it missing.
    """
    if needs_watch_providers:
        return _MEDIA_LIST_DEFERRED_ITEM_FIELDS
    return (*_MEDIA_LIST_DEFERRED_ITEM_FIELDS, "item__watch_providers")


# Exactly what _aggregate_item_data reads off a duplicate entry. "item" is the
# foreign key column, not the related row: the aggregation never touches
# entry.item, and selecting the id alone is what keeps a whole-library
# aggregation from hydrating a whole library of Items.
_AGGREGATION_FIELDS = (
    "item",
    "progress",
    "status",
    "score",
    "start_date",
    "end_date",
    "progressed_at",
    "created_at",
)


def _aggregation_projection(model):
    """Return the aggregation fields this model actually stores as columns.

    Not every tracking model spells all of them as concrete fields -- TV
    derives ``progress`` from its episodes rather than storing it -- and
    ``only()`` rejects a name that is not a field. Intersecting keeps the
    projection narrow without needing a per-model list to be maintained
    alongside the aggregation that reads it. A derived attribute is still
    readable afterwards; it is simply not something to select.
    """
    concrete = {field.name for field in model._meta.concrete_fields}
    return tuple(name for name in _AGGREGATION_FIELDS if name in concrete)


def _normalize_media_list_filter_value(value):
    return str(value or "").strip().lower()


def _normalize_completed_date_filter(value):
    """Return a YYYY-MM-DD string or empty string."""
    normalized = str(value or "").strip()
    if not normalized:
        return ""
    try:
        datetime.date.fromisoformat(normalized)
    except ValueError:
        return ""
    return normalized


def _filter_queryset_by_item_json_array_ci(
    queryset,
    item_json_field: str,
    normalized_target: str,
):
    """Match Item JSON string arrays with case-insensitive element compare.

    The raw SQL is attached to an ``Item`` queryset and the media queryset is
    narrowed by the ids it yields, rather than correlating an EXISTS back to
    the media table. Raw SQL cannot see Django's table aliasing: the previous
    version referenced the media table by its real name, so the moment the
    media queryset was nested as a subquery - which
    ``get_media_list_item_values`` does, via
    ``Item.objects.filter(pk__in=queryset.values("item_id"))`` - Django
    aliased that table to ``U0`` and the reference no longer resolved
    ("no such column: app_movie.item_id"). Referring only to the column of
    the queryset's own table keeps it alias-independent.
    """
    if not normalized_target:
        return queryset
    col = Item._meta.get_field(item_json_field).column
    cc = connection.ops.quote_name(col)
    if connection.vendor == "postgresql":
        where_sql = f"""
            EXISTS (
                SELECT 1 FROM jsonb_array_elements_text(
                    COALESCE({cc}::jsonb, '[]'::jsonb)
                ) AS _arr_el
                WHERE LOWER(_arr_el::text) = %s
            )
        """
    elif connection.vendor == "sqlite":
        where_sql = f"""
            EXISTS (
                SELECT 1 FROM json_each(COALESCE({cc}, '[]'))
                WHERE LOWER(json_each.value) = %s
            )
        """
    else:
        kw = {f"item__{item_json_field}__contains": [normalized_target]}
        return queryset.filter(**kw)
    matching_item_ids = Item.objects.extra(
        where=[where_sql],
        params=[normalized_target],
    ).values("id")
    return queryset.filter(item_id__in=matching_item_ids)


def released_episode_breakdowns(media_keys, current_datetime, tracked_seasons=None):
    """Return {(media_id, source): {season_number: released episodes}} for shows.

    The one local source of released TV episodes, shared by the progress
    annotation and Home's In Progress row. A season counts up to its furthest
    released episode, from episode Items with a release date (season > 0) and
    from season Events with a content_number, in one batched pass for every
    key. A season the user does not track counts from its first episode, so
    absolute-numbered seasons (One Piece S11 is E382-E407) gain no phantom
    episodes. ``tracked_seasons`` maps a key to the season numbers it tracks.
    """
    media_keys = set(media_keys)
    if not media_keys:
        return {}
    tracked_seasons = tracked_seasons or {}
    media_ids = {media_id for media_id, _ in media_keys}
    media_sources = {source for _, source in media_keys}

    released_by_show: dict[tuple[str, str], dict[int, int]] = defaultdict(dict)

    episode_rows = (
        Item.objects.filter(
            media_type=MediaTypes.EPISODE.value,
            media_id__in=media_ids,
            source__in=media_sources,
            release_datetime__isnull=False,
            release_datetime__lte=current_datetime,
            season_number__gt=0,
        )
        .values("media_id", "source", "season_number")
        .annotate(max_episode=models.Max("episode_number"))
    )

    for row in episode_rows:
        key = (row["media_id"], row["source"])
        season_number = row["season_number"]
        max_episode = row["max_episode"] or 0
        released_by_show[key][season_number] = max(
            released_by_show[key].get(season_number, 0),
            max_episode,
        )

    # One grouped read of the seasons' calendar rows: the last released
    # episode (aired by now) and the first episode (aired or not, so an
    # untracked season counts from where it starts, e.g. a split season).
    released_filter = Q(datetime__lte=current_datetime) & ~Q(datetime__year__lt=1900)
    season_events = (
        events.models.Event.objects.filter(
            item__media_id__in=media_ids,
            item__source__in=media_sources,
            item__media_type=MediaTypes.SEASON.value,
            item__season_number__gt=0,
            content_number__isnull=False,
        )
        .values(
            "item__media_id",
            "item__source",
            "item__season_number",
        )
        .annotate(
            max_episode=Max("content_number", filter=released_filter),
            first_episode=Min("content_number", filter=Q(content_number__gt=0)),
        )
    )

    first_by_show: dict[tuple[str, str], dict[int, int]] = defaultdict(dict)
    for row in season_events:
        key = (row["item__media_id"], row["item__source"])
        season_number = row["item__season_number"]
        if row["max_episode"] is not None:
            released_by_show[key][season_number] = max(
                released_by_show[key].get(season_number, 0),
                row["max_episode"],
            )
        if row["first_episode"] is not None:
            first_by_show[key][season_number] = row["first_episode"]

    breakdowns = {}
    for key in media_keys:
        firsts = first_by_show.get(key, {})
        tracked = tracked_seasons.get(key, set())
        breakdowns[key] = {
            season_num: (
                count
                if season_num in tracked
                else max(0, count - firsts.get(season_num, 1) + 1)
            )
            for season_num, count in released_by_show.get(key, {}).items()
        }
    return breakdowns


class MediaManager(models.Manager):
    """Custom manager for media models."""

    def get_historical_models(self):
        """Return list of historical model names."""
        return [f"historical{media_type}" for media_type in MediaTypes.values]

    def resolve_direction(self, sort_filter, direction=None):
        """Normalize sort direction with per-field defaults."""
        normalized = (direction or "").lower()
        if normalized not in ("asc", "desc"):
            return self._default_direction(sort_filter)
        return normalized

    def _default_direction(self, sort_filter):
        """Return default direction for a sort key."""
        if sort_filter in (
            "author",
            "popularity",
            "runtime",
            "start_date",
            "title",
            "next_episode_air_date",
            "time_left",
            "time_to_beat",
            "platform",
        ):
            return "asc"
        return "desc"

    def _apply_completed_date_filter(self, queryset, media_type, date_from, date_to):
        """Filter by completion date (end_date), TV/Season via episode Exists."""
        if media_type in (MediaTypes.TV.value, MediaTypes.SEASON.value):
            episode_model = apps.get_model(app_label="app", model_name="episode")
            episode_lookup = (
                "related_season"
                if media_type == MediaTypes.SEASON.value
                else "related_season__related_tv"
            )
            episode_filter = Q(**{episode_lookup: OuterRef("pk")})
            if date_from:
                episode_filter &= Q(end_date__date__gte=date_from)
            if date_to:
                episode_filter &= Q(end_date__date__lte=date_to)
            return queryset.filter(
                Exists(episode_model.objects.filter(episode_filter)),
            )

        if date_from:
            queryset = queryset.filter(end_date__date__gte=date_from)
        if date_to:
            queryset = queryset.filter(end_date__date__lte=date_to)
        return queryset

    def _apply_list_sql_filters(self, queryset, user, media_type, filters):
        """Apply Item-level filters in SQL before window deduplication and materialization."""
        if not filters:
            return queryset

        genre = str(filters.get("genre") or "").strip()
        if genre:
            queryset = _filter_queryset_by_item_json_array_ci(
                queryset,
                "genres",
                _normalize_media_list_filter_value(genre),
            )
        implied_genre = str(filters.get("implied_genre") or "").strip()
        if implied_genre and media_type == MediaTypes.MUSIC.value:
            queryset = _filter_queryset_by_item_json_array_ci(
                queryset,
                "implied_genres",
                _normalize_media_list_filter_value(implied_genre),
            )

        year = str(filters.get("year") or "").strip()
        if year:
            normalized_year = _normalize_media_list_filter_value(year)
            if normalized_year == "unknown":
                queryset = queryset.filter(item__release_datetime__isnull=True)
            else:
                with contextlib.suppress(TypeError, ValueError):
                    queryset = queryset.filter(item__release_datetime__year=int(year))

        completed_date_from = _normalize_completed_date_filter(
            filters.get("completed_date_from"),
        )
        completed_date_to = _normalize_completed_date_filter(
            filters.get("completed_date_to"),
        )
        if completed_date_from or completed_date_to:
            queryset = self._apply_completed_date_filter(
                queryset,
                media_type,
                completed_date_from,
                completed_date_to,
            )

        release = str(filters.get("release") or "all").strip().lower()
        today = timezone.localdate()
        if release == "released":
            queryset = queryset.filter(
                item__release_datetime__isnull=False,
                item__release_datetime__date__lte=today,
            )
        elif release == "not_released":
            queryset = queryset.filter(
                Q(item__release_datetime__isnull=True)
                | Q(item__release_datetime__date__gt=today),
            )

        source = str(filters.get("source") or "").strip()
        if source:
            queryset = queryset.filter(item__source=source)

        media_status = str(filters.get("media_status") or "").strip()
        if media_status:
            queryset = queryset.filter(item__status=media_status)

        if media_type in (
            MediaTypes.TV.value,
            MediaTypes.MOVIE.value,
            MediaTypes.ANIME.value,
        ):
            language = str(filters.get("language") or "").strip()
            if language:
                queryset = _filter_queryset_by_item_json_array_ci(
                    queryset,
                    "languages",
                    _normalize_media_list_filter_value(language),
                )
            country = str(filters.get("country") or "").strip()
            if country:
                queryset = queryset.filter(item__country__iexact=country)

        if media_type == MediaTypes.GAME.value:
            platform_values = filters.get("platform_values") or ()
            platform_mode = (filters.get("platform_mode") or "or").strip().lower()
            if platform_values:
                CollectionEntry = apps.get_model("app", "CollectionEntry")

                def _matching_platform_item_ids(platform):
                    normalized_platform = _normalize_media_list_filter_value(platform)
                    explicit_collection_platforms = CollectionEntry.objects.filter(
                        user=user,
                        item_id=OuterRef("item_id"),
                    ).exclude(resolution="")
                    matching_collection_platforms = explicit_collection_platforms.filter(
                        resolution__iexact=platform,
                    )
                    platform_json_qs = _filter_queryset_by_item_json_array_ci(
                        queryset,
                        "platforms",
                        normalized_platform,
                    )
                    matching_queryset = queryset.annotate(
                        has_collection_platform=Exists(explicit_collection_platforms),
                        matches_collection_platform=Exists(
                            matching_collection_platforms,
                        ),
                    ).filter(
                        Q(matches_collection_platform=True)
                        | Q(
                            has_collection_platform=False,
                            pk__in=platform_json_qs.values("pk"),
                        ),
                    )
                    return set(matching_queryset.values_list("item_id", flat=True))

                platform_id_sets = [
                    _matching_platform_item_ids(value) for value in platform_values
                ]
                if platform_mode == "and":
                    platform_included_ids = set.intersection(*platform_id_sets)
                    platform_excluded_ids = None
                elif platform_mode == "not":
                    platform_included_ids = None
                    platform_excluded_ids = set().union(*platform_id_sets)
                else:
                    platform_included_ids = set().union(*platform_id_sets)
                    platform_excluded_ids = None

                if platform_included_ids is not None:
                    queryset = queryset.filter(item_id__in=platform_included_ids)
                if platform_excluded_ids is not None:
                    queryset = queryset.exclude(item_id__in=platform_excluded_ids)

        tag_included_ids = filters.get("tag_included_ids")
        if tag_included_ids is not None:
            queryset = queryset.filter(item_id__in=tag_included_ids)

        tag_excluded_ids = filters.get("tag_excluded_ids")
        if tag_excluded_ids is not None:
            queryset = queryset.exclude(item_id__in=tag_excluded_ids)

        return queryset

    def get_media_list(
        self,
        user,
        media_type,
        status_filter,
        sort_filter,
        search=None,
        direction=None,
        *,
        list_sql_filters=None,
        sql_limit=None,
        sql_offset=None,
        needs_watch_providers=False,
    ):
        """Get a media list by type with filtering and sorting.

        `sql_limit`/`sql_offset` are opt-in (#1004): every existing caller
        omits them and gets the full list back exactly as before. Passing
        both switches to a SQL-paginated fast path — filter, dedup, sort,
        and LIMIT/OFFSET all happen in the database instead of materializing
        every matching row — and the return value becomes `(entries, total)`
        instead of a bare list. Only pass these when the caller has already
        confirmed the request has no Python-only filter or sort in play (see
        app/media_list_pagination.py's can_paginate_in_sql).
        """
        if sql_limit is not None:
            return self._get_paginated_media_list_sql(
                user,
                media_type,
                status_filter,
                sort_filter,
                self.resolve_direction(sort_filter, direction),
                search,
                list_sql_filters,
                sql_limit,
                sql_offset or 0,
                needs_watch_providers=needs_watch_providers,
            )

        model = apps.get_model(app_label="app", model_name=media_type)
        direction = self.resolve_direction(sort_filter, direction)
        dup_state = {}

        # Build base queryset
        queryset = model.objects.filter(user=user.id)

        # Apply status filter. Statusless media (an imported rating with no
        # tracking state) is never part of a status view, including "All"; it is
        # surfaced separately by the "No Status" filter.
        if isinstance(status_filter, (list, tuple, set, frozenset)):
            status_filters = [
                value
                for value in status_filter
                if value and value != users.models.MediaStatusChoices.ALL
            ]
        elif status_filter and status_filter != users.models.MediaStatusChoices.ALL:
            status_filters = [status_filter]
        else:
            status_filters = []

        if status_filters:
            queryset = queryset.filter(status__in=status_filters)
        else:
            queryset = queryset.exclude(status__isnull=True)

        # Apply search filter
        if search:
            queryset = queryset.filter(
                models.Q(item__title__icontains=search)
                | models.Q(item__media_id__icontains=search),
            )

        queryset = self._apply_list_sql_filters(
            queryset, user, media_type, list_sql_filters or {}
        )

        # Handle duplicate entries by selecting the most recent record for each item
        has_progress_field = any(
            getattr(field, "attname", "") == "progress"
            for field in model._meta.get_fields()
            if getattr(field, "concrete", False)
        )
        if sort_filter == "progress" and has_progress_field:
            # For progress sorting, select the record with highest individual progress
            queryset = queryset.annotate(
                repeats=Window(
                    expression=Count("id"),
                    partition_by=[F("item")],
                ),
                row_number=Window(
                    expression=RowNumber(),
                    partition_by=[F("item")],
                    order_by=F("progress").desc(),
                ),
            ).filter(row_number=1)
        else:
            # For non-progress sorting, select the most recent record
            queryset = queryset.annotate(
                repeats=Window(
                    expression=Count("id"),
                    partition_by=[F("item")],
                ),
                row_number=Window(
                    expression=RowNumber(),
                    partition_by=[F("item")],
                    order_by=F("created_at").desc(),
                ),
            ).filter(row_number=1)

        queryset = queryset.select_related("item").defer(
            *_media_list_deferred_item_fields(needs_watch_providers=needs_watch_providers),
        )
        queryset = self._apply_prefetch_related(queryset, media_type, list_mode=True)

        requires_presort_aggregation = sort_filter in (
            "progress",
            "plays",
            "next_episode_air_date",
        ) and media_type not in (MediaTypes.TV.value, MediaTypes.SEASON.value)

        # Generic progress sorting uses Python and reads aggregated_progress, so
        # duplicates must be aggregated before sorting in that specific path.
        if requires_presort_aggregation:
            queryset = self._aggregate_duplicate_data(
                queryset, user, media_type, dup_state
            )

        # Apply sorting AFTER aggregation
        if sort_filter:
            queryset = self._sort_media_list(
                queryset, sort_filter, media_type, direction
            )

        # Re-apply duplicate aggregation because SQL queryset operations in sorting
        # can materialize fresh model instances and drop dynamic aggregated attrs.
        return self._aggregate_duplicate_data(queryset, user, media_type, dup_state)

    # The view spells an unconfigured region this way; keep one spelling.
    UNSET_WATCH_PROVIDER_REGION = "UNSET"

    def get_media_list_item_values(
        self,
        user,
        media_type,
        status_filter,
        search=None,
        *,
        list_sql_filters=None,
        provider_region=None,
    ):
        """Return narrow Item projections for a media-list filter menu.

        This intentionally does not hydrate tracker rows, related objects, or
        duplicate aggregation.  It mirrors the SQL candidate filters so a
        cold SQL-paginated request can build its menu without loading the
        user's complete media library into Python.
        """
        model = apps.get_model(app_label="app", model_name=media_type)
        queryset = model.objects.filter(user=user.id)

        if isinstance(status_filter, (list, tuple, set, frozenset)):
            status_filters = [
                value
                for value in status_filter
                if value and value != users.models.MediaStatusChoices.ALL
            ]
        elif status_filter and status_filter != users.models.MediaStatusChoices.ALL:
            status_filters = [status_filter]
        else:
            status_filters = []
        if status_filters:
            queryset = queryset.filter(status__in=status_filters)
        else:
            queryset = queryset.exclude(status__isnull=True)

        if search:
            queryset = queryset.filter(
                models.Q(item__title__icontains=search)
                | models.Q(item__media_id__icontains=search),
            )
        queryset = self._apply_list_sql_filters(
            queryset, user, media_type, list_sql_filters or {}
        )

        # Match the status semantics used by the rendered web list: when a
        # status is selected, it refers to the latest aggregated activity,
        # not merely to the existence of an older row in that status.
        if status_filters:
            activity = Case(
                When(end_date__isnull=False, then=F("end_date")),
                When(progressed_at__isnull=False, then=F("progressed_at")),
                default=F("created_at"),
                output_field=models.DateTimeField(),
            )
            latest_status = (
                model.objects.filter(item_id=OuterRef("item_id"), user=user.id)
                .annotate(_activity=activity)
                .order_by("-_activity", "-id")
                .values("status")[:1]
            )
            queryset = queryset.annotate(_latest_status=Subquery(latest_status)).filter(
                _latest_status__in=status_filters
            )

        item_queryset = Item.objects.filter(
            pk__in=queryset.values("item_id")
        ).order_by()
        fields = [
            "id",
            "media_id",
            "media_type",
            "library_media_type",
            "title",
            "release_datetime",
            "genres",
            "implied_genres",
            "country",
            "languages",
            "platforms",
            "format",
            "authors",
            "source",
            "status",
        ]
        # watch_providers holds TMDB's availability for every region it knows
        # -- around 139 of them, and roughly 146 KiB per item. The filter menu
        # reads exactly one region out of it, so selecting the column meant
        # carrying about 204 MiB for a 1,400-title movie list and discarding
        # 138/139 of it. Ask SQL for the one region instead, and ask for
        # nothing at all where no provider filter is shown.
        if provider_region and provider_region != self.UNSET_WATCH_PROVIDER_REGION:
            return item_queryset.values(*fields).annotate(
                watch_providers_region=KeyTransform(
                    provider_region,
                    "watch_providers",
                    output_field=models.JSONField(),
                ),
            )
        return item_queryset.values(*fields)

    def _get_paginated_media_list_sql(
        self,
        user,
        media_type,
        status_filter,
        sort_filter,
        direction,
        search,
        list_sql_filters,
        sql_limit,
        sql_offset,
        needs_watch_providers=False,
    ):
        """Filter, dedup, sort, and paginate a media list entirely in SQL.

        Mirrors get_media_list's status/search/list_sql_filters handling and
        row_number dedup exactly, but sorts via a correlated subquery scoped
        to the item's user (all of that item's entries, any status) instead
        of get_media_list's window-function dedup annotation — which only
        sees the status-filtered rows — so aggregated sort keys match
        _sort_value's aggregated_start_date/aggregated_end_date/
        aggregated_score/aggregated_progress semantics exactly, not just the
        entries that happen to match the current status filter. Prefetching
        and duplicate-aggregation (for display, not sorting) only run on the
        sliced page, not the full candidate set — that's the whole point.
        """
        model = apps.get_model(app_label="app", model_name=media_type)
        queryset = model.objects.filter(user=user.id)

        if isinstance(status_filter, (list, tuple, set, frozenset)):
            status_filters = [
                value
                for value in status_filter
                if value and value != users.models.MediaStatusChoices.ALL
            ]
        elif status_filter and status_filter != users.models.MediaStatusChoices.ALL:
            status_filters = [status_filter]
        else:
            status_filters = []
        if status_filters:
            queryset = queryset.filter(status__in=status_filters)
        else:
            queryset = queryset.exclude(status__isnull=True)

        if search:
            queryset = queryset.filter(
                models.Q(item__title__icontains=search)
                | models.Q(item__media_id__icontains=search),
            )

        queryset = self._apply_list_sql_filters(
            queryset, user, media_type, list_sql_filters or {}
        )

        queryset = queryset.annotate(
            row_number=Window(
                expression=RowNumber(),
                partition_by=[F("item")],
                order_by=F("created_at").desc(),
            ),
        ).filter(row_number=1)

        # The web list applies status filters to the latest aggregated status,
        # rather than merely to whichever duplicate happened to survive the
        # display-row deduplication.  Keep that behavior in the SQL path too.
        # The correlated subquery is scoped to the user's complete history so
        # an older row in another status cannot make a duplicate visible.
        if status_filters:
            activity = Case(
                When(end_date__isnull=False, then=F("end_date")),
                When(progressed_at__isnull=False, then=F("progressed_at")),
                default=F("created_at"),
                output_field=models.DateTimeField(),
            )
            latest_status = (
                model.objects.filter(item_id=OuterRef("item_id"), user=user.id)
                .annotate(_activity=activity)
                .order_by("-_activity", "-id")
                .values("status")[:1]
            )
            queryset = queryset.annotate(_latest_status=Subquery(latest_status)).filter(
                _latest_status__in=status_filters
            )

        sort_key = sort_filter or "title"
        agg_subquery = self._aggregated_sort_subquery(model, user, media_type, sort_key)
        if agg_subquery is not None:
            queryset = queryset.annotate(_fast_sort_key=agg_subquery)
            order_expr = F("_fast_sort_key")
        elif sort_key in ("", "title"):
            order_expr = Lower("item__title")
        else:
            raw_field = SQL_SORTABLE_RAW_FIELDS.get(sort_key, "item__title")
            order_expr = F(raw_field)

        title_tiebreak = Lower("item__title")
        is_desc = direction == "desc"
        queryset = queryset.select_related("item").defer(
            *_media_list_deferred_item_fields(needs_watch_providers=needs_watch_providers),
        )
        queryset = queryset.order_by(
            order_expr.desc(nulls_last=True) if is_desc else order_expr.asc(nulls_last=True),
            title_tiebreak.desc() if is_desc else title_tiebreak.asc(),
            F("item_id").desc() if is_desc else F("item_id").asc(),
        )

        total = queryset.count()
        queryset = queryset[sql_offset : sql_offset + sql_limit]
        queryset = self._apply_prefetch_related(queryset, media_type, list_mode=True)
        return self._aggregate_duplicate_data(queryset, user, media_type, {}), total

    def _aggregated_sort_subquery(self, model, user, media_type, sort_key):
        """Return a Subquery matching _aggregate_item_data's per-item semantics.

        Correlated by item_id + user only (not status) — an item tracked as
        IN_PROGRESS can have an older DROPPED entry with an earlier
        start_date that should still win, exactly like the Python aggregation
        this replaces. Returns None for raw-column sort keys, which the
        caller orders on directly instead.
        """
        if sort_key not in SQL_SORTABLE_AGGREGATED_KEYS:
            return None
        base = model.objects.filter(item_id=OuterRef("item_id"), user=user.id)

        if sort_key in ("start_date", "started"):
            inner = base.order_by().values("item_id").annotate(agg=Min("start_date"))
            return Subquery(inner.values("agg")[:1])
        if sort_key in ("end_date", "ended"):
            inner = base.order_by().values("item_id").annotate(agg=Max("end_date"))
            return Subquery(inner.values("agg")[:1])
        if sort_key in ("progress", "plays"):
            if media_type == MediaTypes.MOVIE.value:
                expr = Count(
                    "id",
                    filter=Q(end_date__isnull=False) | Q(status=Status.COMPLETED.value),
                )
            else:
                expr = Sum("progress")
            inner = base.order_by().values("item_id").annotate(agg=expr)
            return Subquery(inner.values("agg")[:1])
        if sort_key == "score":
            activity = Case(
                When(end_date__isnull=False, then=F("end_date")),
                When(progressed_at__isnull=False, then=F("progressed_at")),
                default=F("created_at"),
                output_field=models.DateTimeField(),
            )
            inner = (
                base.filter(score__isnull=False)
                .annotate(activity=activity)
                .order_by("-activity")
            )
            return Subquery(inner.values("score")[:1])
        return None

    def _aggregate_duplicate_data(self, queryset, user, media_type, dup_state=None):
        """Aggregate data from duplicate entries for each item."""
        # Materialize once — avoids re-evaluating the queryset (and re-firing all
        # prefetch queries) for both the ID-collection pass and the aggregation pass.
        # Lists pass through as-is, so callers that already hold a list are safe.
        media_list = queryset if isinstance(queryset, list) else list(queryset)

        queried_item_ids = frozenset(media.item_id for media in media_list)

        if not queried_item_ids:
            return media_list

        model = apps.get_model(app_label="app", model_name=media_type)

        if (
            dup_state is not None
            and dup_state.get("ids") == queried_item_ids
            and dup_state.get("groups") is not None
        ):
            media_by_item = dup_state["groups"]
        else:
            # Fetch ALL entries (across all statuses) for only the queried items.
            # Using all statuses is intentional: an item filtered as IN_PROGRESS may have
            # a more-recent COMPLETED entry that should determine its aggregated_status.
            #
            # _aggregate_item_data reads scalar fields off these entries and
            # nothing else: item.media_type is read from the *displayed* row,
            # which the caller's own queryset already select_related. So this
            # skips _apply_prefetch_related (that events/tags/seasons/episodes
            # bundle belongs to the displayed list, and re-fetching it here was
            # doubling those queries for every page), and it projects only the
            # columns the aggregation reads.
            #
            # The projection is the memory fix. This filter is by item id, not
            # by page, so on a list that is not paginated in SQL it returns a
            # row for every tracked title -- and with select_related("item") it
            # hydrated a full Item for each one, including synopsis and the
            # ~146 KiB watch_providers blob the surrounding querysets are
            # careful to defer. One SQL query, hundreds of MiB of JSON
            # decoding: exactly the shape production showed on
            # /medialist/movie, two minutes of wall time across eleven queries.
            all_media = (
                model.objects.filter(
                    user=user.id,
                    item_id__in=queried_item_ids,
                )
                .only(*_aggregation_projection(model))
                # Media's default ordering is ["user", "item", "-created_at"],
                # which makes the database join users_user and app_item purely
                # to sort a result set that is about to be grouped into a dict
                # by item id. Only the order *within* a group is observable
                # here -- _aggregate_item_data breaks an activity tie by
                # keeping the entry it saw first -- and within a group both
                # leading keys are constant: the filter pins one user, and the
                # group key is the item. So "-created_at" alone produces the
                # identical grouping, without the joins or the sort.
                .order_by("-created_at")
            )

            # Group media by item_id
            media_by_item = {}
            for media in all_media:
                media_by_item.setdefault(media.item_id, []).append(media)

            if dup_state is not None:
                dup_state["ids"] = queried_item_ids
                dup_state["groups"] = media_by_item

        for media in media_list:
            entries = media_by_item.get(media.item_id, [])
            if len(entries) > 1:
                self._aggregate_item_data(media, entries)

        return media_list

    def _aggregate_item_data(self, display_media, all_media_entries):
        """Aggregate data from multiple media entries for the same item."""
        # Aggregate progress:
        # - Movies: count completed entries as plays (legacy rows may have progress=0)
        # - Other media: sum raw progress values
        if getattr(display_media.item, "media_type", None) == MediaTypes.MOVIE.value:
            completed_entries = [
                entry
                for entry in all_media_entries
                if entry.end_date or entry.status == Status.COMPLETED.value
            ]
            total_progress = len(completed_entries)
        else:
            total_progress = sum(entry.progress for entry in all_media_entries)
        display_media.aggregated_progress = total_progress

        # Aggregate start date (earliest start date)
        start_dates = [
            entry.start_date for entry in all_media_entries if entry.start_date
        ]
        if start_dates:
            display_media.aggregated_start_date = min(start_dates)
        else:
            display_media.aggregated_start_date = None

        # Aggregate end date (latest end date)
        end_dates = [entry.end_date for entry in all_media_entries if entry.end_date]
        if end_dates:
            display_media.aggregated_end_date = max(end_dates)
        else:
            display_media.aggregated_end_date = None

        # Aggregate status (most recent status by activity)
        latest_status = None
        latest_status_activity = None

        # Aggregate rating (find the most recent rating among all entries)
        # Since created_at only represents when the entry was first created,
        # we need to use a different approach to find the most recent rating
        # We'll prioritize entries with more recent activity (end_date, progressed_at)
        latest_rating = None
        latest_rating_activity = None

        for entry in all_media_entries:
            if entry.score is not None:
                # Determine the most recent activity for this entry
                entry_activity = None
                if entry.end_date:
                    entry_activity = entry.end_date
                elif entry.progressed_at:
                    entry_activity = entry.progressed_at
                else:
                    entry_activity = entry.created_at

                # If this entry has more recent activity, use its rating
                if (
                    latest_rating_activity is None
                    or entry_activity > latest_rating_activity
                ):
                    latest_rating_activity = entry_activity
                    latest_rating = entry.score
            else:
                entry_activity = (
                    entry.end_date or entry.progressed_at or entry.created_at
                )

            if entry_activity and (
                latest_status_activity is None
                or entry_activity > latest_status_activity
            ):
                latest_status_activity = entry_activity
                latest_status = entry.status

        display_media.aggregated_status = latest_status or display_media.status

        if latest_rating is not None:
            display_media.aggregated_score = latest_rating
        else:
            display_media.aggregated_score = None

        # Store the number of repeats for display
        display_media.repeats = len(all_media_entries)

    def _apply_prefetch_related(self, queryset, media_type, list_mode=False):
        """Apply appropriate prefetch_related based on media type.

        list_mode=True narrows the episode queryset to only the fields required
        for list-view progress/date calculations, avoiding the cost of
        materializing full Item objects for every episode.
        """
        TV = apps.get_model("app", "TV")
        Season = apps.get_model("app", "Season")
        Episode = apps.get_model("app", "Episode")
        # Apply media-specific prefetches
        if media_type == MediaTypes.TV.value or (
            media_type == MediaTypes.ANIME.value and queryset.model == TV
        ):
            season_qs = Season.objects.select_related("item")
            episode_qs = Episode.objects.select_related("item")
            if list_mode:
                # A season's lists of names are never shown in a list, and
                # decoding them took longer than its query.
                season_qs = season_qs.defer(
                    *(f"item__{field}" for field in LIST_UNREAD_SEASON_ITEM_FIELDS)
                )
                # Load only the fields accessed in the list path:
                # ep.item.episode_number, ep.end_date, and ep.status. Deferring
                # the remaining ~30 Item columns cuts Django object
                # instantiation time proportionally for large libraries.
                episode_qs = episode_qs.only(
                    "id",
                    "end_date",
                    "status",
                    "related_season_id",
                    "item__id",
                    "item__episode_number",
                )
            return queryset.prefetch_related(
                Prefetch(
                    "seasons",
                    queryset=season_qs,
                ),
                Prefetch(
                    "seasons__item__event_set",
                    queryset=events.models.Event.objects.all(),
                    to_attr="prefetched_events",
                ),
                Prefetch(
                    "seasons__episodes",
                    queryset=episode_qs,
                ),
                Prefetch(
                    "item__item_tags",
                    queryset=ItemTag.objects.select_related("tag"),
                ),
            )

        base_queryset = queryset.prefetch_related(
            Prefetch(
                "item__event_set",
                queryset=events.models.Event.objects.all(),
                to_attr="prefetched_events",
            ),
            Prefetch(
                "item__item_tags",
                queryset=ItemTag.objects.select_related("tag"),
            ),
        )

        if media_type == MediaTypes.SEASON.value:
            return base_queryset.select_related("related_tv__item").prefetch_related(
                Prefetch(
                    "episodes",
                    queryset=Episode.objects.select_related("item"),
                ),
            )

        if media_type == MediaTypes.MUSIC.value:
            return base_queryset.select_related("album")

        return base_queryset

    def _sort_media_list(self, queryset, sort_filter, media_type=None, direction=None):
        """Sort media list using SQL sorting with annotations for calculated fields."""
        direction = self.resolve_direction(sort_filter, direction)
        if media_type == MediaTypes.TV.value:
            return self._sort_tv_media_list(queryset, sort_filter, direction)
        if media_type == MediaTypes.SEASON.value:
            return self._sort_season_media_list(queryset, sort_filter, direction)

        return self._sort_generic_media_list(queryset, sort_filter, direction)

    def _next_episode_air_date_value(self, media):
        """Return the air datetime for the next episode in watch order."""
        item = getattr(media, "item", None)
        if item is None:
            return None

        def _is_usable_datetime(value):
            return value is not None and getattr(value, "year", 0) >= MIN_PLAUSIBLE_YEAR

        def _progress_index():
            progress_value = getattr(media, "aggregated_progress", None)
            if progress_value is None:
                progress_value = getattr(media, "progress", 0) or 0
            try:
                index = int(progress_value)
            except (TypeError, ValueError):
                index = 0
            return max(index, 0)

        def _as_list(related):
            if related is None:
                return []
            if hasattr(related, "all"):
                return list(related.all())
            return list(related)

        def _ordered_events_for_item(source_item):
            events = [
                event
                for event in _as_list(getattr(source_item, "prefetched_events", None))
                if getattr(event, "content_number", None) is not None
            ]
            events.sort(key=lambda event: event.content_number)
            return events

        def _ordered_episodes_for_related(related):
            episodes = [
                episode
                for episode in _as_list(getattr(related, "episodes", None))
                if getattr(getattr(episode, "item", None), "episode_number", None)
                is not None
            ]
            episodes.sort(
                key=lambda episode: (
                    getattr(getattr(episode, "item", None), "episode_number", 0) or 0
                ),
            )
            return episodes

        media_type = getattr(item, "media_type", None)
        progress_index = _progress_index()

        if media_type == MediaTypes.TV.value:
            candidates = []
            seasons = [
                season
                for season in _as_list(getattr(media, "seasons", None))
                if getattr(getattr(season, "item", None), "season_number", None)
                not in (None, 0)
            ]
            seasons.sort(
                key=lambda season: (
                    getattr(getattr(season, "item", None), "season_number", 0) or 0
                ),
            )

            for season in seasons:
                season_item = getattr(season, "item", None)
                season_events = (
                    _ordered_events_for_item(season_item) if season_item else []
                )
                if season_events:
                    candidates.extend(season_events)
                    continue

                candidates.extend(_ordered_episodes_for_related(season))

            if progress_index >= len(candidates):
                # Seasons not started yet have no Season row, so their calendar
                # events are invisible above — without them a show whose next
                # episode opens an untracked season gets no air date and sorts
                # into the no-date tail.
                tracked_season_numbers = {
                    season.item.season_number
                    for season in seasons
                    if getattr(season, "item", None) is not None
                }
                preloaded = getattr(media, "_show_season_events", None)
                if preloaded is not None:
                    # The sort preloads every show's season events in one query.
                    untracked_events = [
                        event
                        for event in preloaded
                        if event.item.season_number not in tracked_season_numbers
                    ]
                else:
                    untracked_events = (
                        events.models.Event.objects.filter(
                            item__media_id=item.media_id,
                            item__source=item.source,
                            item__media_type=MediaTypes.SEASON.value,
                            item__season_number__gt=0,
                            content_number__isnull=False,
                        )
                        .exclude(item__season_number__in=tracked_season_numbers)
                        .order_by("item__season_number", "content_number")
                    )
                candidates.extend(untracked_events)

            if progress_index >= len(candidates):
                return None

            candidate = candidates[progress_index]
            air_date = getattr(candidate, "datetime", None)
            if air_date is None:
                air_date = getattr(
                    getattr(candidate, "item", None), "release_datetime", None
                )
            return air_date if _is_usable_datetime(air_date) else None

        if media_type == MediaTypes.SEASON.value:
            candidates = _ordered_events_for_item(item)
            if not candidates:
                candidates = _ordered_episodes_for_related(media)

            if progress_index >= len(candidates):
                return None

            candidate = candidates[progress_index]
            air_date = getattr(candidate, "datetime", None)
            if air_date is None:
                air_date = getattr(
                    getattr(candidate, "item", None), "release_datetime", None
                )
            return air_date if _is_usable_datetime(air_date) else None

        if media_type == MediaTypes.ANIME.value:
            candidates = _ordered_events_for_item(item)
            if not candidates:
                candidates = _ordered_episodes_for_related(media)

            if progress_index >= len(candidates):
                return None

            candidate = candidates[progress_index]
            air_date = getattr(candidate, "datetime", None)
            if air_date is None:
                air_date = getattr(
                    getattr(candidate, "item", None), "release_datetime", None
                )
            return air_date if _is_usable_datetime(air_date) else None

        return None

    def _preload_show_season_events(self, media_items):
        """Load the season events of every show in ``media_items`` in one query.

        A caught-up show's next episode can open a season the user has not
        started, whose events _next_episode_air_date_value would otherwise
        read with a query per show (193 on a 267-show library).
        """
        shows = [
            media
            for media in media_items
            if getattr(getattr(media, "item", None), "media_type", None)
            == MediaTypes.TV.value
        ]
        if not shows:
            return
        keys = {(media.item.media_id, media.item.source) for media in shows}
        by_show = {key: [] for key in keys}
        season_events = (
            events.models.Event.objects.filter(
                item__media_id__in={media_id for media_id, _ in keys},
                item__source__in={source for _, source in keys},
                item__media_type=MediaTypes.SEASON.value,
                item__season_number__gt=0,
                content_number__isnull=False,
            )
            .select_related("item")
            .order_by("item__season_number", "content_number")
        )
        for event in season_events:
            key = (event.item.media_id, event.item.source)
            if key in by_show:
                by_show[key].append(event)
        for media in shows:
            media._show_season_events = by_show[(media.item.media_id, media.item.source)]

    def _sort_media_items_by_next_episode_air_date(self, media_items, direction):
        """Sort media items by next episode air date with missing dates last."""
        with_dates = []
        without_dates = []
        self._preload_show_season_events(media_items)

        for media in media_items:
            next_episode_air_date = self._next_episode_air_date_value(media)
            media.next_episode_air_date = next_episode_air_date
            if next_episode_air_date is not None:
                with_dates.append((media, next_episode_air_date))
            else:
                without_dates.append(media)

        if direction == "desc":
            with_dates.sort(
                key=lambda entry: (
                    entry[1],
                    getattr(getattr(entry[0], "item", None), "title", "").lower(),
                ),
                reverse=True,
            )
        else:
            with_dates.sort(
                key=lambda entry: (
                    entry[1],
                    getattr(getattr(entry[0], "item", None), "title", "").lower(),
                ),
            )

        without_dates.sort(
            key=lambda media: getattr(
                getattr(media, "item", None), "title", ""
            ).lower(),
        )
        return [media for media, _air_date in with_dates] + without_dates

    def _sort_tv_media_list(self, queryset, sort_filter, direction):
        """Sort TV media list based on the sort criteria."""
        if sort_filter == "start_date":
            # Annotate with the minimum start_date from related seasons/episodes
            queryset = queryset.annotate(
                calculated_start_date=models.Min(
                    "seasons__episodes__end_date",
                    filter=models.Q(seasons__item__season_number__gt=0),
                ),
            )
            order = (
                models.F("calculated_start_date").asc(nulls_last=True)
                if direction == "asc"
                else models.F("calculated_start_date").desc(nulls_last=True)
            )
            return queryset.order_by(order, models.functions.Lower("item__title"))

        if sort_filter == "end_date":
            # Annotate with the maximum end_date from related seasons/episodes
            queryset = queryset.annotate(
                calculated_end_date=models.Max(
                    "seasons__episodes__end_date",
                    filter=models.Q(seasons__item__season_number__gt=0),
                ),
            )
            order = (
                models.F("calculated_end_date").asc(nulls_last=True)
                if direction == "asc"
                else models.F("calculated_end_date").desc(nulls_last=True)
            )
            return queryset.order_by(order, models.functions.Lower("item__title"))

        if sort_filter == "next_episode_air_date":
            return self._sort_media_items_by_next_episode_air_date(
                list(queryset), direction
            )

        if sort_filter == "progress":
            # Annotate with the sum of episodes watched (excluding season 0)
            queryset = queryset.annotate(
                # Count episodes in regular seasons (season_number > 0)
                calculated_progress=models.Count(
                    "seasons__episodes",
                    filter=models.Q(seasons__item__season_number__gt=0),
                ),
            )
            order = (
                models.F("calculated_progress").asc(nulls_last=True)
                if direction == "asc"
                else models.F("calculated_progress").desc(nulls_last=True)
            )
            return queryset.order_by(order, models.functions.Lower("item__title"))

        if sort_filter == "time_left":
            # For time_left sorting, we need custom Python sorting
            # Return queryset as-is for custom sorting in views
            return queryset

        # Default to generic sorting
        return self._sort_generic_media_list(queryset, sort_filter, direction)

    def _sort_season_media_list(self, queryset, sort_filter, direction):
        """Sort Season media list based on the sort criteria."""
        if sort_filter == "start_date":
            # Annotate with the minimum end_date from related episodes
            queryset = queryset.annotate(
                calculated_start_date=models.Min("episodes__end_date"),
            )
            order = (
                models.F("calculated_start_date").asc(nulls_last=True)
                if direction == "asc"
                else models.F("calculated_start_date").desc(nulls_last=True)
            )
            return queryset.order_by(order, models.functions.Lower("item__title"))

        if sort_filter == "end_date":
            # Annotate with the maximum end_date from related episodes
            queryset = queryset.annotate(
                calculated_end_date=models.Max("episodes__end_date"),
            )
            order = (
                models.F("calculated_end_date").asc(nulls_last=True)
                if direction == "asc"
                else models.F("calculated_end_date").desc(nulls_last=True)
            )
            return queryset.order_by(order, models.functions.Lower("item__title"))

        if sort_filter == "next_episode_air_date":
            return self._sort_media_items_by_next_episode_air_date(
                list(queryset), direction
            )

        if sort_filter == "progress":
            # Annotate with the maximum episode number
            queryset = queryset.annotate(
                calculated_progress=models.Max("episodes__item__episode_number"),
            )
            order = (
                models.F("calculated_progress").asc(nulls_last=True)
                if direction == "asc"
                else models.F("calculated_progress").desc(nulls_last=True)
            )
            return queryset.order_by(order, models.functions.Lower("item__title"))

        # Default to generic sorting
        return self._sort_generic_media_list(queryset, sort_filter, direction)

    def _sort_generic_media_list(self, queryset, sort_filter, direction):
        """Apply generic sorting logic for all media types."""
        if sort_filter == "author":
            return self._sort_media_list_by_author(list(queryset), direction)

        if sort_filter == "next_episode_air_date":
            return self._sort_media_items_by_next_episode_air_date(
                list(queryset), direction
            )

        # Handle progress sorting specially to use aggregated progress
        if sort_filter in ("progress", "plays"):
            # Since we're now sorting after aggregation, we can use the aggregated_progress attribute
            # Convert to list for Python-based sorting since aggregated_progress is a Python attribute
            media_list = list(queryset)
            return sorted(
                media_list,
                key=lambda x: (
                    getattr(x, "aggregated_progress", x.progress),
                    x.item.title.lower(),
                ),
                reverse=(direction == "desc"),
            )

        # Handle sorting by date fields with special null handling
        if sort_filter in ("start_date", "end_date", "date_added"):
            sort_field = "created_at" if sort_filter == "date_added" else sort_filter
            order = (
                models.F(sort_field).asc(nulls_last=True)
                if direction == "asc"
                else models.F(sort_field).desc(nulls_last=True)
            )
            return queryset.order_by(order, models.functions.Lower("item__title"))

        if sort_filter == "release_date":
            order = (
                models.F("item__release_datetime").asc(nulls_last=True)
                if direction == "asc"
                else models.F("item__release_datetime").desc(nulls_last=True)
            )
            return queryset.order_by(order, models.functions.Lower("item__title"))

        if sort_filter == "popularity":
            order = (
                models.F("item__trakt_popularity_rank").asc(nulls_last=True)
                if direction == "asc"
                else models.F("item__trakt_popularity_rank").desc(nulls_last=True)
            )
            return queryset.order_by(order, models.functions.Lower("item__title"))

        if sort_filter == "critic_rating":
            order = (
                models.F("item__provider_rating").asc(nulls_last=True)
                if direction == "asc"
                else models.F("item__provider_rating").desc(nulls_last=True)
            )
            return queryset.order_by(order, models.functions.Lower("item__title"))

        # Handle sorting by Item fields
        item_fields = [f.name for f in Item._meta.fields]
        if sort_filter in item_fields:
            if sort_filter == "title":
                # Case-insensitive title sorting
                expr = models.functions.Lower("item__title")
                order = expr.asc() if direction == "asc" else expr.desc()
                return queryset.order_by(order)
            # Default sorting for other Item fields
            order = (
                models.F(f"item__{sort_filter}").asc(nulls_last=True)
                if direction == "asc"
                else models.F(f"item__{sort_filter}").desc(nulls_last=True)
            )
            return queryset.order_by(order, models.functions.Lower("item__title"))

        # Default sorting by media field
        order = (
            models.F(sort_filter).asc(nulls_last=True)
            if direction == "asc"
            else models.F(sort_filter).desc(nulls_last=True)
        )
        return queryset.order_by(order, models.functions.Lower("item__title"))

    def _sort_media_list_by_author(self, media_list, direction):
        """Sort media items by their first persisted author, keeping missing authors last."""

        def _primary_author(media):
            authors = getattr(getattr(media, "item", None), "authors", None) or []
            if not isinstance(authors, list):
                authors = [authors]
            for author in authors:
                author_text = str(author).strip()
                if author_text:
                    return author_text
            return ""

        with_author = []
        without_author = []
        for media in media_list:
            if _primary_author(media):
                with_author.append(media)
            else:
                without_author.append(media)

        with_author.sort(
            key=lambda media: (
                _primary_author(media).lower(),
                getattr(getattr(media, "item", None), "title", "").lower(),
            ),
            reverse=direction == "desc",
        )
        without_author.sort(
            key=lambda media: getattr(
                getattr(media, "item", None), "title", ""
            ).lower(),
        )
        return with_author + without_author

    def _fix_missing_season_images(self, season_list):
        """Annotate season cards with a display fallback without persisting it."""
        from app import helpers

        for season in season_list:
            item = getattr(season, "item", None)
            if item is None:
                continue

            show_item = getattr(getattr(season, "related_tv", None), "item", None)
            if show_item is None:
                show_item = (
                    Item.objects.filter(
                        media_id=item.media_id,
                        source=item.source,
                        media_type=MediaTypes.TV.value,
                    )
                    .only("image")
                    .first()
                )
            show_image = getattr(show_item, "image", None)
            primary_image = item.image

            # Older rows may have the TV show's poster copied onto the season item.
            # Keep using it visually, but mark it as a fallback rather than real
            # season art when it matches the tracked show poster exactly.
            if (
                helpers.has_real_image(primary_image)
                and helpers.has_real_image(show_image)
                and primary_image == show_image
            ):
                primary_image = None

            image, image_source = helpers.resolve_image_with_fallback(
                primary_image,
                show_image,
            )
            season.card_image_override = image
            season.card_image_source = image_source

    def _fix_missing_music_images(self, music_list):
        """Annotate music track cards with an album-cover fallback without persisting it."""
        from app import helpers

        for music in music_list:
            item = getattr(music, "item", None)
            if item is None:
                continue

            album = getattr(music, "album", None)
            album_image = getattr(album, "image", None)

            image, image_source = helpers.resolve_image_with_fallback(
                item.image,
                album_image,
            )
            music.card_image_override = image
            music.card_image_source = image_source

    def annotate_max_progress(self, media_list, media_type, *, cached_only=False):
        """Annotate max_progress for all media items.

        ``cached_only`` (list pages): TMDB seasons never wait on the provider.
        """
        current_datetime = timezone.now()

        if media_type in (MediaTypes.MOVIE.value, MediaTypes.COMIC_ISSUE.value):
            for media in media_list:
                media.max_progress = 1
            return

        if media_type == MediaTypes.TV.value:
            self._annotate_tv_released_episodes(media_list, current_datetime)
            return

        if media_type == MediaTypes.ANIME.value:
            grouped_media = [
                media
                for media in media_list
                if getattr(getattr(media, "item", None), "media_type", None)
                == MediaTypes.TV.value
            ]
            flat_media = [media for media in media_list if media not in grouped_media]
            if grouped_media:
                self._annotate_tv_released_episodes(grouped_media, current_datetime)
            if not flat_media:
                return
            media_list = flat_media

        if media_type == MediaTypes.SEASON.value:
            # For seasons, use metadata max_progress instead of database annotation
            # The metadata value is more accurate as it reflects the actual total episodes
            # from the provider, not just episodes with release_datetime set
            from app.providers import services, tmdb

            # List pages read a TMDB season's provider total from cache only: a
            # live fetch per row took a cold Seasons library page to 24 s on the
            # 5 req/s TMDB bucket. A miss keeps the released-episode count from
            # the DB, the same fallback a failed fetch always had. Model logic
            # (rewatch, completion) still needs the real length, so it fetches.
            tmdb_seasons = [
                season
                for season in media_list
                if cached_only and season.item.source == Sources.TMDB.value
            ]
            self._annotate_season_released_episodes(tmdb_seasons, current_datetime)
            for season in tmdb_seasons:
                cached, _missing = tmdb.get_cached_seasons(
                    season.item.media_id,
                    [season.item.season_number],
                )
                season_data = cached.get(f"season/{season.item.season_number}") or {}
                if season_data.get("max_progress") is not None:
                    season.max_progress = season_data["max_progress"]

            for season in media_list:
                if season in tmdb_seasons:
                    continue
                try:
                    season_metadata = services.get_media_metadata(
                        MediaTypes.SEASON.value,
                        season.item.media_id,
                        season.item.source,
                        [season.item.season_number],
                    )
                    # Use metadata max_progress if available, otherwise fall back to annotation
                    metadata_max_progress = season_metadata.get("max_progress")
                    if metadata_max_progress is not None:
                        season.max_progress = metadata_max_progress
                    else:
                        # Fall back to database annotation if metadata doesn't have max_progress
                        self._annotate_season_released_episodes(
                            [season], current_datetime
                        )
                except Exception:
                    # If metadata fetch fails, fall back to database annotation
                    self._annotate_season_released_episodes([season], current_datetime)
            return

        if media_type == MediaTypes.BOOK.value:
            for media in media_list:
                media.max_progress = media.item.book_max_progress
            return

        if media_type in {
            MediaTypes.ANIME.value,
            MediaTypes.MANGA.value,
            MediaTypes.COMIC.value,
        }:
            from app import custom_metadata

            manual_item_ids = set()
            for media in media_list:
                if media.item.source != Sources.MANUAL.value:
                    continue
                details = custom_metadata.build_manual_detail_payload(media.item)
                manual_value = custom_metadata.manual_max_progress(
                    media.item,
                    details,
                    fallback_max_progress=getattr(media, "max_progress", None),
                )
                # Items without a manual max_progress fall through to the
                # events-derived annotation below.
                if manual_value is None:
                    continue
                media.max_progress = manual_value
                manual_item_ids.add(media.item.id)
            if all(media.item.id in manual_item_ids for media in media_list):
                return
        else:
            manual_item_ids = set()

        # For other media types, calculate max_progress from events
        # Create a dictionary mapping item_id to max content_number
        max_progress_dict = {}

        item_ids = [media.item.id for media in media_list]

        # Fetch all relevant events in a single query
        events_data = events.models.Event.objects.filter(
            item_id__in=item_ids,
            datetime__lte=current_datetime,
        ).values("item_id", "content_number")

        # Process events to find max content number per item
        for event in events_data:
            item_id = event["item_id"]
            content_number = event["content_number"]
            if content_number is not None:
                current_max = max_progress_dict.get(item_id, 0)
                max_progress_dict[item_id] = max(current_max, content_number)

        for media in media_list:
            if media.item.id in manual_item_ids:
                continue
            media.max_progress = max_progress_dict.get(media.item.id)

    def annotate_episode_progress(self, media_list, media_type=None):
        """Annotate released and provider-total episode counts in bulk.

        The API needs both the released count used by ``episodes_left`` and the
        provider's full count.  Season max-progress historically performs a
        provider lookup per row, which is appropriate for some web sorting
        paths but not for an API page.  This method deliberately uses the
        local release/event queries for seasons and the persisted provider
        count for the full denominator.
        """
        media_list = list(media_list)
        media_by_type = defaultdict(list)
        for media in media_list:
            item = getattr(media, "item", None)
            item_type = getattr(item, "media_type", None)
            if item_type in {
                MediaTypes.TV.value,
                MediaTypes.SEASON.value,
                MediaTypes.ANIME.value,
            }:
                if item_type == MediaTypes.SEASON.value:
                    route_type = MediaTypes.SEASON.value
                elif media_type == MediaTypes.ANIME.value:
                    route_type = MediaTypes.ANIME.value
                else:
                    route_type = media_type or item_type
                if route_type == MediaTypes.ANIME.value:
                    media_by_type[MediaTypes.ANIME.value].append(media)
                else:
                    media_by_type[item_type].append(media)

        current_datetime = timezone.now()
        for route_type, typed_media in media_by_type.items():
            if route_type == MediaTypes.SEASON.value:
                self._annotate_season_released_episodes(
                    typed_media,
                    current_datetime,
                )
            else:
                self.annotate_max_progress(typed_media, route_type)
            self._annotate_total_episode_count(typed_media, route_type)

        return media_list

    def _annotate_total_episode_count(self, media_list, media_type):
        """Annotate provider totals, excluding dropped TV seasons."""
        for media in media_list:
            item = getattr(media, "item", None)
            total = getattr(item, "provider_episode_count", None)

            if media_type == MediaTypes.TV.value or (
                media_type == MediaTypes.ANIME.value
                and getattr(item, "media_type", None) == MediaTypes.TV.value
            ):
                seasons = list(media.seasons.all())
                main_seasons = [
                    season
                    for season in seasons
                    if getattr(season.item, "season_number", None) not in (None, 0)
                ]
                dropped_seasons = [
                    season
                    for season in main_seasons
                    if season.status == Status.DROPPED.value
                ]
                if dropped_seasons:
                    active_counts = [
                        getattr(season.item, "provider_episode_count", None)
                        for season in main_seasons
                        if season.status != Status.DROPPED.value
                    ]
                    total = (
                        sum(active_counts)
                        if all(count is not None for count in active_counts)
                        else None
                    )
                elif total is None:
                    season_counts = [
                        getattr(season.item, "provider_episode_count", None)
                        for season in main_seasons
                    ]
                    if season_counts and all(count is not None for count in season_counts):
                        total = sum(season_counts)

            media.total_episode_count = total

    def _annotate_tv_released_episodes(self, tv_list, current_datetime):
        """Annotate TV shows with the number of released episodes."""
        if not tv_list:
            return

        tracked_seasons = {}
        for tv in tv_list:
            tracked_seasons[(tv.item.media_id, tv.item.source)] = (
                {season.item.season_number for season in tv.seasons.all()}
                if tv.pk is not None
                else set()
            )
        breakdowns = released_episode_breakdowns(
            tracked_seasons.keys(),
            current_datetime,
            tracked_seasons,
        )

        for tv in tv_list:
            key = (tv.item.media_id, tv.item.source)
            breakdown = breakdowns.get(key, {})
            tv.released_episode_breakdown = breakdown
            if breakdown:
                dropped_season_numbers = (
                    {
                        season.item.season_number
                        for season in tv.seasons.all()
                        if season.status == Status.DROPPED.value
                        and season.item.season_number != 0
                    }
                    if tv.pk is not None
                    else set()
                )
                effective_count = sum(
                    count
                    for season_num, count in breakdown.items()
                    if season_num not in dropped_season_numbers
                )
                tv.max_progress = effective_count or None
            else:
                tv.max_progress = None
                if tv.item.source == Sources.MANUAL.value:
                    from app import custom_metadata

                    details = custom_metadata.build_manual_detail_payload(tv.item)
                    tv.max_progress = custom_metadata.manual_max_progress(
                        tv.item,
                        details,
                        fallback_max_progress=None,
                    )

    def _annotate_season_released_episodes(self, season_list, current_datetime):
        """Annotate seasons with the number of released episodes."""
        if not season_list:
            return

        season_keys = {
            (season.item.media_id, season.item.source, season.item.season_number)
            for season in season_list
        }
        media_ids = {media_id for media_id, _, _ in season_keys}
        media_sources = {source for _, source, _ in season_keys}
        season_numbers = {
            season_number
            for _, _, season_number in season_keys
            if season_number is not None
        }

        released_by_season: dict[tuple[str, str, int], int] = {}

        episode_rows = (
            Item.objects.filter(
                media_type=MediaTypes.EPISODE.value,
                media_id__in=media_ids,
                source__in=media_sources,
                season_number__in=season_numbers,
                release_datetime__isnull=False,
                release_datetime__lte=current_datetime,
            )
            .values("media_id", "source", "season_number")
            .annotate(max_episode=models.Max("episode_number"))
        )

        for row in episode_rows:
            key = (row["media_id"], row["source"], row["season_number"])
            max_episode = row["max_episode"] or 0
            released_by_season[key] = max(released_by_season.get(key, 0), max_episode)

        released_events = (
            events.models.Event.objects.filter(
                item__media_id__in=media_ids,
                item__source__in=media_sources,
                item__media_type=MediaTypes.SEASON.value,
                item__season_number__in=season_numbers,
                datetime__lte=current_datetime,
                content_number__isnull=False,
            )
            .exclude(datetime__year__lt=1900)
            .values(
                "item__media_id",
                "item__source",
                "item__season_number",
            )
            .annotate(max_episode=models.Max("content_number"))
        )

        for row in released_events:
            key = (
                row["item__media_id"],
                row["item__source"],
                row["item__season_number"],
            )
            max_episode = row["max_episode"] or 0
            released_by_season[key] = max(released_by_season.get(key, 0), max_episode)

        for season in season_list:
            key = (season.item.media_id, season.item.source, season.item.season_number)
            season.max_progress = released_by_season.get(key)
            if (
                season.max_progress is None
                and season.item.source == Sources.MANUAL.value
            ):
                from app import custom_metadata

                details = custom_metadata.build_manual_detail_payload(season.item)
                season.max_progress = custom_metadata.manual_max_progress(
                    season.item,
                    details,
                    fallback_max_progress=None,
                )

    def fetch_media_for_items(self, media_types, item_ids, user, status_filter=None):
        """Fetch media objects for given items, optionally filtering by status.

        Args:
            media_types: Iterable of media type strings to query
            item_ids: QuerySet or list of item IDs to fetch media for
            user: User to filter media by
            status_filter: Optional iterable of status values to filter by

        Returns:
            dict mapping item_id to media object
        """
        media_by_item_id = {}

        for media_type in media_types:
            model = apps.get_model("app", media_type)

            if media_type == MediaTypes.EPISODE.value:
                filter_kwargs = {
                    "item__in": item_ids,
                    "related_season__user": user,
                }
                if status_filter:
                    filter_kwargs["related_season__status__in"] = status_filter
            else:
                filter_kwargs = {
                    "item__in": item_ids,
                    "user": user,
                }
                if status_filter:
                    filter_kwargs["status__in"] = status_filter

            queryset = model.objects.filter(**filter_kwargs).select_related("item")
            queryset = self._apply_prefetch_related(queryset, media_type)
            self.annotate_max_progress(queryset, media_type)

            for entry in queryset:
                media_by_item_id.setdefault(entry.item_id, entry)

        return media_by_item_id

    def get_media(
        self,
        user,
        media_type,
        instance_id,
        *,
        media_id=None,
        source=None,
    ):
        """Get user media object given the media type and item.

        An `anime` instance_id is an Anime row or a TV row filed as anime
        (separate tables, so the pks overlap). Pass the title's `media_id`
        and `source` when known: when both tables have the pk, the row of
        that title wins. Otherwise Anime first, then TV, as before.
        """
        if media_type == MediaTypes.ANIME.value:
            Anime = apps.get_model("app", "Anime")
            TV = apps.get_model("app", "TV")
            rows = [
                Anime.objects.filter(id=instance_id, user=user).select_related("item").first(),
                TV.objects.filter(
                    id=instance_id,
                    user=user,
                    item__library_media_type=MediaTypes.ANIME.value,
                )
                .select_related("item")
                .first(),
            ]
            rows = [row for row in rows if row is not None]
            if media_id and source:
                for row in rows:
                    if row.item.media_id == str(media_id) and row.item.source == source:
                        return row
            if rows:
                return rows[0]
            msg = f"No anime or anime-filed show with id {instance_id}."
            raise TV.DoesNotExist(msg)

        model = apps.get_model(app_label="app", model_name=media_type)
        params = self._get_media_params(
            user,
            media_type,
            instance_id,
        )

        return model.objects.get(**params)

    def get_media_prefetch(
        self,
        user,
        media_type,
        instance_id,
    ):
        """Get user media object with prefetch_related applied."""
        if media_type == MediaTypes.ANIME.value:
            Anime = apps.get_model("app", "Anime")
            TV = apps.get_model("app", "TV")
            anime_queryset = Anime.objects.filter(id=instance_id, user=user)
            if anime_queryset.exists():
                anime_queryset = self._apply_prefetch_related(
                    anime_queryset,
                    media_type,
                )
                self.annotate_max_progress(anime_queryset, media_type)
                return anime_queryset[0]

            tv_queryset = TV.objects.filter(
                id=instance_id,
                user=user,
                item__library_media_type=MediaTypes.ANIME.value,
            )
            tv_queryset = self._apply_prefetch_related(tv_queryset, media_type)
            self.annotate_max_progress(tv_queryset, media_type)
            return tv_queryset[0]

        model = apps.get_model(app_label="app", model_name=media_type)
        params = self._get_media_params(
            user,
            media_type,
            instance_id,
        )

        queryset = model.objects.filter(**params)

        queryset = self._apply_prefetch_related(queryset, media_type)
        self.annotate_max_progress(queryset, media_type)

        return queryset[0]

    def _get_media_params(
        self,
        user,
        media_type,
        instance_id,
    ):
        """Get the common filter parameters for media queries."""
        params = {"id": instance_id}

        if media_type == MediaTypes.EPISODE.value:
            params["related_season__user"] = user
        else:
            params["user"] = user

        return params

    def filter_media(
        self,
        user,
        media_id,
        media_type,
        source,
        season_number=None,
        episode_number=None,
        library_media_type=None,
    ):
        """Filter media objects based on parameters."""
        if media_type == MediaTypes.ANIME.value and source in {
            Sources.TMDB.value,
            Sources.TVDB.value,
        }:
            model = apps.get_model("app", "TV")
        else:
            model = apps.get_model(app_label="app", model_name=media_type)
        params = self._filter_media_params(
            media_type,
            media_id,
            source,
            user,
            season_number,
            episode_number,
        )

        queryset = model.objects.filter(**params)

        # FORK: bucket-aware scoping, mirrors api.helpers.resolve_item_queryset —
        # Item rows are bucketed by library_media_type (e.g. grouped-anime rows
        # share a season/episode number with a plain-TV row); default to the
        # non-anime bucket unless a bucket is explicitly requested.
        if media_type in (
            MediaTypes.TV.value,
            MediaTypes.SEASON.value,
            MediaTypes.EPISODE.value,
        ):
            if library_media_type:
                queryset = queryset.filter(
                    item__library_media_type=library_media_type,
                )
            else:
                queryset = queryset.exclude(
                    item__library_media_type=MediaTypes.ANIME.value,
                )

        return queryset

    def filter_media_prefetch(
        self,
        user,
        media_id,
        media_type,
        source,
        season_number=None,
        episode_number=None,
        library_media_type=None,
        annotate_progress=True,
    ):
        """Filter user media object with prefetch_related applied."""
        queryset = self.filter_media(
            user,
            media_id,
            media_type,
            source,
            season_number,
            episode_number,
            library_media_type,
        )
        queryset = self._apply_prefetch_related(queryset, media_type)
        queryset = queryset.select_related("item")
        if annotate_progress:
            self.annotate_max_progress(queryset, media_type)

        return queryset

    def get_serie_seasons(
        self,
        user,
        media_id,
        source,
        season_numbers=None,
        library_media_type=None,
        annotate_progress=True,
    ):
        """Return tracked season consumptions for a show."""
        queryset = self.filter_media_prefetch(
            user,
            media_id,
            MediaTypes.SEASON.value,
            source,
            library_media_type=library_media_type,
            annotate_progress=annotate_progress,
        )

        if season_numbers is not None:
            season_numbers = [number for number in season_numbers if number is not None]
            if not season_numbers:
                return queryset.none()
            queryset = queryset.filter(item__season_number__in=season_numbers)

        return queryset

    def get_serie_season_lists_by_number(self, user, tracked_seasons):
        """Return a dictionary mapping season numbers to their list memberships."""
        tracked_seasons = list(tracked_seasons)
        if user is None or not tracked_seasons:
            return {}

        custom_list_item_model = apps.get_model(
            app_label="lists",
            model_name="customlistitem",
        )
        lists_by_item_id = custom_list_item_model.objects.get_user_item_lists_map(
            user,
            [tracked.item_id for tracked in tracked_seasons],
        )

        lists_by_number = {}
        for tracked in tracked_seasons:
            season_number = getattr(tracked.item, "season_number", None)
            if season_number is None:
                continue
            lists_by_number[season_number] = lists_by_item_id.get(tracked.item_id, [])

        return lists_by_number

    def get_season_episodes(
        self,
        user,
        media_id,
        source,
        season_number=None,
        episode_numbers=None,
        library_media_type=None,
    ):
        """Return tracked episode consumptions for a show."""
        queryset = self.filter_media_prefetch(
            user,
            media_id,
            MediaTypes.EPISODE.value,
            source,
            season_number=season_number,
            library_media_type=library_media_type,
        )

        if episode_numbers is not None:
            episode_numbers = [
                number for number in episode_numbers if number is not None
            ]
            if not episode_numbers:
                return queryset.none()
            queryset = queryset.filter(item__episode_number__in=episode_numbers)

        return queryset

    def get_season_episode_lists_by_number(self, user, tracked_episodes):
        """Return a dictionary mapping episode numbers to their list memberships."""
        tracked_episodes = list(tracked_episodes)
        if user is None or not tracked_episodes:
            return {}

        custom_list_item_model = apps.get_model(
            app_label="lists",
            model_name="customlistitem",
        )
        lists_by_item_id = custom_list_item_model.objects.get_user_item_lists_map(
            user,
            [tracked.item_id for tracked in tracked_episodes],
        )

        lists_by_number = {}
        for tracked in tracked_episodes:
            episode_number = getattr(tracked.item, "episode_number", None)
            if episode_number is None:
                continue
            lists_by_number[episode_number] = lists_by_item_id.get(tracked.item_id, [])

        return lists_by_number

    def _filter_media_params(
        self,
        media_type,
        media_id,
        source,
        user,
        season_number=None,
        episode_number=None,
    ):
        """Get the common filter parameters for media queries."""
        params = {
            "item__media_type": media_type,
            "item__source": source,
            "item__media_id": media_id,
        }

        if media_type == MediaTypes.ANIME.value and source in {
            Sources.TMDB.value,
            Sources.TVDB.value,
        }:
            params["item__media_type"] = MediaTypes.TV.value
            params["item__library_media_type"] = MediaTypes.ANIME.value

        if media_type == MediaTypes.SEASON.value:
            if season_number is not None:
                params["item__season_number"] = season_number
            params["user"] = user
        elif media_type == MediaTypes.EPISODE.value:
            params["item__season_number"] = season_number
            if episode_number is not None:
                params["item__episode_number"] = episode_number
            params["related_season__user"] = user
        else:
            params["user"] = user

        return params
