"""A Discover row's full list, for its See All page.

The list starts as the row on Discover shows it (its titles, then the ones it
keeps in reserve) and grows from the row's source, a page at a time, as the
reader nears the end. Rows ranked from the user's own library have no source
to go on with and end there.

The list is kept in the cache for the visit and only ever added to, so a
position in it stays the same title. A Hide or an Add to Planning deletes the
row caches, and the next page must neither wait for a rebuild nor skip titles;
what was hidden or planned since is left out as a page is read.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import uuid4

from django.core.cache import cache

from app.discover import tab_cache
from app.discover.artwork import hydrate_list_posters
from app.discover.filters import (
    get_feedback_keys_by_media_type,
    get_tracked_keys_by_media_type,
)
from app.discover.provider_candidates import _provider_row_candidates
from app.discover.registry import ALL_MEDIA_KEY, get_rows
from app.discover.schemas import CandidateItem, RowDefinition, RowResult
from app.discover.service import (
    _blocked_statuses_for_row,
    _trakt_row_provider_fallback_candidates,
    get_discover_rows,
)
from app.discover.trakt_candidates import _is_established
from app.models import MediaTypes

PAGE_SIZE = 24
LIST_TTL = 60 * 60 * 2
# Where a list stops, whatever its source still has.
MAX_TITLES = 1000
# Source pages one request may read: most titles of a page can be tracked.
MAX_READS = 4
# Pages in a row that may add no new title before a list ends: a source that
# repeats itself would otherwise be read for ever.
MAX_REPEATS = 8
SOURCE_ROWS = {"trending_right_now", "all_time_greats_unseen", "coming_soon"}
# Their one chart is already in the row.
UNPAGED_TYPES = {MediaTypes.BOARDGAME.value, MediaTypes.PODCAST.value}
TMDB_TYPES = {MediaTypes.MOVIE.value, MediaTypes.TV.value, MediaTypes.ANIME.value}
# What a card needs; a ranked title's score breakdown is ten times larger.
CARD_FIELDS = (
    "media_type",
    "source",
    "media_id",
    "title",
    "original_title",
    "localized_title",
    "image",
    "release_date",
)


@dataclass(slots=True)
class ListPage:
    """One page of a row's list; ``cursor`` reads the next, "" at the end."""

    row: RowDefinition
    items: list[CandidateItem]
    cursor: str


def has_source(media_type: str, row_key: str) -> bool:
    """Return whether a row can go on past the titles it keeps."""
    return row_key in SOURCE_ROWS and media_type not in UNPAGED_TYPES


def has_more(row: RowResult, media_type: str) -> bool:
    """Return whether a row's list holds more than the row shows."""
    return bool(row.items) and (bool(row.reserve_items) or has_source(media_type, row.key))


def _slim(candidate: CandidateItem) -> dict:
    return {field: getattr(candidate, field) for field in CARD_FIELDS}


def _identity(entry: dict) -> tuple[str, str, str]:
    return entry["media_type"], entry["source"], str(entry["media_id"])


def _cached_row(user, media_type: str, row_key: str) -> RowResult | None:
    """Return the row as a Discover tab last showed it."""
    for tab in (media_type, ALL_MEDIA_KEY):
        for show_more in (True, False):
            payload, _is_stale = tab_cache.get_tab_cache(user.id, tab, show_more=show_more)
            for entry in (payload or {}).get("rows") or []:
                items = entry.get("items") or []
                if (
                    entry.get("key") == row_key
                    and items
                    and items[0].get("media_type") == media_type
                ):
                    return RowResult.from_dict(entry)
    return None


def _start(user, media_type: str, row_key: str) -> dict:
    """Return a new list: the row's own titles."""
    row = _cached_row(user, media_type, row_key)
    if row is None:
        rows = get_discover_rows(user, media_type, show_more=True, row_keys=[row_key])
        row = rows[0] if rows else None
    items = [_slim(item) for item in (*row.items, *row.reserve_items)] if row else []
    return {
        "items": items,
        "source_page": 1,
        "fallback": False,
        "missed": False,
        "repeats": 0,
        "done": not has_source(media_type, row_key),
    }


def _grow(state: dict, media_type: str, row_key: str) -> bool:
    """Add the source's next page to a list; False when the source had none."""
    page = state["source_page"]
    if state["fallback"]:
        found = _trakt_row_provider_fallback_candidates(media_type, row_key, page=page)
    else:
        found = _provider_row_candidates(media_type, row_key, page=page)
        if not found and page == 1 and media_type in TMDB_TYPES:
            # No Trakt here: the row came from TMDB or MyAnimeList, and so does the rest.
            state["fallback"] = True
            return True
    if not found:
        # The end, or a failed read (sources answer both with nothing): the next
        # request asks once more before the list ends.
        state["done"] = state["missed"]
        state["missed"] = True
        return False
    state["missed"] = False
    state["source_page"] = page + 1
    if not state["fallback"] and row_key == "all_time_greats_unseen" and media_type in TMDB_TYPES:
        fresh = [candidate for candidate in found if _is_established(candidate)]
    else:
        fresh = found
    before = len(state["items"])
    known = {_identity(entry) for entry in state["items"]}
    for candidate in fresh:
        if candidate.identity() not in known:
            known.add(candidate.identity())
            state["items"].append(_slim(candidate))
    state["repeats"] = 0 if len(state["items"]) > before else state["repeats"] + 1
    state["done"] = state["repeats"] >= MAX_REPEATS or len(state["items"]) >= MAX_TITLES
    return True


def _parse_cursor(cursor: str) -> tuple[str, int]:
    token, _, offset = (cursor or "").partition(".")
    return (token, int(offset)) if token.isalnum() and offset.isdecimal() else ("", 0)


def get_list_page(user, media_type: str, row_key: str, cursor: str = "") -> ListPage | None:
    """Return a page of a row's list, or None when there is no such row."""
    definition = next(
        (row for row in get_rows(media_type, include_show_more=True) if row.key == row_key),
        None,
    )
    if definition is None:
        return None

    token, offset = _parse_cursor(cursor)
    cache_key = f"discover_row_list_v1_{user.id}_{media_type}_{row_key}_{token}"
    state = cache.get(cache_key) if token else None
    if state is None:
        # A new visit, or one left open past the list's life: the page skips
        # the titles it already shows.
        token, offset = uuid4().hex, 0
        cache_key = f"discover_row_list_v1_{user.id}_{media_type}_{row_key}_{token}"
        state = _start(user, media_type, row_key)

    left_out = set(get_feedback_keys_by_media_type(user, media_type))
    if not definition.allow_tracked:
        left_out |= get_tracked_keys_by_media_type(
            user, media_type, statuses=_blocked_statuses_for_row(definition)
        )

    chosen: list[dict] = []
    reads = 0
    while len(chosen) < PAGE_SIZE:
        if offset < len(state["items"]):
            entry = state["items"][offset]
            offset += 1
            if _identity(entry) not in left_out:
                chosen.append(entry)
        elif state["done"] or reads >= MAX_READS:
            break
        elif _grow(state, media_type, row_key):
            reads += 1
        else:
            break

    items = [CandidateItem.from_dict(entry) for entry in chosen]
    hydrate_list_posters(media_type, items)
    for entry, item in zip(chosen, items, strict=True):
        entry["image"] = item.image
    cache.set(cache_key, state, LIST_TTL)

    ended = state["done"] and offset >= len(state["items"])
    return ListPage(row=definition, items=items, cursor="" if ended else f"{token}.{offset}")
