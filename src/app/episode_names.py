"""Episodes' own names, read from the library.

The calendar stores every episode of a tracked show. Before 2026-12 it stored
the show's title on each one, and the real name came only with a watch, so a
Home card's next episode usually had none. Home reads local data only: a name
the library lacks is fetched in the background and shows on the next visit.
"""

import logging
import re
from collections import defaultdict
from typing import NamedTuple

from django.core.cache import cache
from django.db import transaction
from django.db.models import Q

from app.models import Item, MediaTypes, Sources

logger = logging.getLogger(__name__)

# How long a season waits before its missing names are asked for again.
FETCH_AGAIN_SECONDS = 24 * 60 * 60
FETCH_SOURCES = frozenset({Sources.TMDB.value, Sources.TVDB.value})
TITLE_FIELDS = ("title", "original_title", "localized_title")
# The providers' stand-in for an episode without a name yet, in the languages
# they write as "word number". "Chapter 5" or "Day 5" is a real name.
_STAND_IN = re.compile(
    r"(episode|épisode|episodio|episódio|folge|aflevering|avsnitt|afsnit|"
    r"odcinek|epizoda|jakso|эпизод|серия)\s*#?\s*\d+",
    re.IGNORECASE,
)


class EpisodeKey(NamedTuple):
    """An episode's coordinates, as Items store them."""

    media_id: str
    source: str
    season_number: int
    episode_number: int


def own_name(title, show_titles) -> str | None:
    """Return an episode's own name; None for its show's title or "Episode 5"."""
    title = (title or "").strip()
    if not title or title in show_titles or _STAND_IN.fullmatch(title):
        return None
    return title


def name_episode(episode_item, payload, show_titles) -> bool:
    """Put the provider's name on an episode that has none; True when it changed.

    ``payload`` is the episode in its season's metadata. A name the episode
    already has stays, whatever language it is in.
    """
    if own_name(episode_item.title, show_titles):
        return False
    fields = Item.title_fields_from_episode_metadata(payload)
    if not own_name(fields["title"], show_titles):
        return False
    for field in TITLE_FIELDS:
        setattr(episode_item, field, fields[field])
    return True


def names_for(wanted: dict[EpisodeKey, set[str]]) -> dict[EpisodeKey, str]:
    """Return the known names of ``wanted`` episodes (key to its show's titles).

    One query and no provider call. Seasons with a missing name are fetched in
    the background, at most once a day each.
    """
    if not wanted:
        return {}
    query = Q()
    for key in wanted:
        query |= Q(**key._asdict())
    names = {}
    for *coordinates, title in Item.objects.filter(
        query, media_type=MediaTypes.EPISODE.value
    ).values_list(*EpisodeKey._fields, "title"):
        key = EpisodeKey(*coordinates)
        name = own_name(title, wanted.get(key, ()))
        if name:
            names[key] = name
    _fetch_later({key[:3] for key in wanted if key not in names})
    return names


def _fetch_later(seasons: set[tuple[str, str, int]]) -> None:
    """Queue one background fetch for seasons not asked for in the last day."""
    locks = {
        f"episode_names_queued_{source}_{media_id}_{season_number}": (
            media_id,
            source,
            season_number,
        )
        for media_id, source, season_number in seasons
        if source in FETCH_SOURCES
    }
    if not locks:
        return
    asked = cache.get_many(list(locks))
    due = {lock: season for lock, season in locks.items() if lock not in asked}
    if not due:
        return

    def enqueue():
        from app.tasks import fill_episode_names

        cache.set_many(dict.fromkeys(due, True), FETCH_AGAIN_SECONDS)
        try:
            fill_episode_names.delay([list(season) for season in sorted(due.values())])
        except Exception:  # deliberate best-effort; the cards show the number
            cache.delete_many(list(due))

    transaction.on_commit(enqueue)


def fill(seasons) -> int:
    """Fetch ``seasons`` ([media_id, source, season_number]) and store their names."""
    from app.providers import services

    by_show = defaultdict(list)
    for media_id, source, season_number in seasons:
        by_show[(media_id, source)].append(season_number)
    named = 0
    for (media_id, source), numbers in by_show.items():
        try:
            metadata = services.get_media_metadata(
                "tv_with_seasons", media_id, source, numbers
            )
        except services.ProviderAPIError:
            logger.warning("Episode names not fetched media_id=%s", media_id)
            continue
        show_titles = set(
            Item.objects.filter(
                media_id=media_id,
                source=source,
                media_type__in=(MediaTypes.TV.value, MediaTypes.SEASON.value),
            ).values_list("title", flat=True)
        )
        payloads = {
            (number, episode.get("episode_number")): episode
            for number in numbers
            for episode in (metadata.get(f"season/{number}") or {}).get("episodes")
            or []
        }
        changed = [
            item
            for item in Item.objects.filter(
                media_id=media_id,
                source=source,
                media_type=MediaTypes.EPISODE.value,
                season_number__in=numbers,
            )
            if (payload := payloads.get((item.season_number, item.episode_number)))
            and name_episode(item, payload, show_titles)
        ]
        Item.objects.bulk_update(changed, TITLE_FIELDS, batch_size=100)
        named += len(changed)
    return named
