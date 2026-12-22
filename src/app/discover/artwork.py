"""Artwork hydration for Discover row candidates."""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from typing import TYPE_CHECKING

from django.conf import settings
from django.core.cache import cache

from app.discover.adapters import TMDB_ADAPTER
from app.discover.providers.tmdb_adapter import tmdb_base_params
from app.discover.service_helpers import VISIBLE_ITEMS_PER_ROW
from app.models import Item, MediaTypes, Sources
from app.providers import services

if TYPE_CHECKING:
    from app.discover.schemas import CandidateItem, RowDefinition, RowResult

logger = logging.getLogger(__name__)

POSTER_TTL_SECONDS = 60 * 60 * 24 * 7
POSTER_WORKERS = 8

ROW_CACHE_TTL_SECONDS = 60 * 60
ROW_CACHE_TTL_LOCAL_SECONDS = 60 * 30

PROVIDER_ARTWORK_HYDRATION_ROW_KEYS = {
    "trending_right_now",
    "all_time_greats_unseen",
    "coming_soon",
}


def _row_ttl_seconds(row_definition: RowDefinition) -> int:
    return (
        ROW_CACHE_TTL_LOCAL_SECONDS
        if row_definition.source == "local"
        else ROW_CACHE_TTL_SECONDS
    )


def _is_missing_image(candidate: CandidateItem) -> bool:
    return not candidate.image or candidate.image == settings.IMG_NONE


def _provider_media_type_for_artwork(candidate_media_type: str) -> str | None:
    if candidate_media_type == MediaTypes.MOVIE.value:
        return MediaTypes.MOVIE.value
    if candidate_media_type in {MediaTypes.TV.value, MediaTypes.ANIME.value}:
        return MediaTypes.TV.value
    return None


def _supports_provider_artwork_hydration(candidate: CandidateItem) -> bool:
    return (
        candidate.media_type == MediaTypes.BOARDGAME.value
        and candidate.source == Sources.BGG.value
    ) or (
        candidate.media_type == MediaTypes.MUSIC.value
        and candidate.source == Sources.MUSICBRAINZ.value
    )


def _hydrate_provider_ranked_artwork(
    candidates: list[CandidateItem],
    *,
    allow_remote: bool = True,
    hydrate_limit: int = VISIBLE_ITEMS_PER_ROW,
) -> None:
    """Hydrate missing artwork for top provider-ranked boardgame/music candidates."""
    display_candidates = [
        candidate
        for candidate in candidates[:hydrate_limit]
        if _supports_provider_artwork_hydration(candidate)
    ]
    if not display_candidates:
        return

    missing = [
        candidate for candidate in display_candidates if _is_missing_image(candidate)
    ]
    if not missing:
        return

    local_images = {
        (item.media_type, item.source, str(item.media_id)): item.image
        for item in Item.objects.filter(
            media_id__in=[candidate.media_id for candidate in missing],
            media_type__in=[MediaTypes.BOARDGAME.value, MediaTypes.MUSIC.value],
            source__in=[Sources.BGG.value, Sources.MUSICBRAINZ.value],
        ).only("media_type", "source", "media_id", "image")
        if item.image and item.image != settings.IMG_NONE
    }

    for candidate in missing:
        local_image = local_images.get(candidate.identity())
        if local_image:
            candidate.image = local_image

    if not allow_remote:
        return

    for candidate in missing:
        if not _is_missing_image(candidate):
            continue
        try:
            metadata = services.get_media_metadata(
                candidate.media_type,
                candidate.media_id,
                candidate.source,
            )
        except Exception as error:
            logger.warning(
                "discover_provider_artwork_lookup_failed media_type=%s source=%s media_id=%s error=%s",
                candidate.media_type,
                candidate.source,
                candidate.media_id,
                error,
            )
            continue

        image = (metadata or {}).get("image")
        if image and image != settings.IMG_NONE:
            candidate.image = image


def _hydrate_trakt_ranked_artwork(
    media_type: str,
    candidates: list[CandidateItem],
    *,
    allow_remote: bool = True,
    hydrate_limit: int = VISIBLE_ITEMS_PER_ROW,
) -> None:
    """Hydrate missing artwork for displayed Trakt-ranked TMDB candidates."""
    provider_media_type = _provider_media_type_for_artwork(media_type)
    if provider_media_type is None:
        return

    display_candidates = [
        candidate
        for candidate in candidates[:hydrate_limit]
        if candidate.media_type == media_type
        and candidate.source == TMDB_ADAPTER.provider
    ]
    if not display_candidates:
        return

    missing = [
        candidate for candidate in display_candidates if _is_missing_image(candidate)
    ]
    if not missing:
        return

    local_images = {
        str(item.media_id): item.image
        for item in Item.objects.filter(
            media_type=media_type,
            source=TMDB_ADAPTER.provider,
            media_id__in=[candidate.media_id for candidate in missing],
        ).only("media_id", "image")
        if item.image and item.image != settings.IMG_NONE
    }

    for candidate in missing:
        local_image = local_images.get(str(candidate.media_id))
        if local_image:
            candidate.image = local_image

    if not allow_remote:
        return

    for candidate in missing:
        if not _is_missing_image(candidate):
            continue
        try:
            metadata = services.get_media_metadata(
                provider_media_type,
                candidate.media_id,
                TMDB_ADAPTER.provider,
            )
        except Exception as error:
            logger.warning(
                "discover_tmdb_artwork_lookup_failed media_id=%s error=%s",
                candidate.media_id,
                error,
            )
            continue

        image = (metadata or {}).get("image")
        if image:
            candidate.image = image


def hydrate_list_posters(media_type: str, candidates: list[CandidateItem]) -> None:
    """Fill in the missing posters of one page of a See All list.

    Trakt sends no pictures, and a reader waits for this: TMDB's small title
    record is read for several titles at once, not each one's full metadata.
    Board games and music use what is already stored.
    """
    _hydrate_provider_ranked_artwork(
        candidates, allow_remote=False, hydrate_limit=len(candidates)
    )
    _hydrate_trakt_ranked_artwork(
        media_type, candidates, allow_remote=False, hydrate_limit=len(candidates)
    )
    provider_type = _provider_media_type_for_artwork(media_type)
    missing = {
        f"discover_poster_v1_{provider_type}_{candidate.media_id}": candidate
        for candidate in candidates
        if _is_missing_image(candidate) and candidate.source == TMDB_ADAPTER.provider
    }
    if provider_type is None or not missing:
        return

    posters = cache.get_many(list(missing))
    wanted = [key for key in missing if key not in posters]
    if wanted:
        # The key and, with the first read, the proxy setting come from the
        # database: both here, so the workers only wait on TMDB.
        params = tmdb_base_params()

        def read(key):
            return TMDB_ADAPTER.poster(provider_type, missing[key].media_id, params)

        fetched = {wanted[0]: read(wanted[0])}
        with ThreadPoolExecutor(max_workers=POSTER_WORKERS) as pool:
            reads = {key: pool.submit(copy_context().run, read, key) for key in wanted[1:]}
            fetched.update({key: future.result() for key, future in reads.items()})
        # None is a failed read, asked again next time; "" is no poster.
        fetched = {key: poster for key, poster in fetched.items() if poster is not None}
        cache.set_many(fetched, POSTER_TTL_SECONDS)
        posters.update(fetched)
    for key, poster in posters.items():
        if poster:
            missing[key].image = poster


def hydrate_visible_row_artwork(
    row: RowResult,
    *,
    allow_remote: bool = True,
) -> None:
    """Hydrate missing artwork for currently visible row items.

    This is used by the optimistic Discover tab-cache patching path so a
    reserve item promoted into the visible ones can render with poster artwork
    immediately instead of waiting for a later full row rebuild.
    """
    if not row.items:
        return

    if not any(_is_missing_image(item) for item in row.items[:VISIBLE_ITEMS_PER_ROW]):
        return

    effective_media_type = next(
        (
            candidate.media_type
            for candidate in [*row.items, *row.reserve_items]
            if candidate.media_type
        ),
        None,
    )
    if not effective_media_type:
        return

    if effective_media_type in {
        MediaTypes.MOVIE.value,
        MediaTypes.TV.value,
        MediaTypes.ANIME.value,
    } and row.key in {
        "trending_right_now",
        "all_time_greats_unseen",
        "coming_soon",
    }:
        _hydrate_trakt_ranked_artwork(
            effective_media_type,
            row.items,
            allow_remote=allow_remote,
        )
        return

    if row.source == "provider" and row.key in PROVIDER_ARTWORK_HYDRATION_ROW_KEYS:
        _hydrate_provider_ranked_artwork(
            row.items,
            allow_remote=allow_remote,
        )
