"""Optional "Watch on" services and direct links from Streaming Availability.

Movie of the Night's Streaming Availability API (a free key, 1,000 requests a
month) gives each service's link to a title's page, with prices, quality and
when it leaves. TMDB's providers (JustWatch's data) come without links, so the
detail page's "Watch on" tiles open a service's search instead. With a key set
in Settings > Metadata (or ``STREAMING_AVAILABILITY_API_KEY``), the detail
page's sections ask for the title once per country and keep the answer for 7
days: TMDB's tiles get the title's link, and services only the API knows are
added. The first paint reads only that cache; a tile without an answer yet goes
through Floppy's watch-link redirect. Anything the API cannot answer falls back
to the search link. Attribution, as the terms ask, is on the "Watch on" row.
"""

import logging
import re
from datetime import UTC, datetime
from urllib.parse import quote

import requests
from django.core.cache import cache

from app.models import MediaTypes
from app.providers import credentials

logger = logging.getLogger(__name__)

BASE_URL = "https://api.movieofthenight.com/v4"
ATTRIBUTION_URL = "https://www.movieofthenight.com/about/api"
CACHE_TTL = 60 * 60 * 24 * 7
# A failed lookup (an outage, a used-up quota) is retried after an hour.
ERROR_TTL = 60 * 60
# A tile's click waits on this lookup, so it gives up quickly.
TIMEOUT = 6

# TMDB provider names (normalised) that differ from the API's service ids.
_ALIASES = {
    "amazonprimevideo": "prime",
    "amazonprimevideowithads": "prime",
    "amazonvideo": "prime",
    "primevideo": "prime",
    "appletv": "apple",
    "appletvplus": "apple",
    "appletvstore": "apple",
    "disneyplus": "disney",
    "hbomax": "hbo",
    "max": "hbo",
    "netflixbasicwithads": "netflix",
    "netflixstandardwithads": "netflix",
    "nowtv": "now",
    "paramountplus": "paramount",
}
RENT_BUY = ("rent", "buy")


# TMDB gives one link per title (its JustWatch page), not one per service: a
# known service opens its own search for the title, any other the TMDB page.
_WATCH_SEARCH = (
    (("netflix",), "https://www.netflix.com/search?q={}"),
    (
        ("amazon prime video", "amazon video"),
        "https://www.primevideo.com/search?phrase={}",
    ),
    (("disney",), "https://www.disneyplus.com/search?q={}"),
    (("apple tv",), "https://tv.apple.com/search?term={}"),
    (("google play",), "https://play.google.com/store/search?c=movies&q={}"),
    (("youtube",), "https://www.youtube.com/results?search_query={}"),
    (("crunchyroll",), "https://www.crunchyroll.com/search?q={}"),
)


def search_link(provider_name, title, fallback) -> str | None:
    """Return where a "Watch on" chip goes: the service's search, else TMDB's page."""
    name = (provider_name or "").strip().lower()
    for prefixes, url in _WATCH_SEARCH:
        if title and name.startswith(prefixes):
            return url.format(quote(title))
    return fallback


def enabled(user=None) -> bool:
    """Return whether a Streaming Availability key is configured."""
    return credentials.is_configured("streaming_availability", user)


def _normalise(name) -> str:
    """Return a service name as lowercase letters and digits ("+" as "plus")."""
    return re.sub(r"[^a-z0-9]", "", str(name or "").lower().replace("+", "plus"))


def _service_id(provider_name) -> str:
    """Return the API's service id for a TMDB provider name, as best known."""
    name = _normalise(provider_name)
    return _ALIASES.get(name, name)


def _cache_key(media_type, tmdb_id, country) -> str:
    return f"streaming_availability_v2_{media_type}_{tmdb_id}_{country.lower()}"


# Cached for a failed lookup, so a retry waits ERROR_TTL and the failure is
# not mistaken for a title the API has no services for.
_FAILED = "failed"

_QUALITY = {"sd": "SD", "hd": "HD", "qhd": "1440p", "uhd": "4K"}


def _image(entry) -> str:
    """Return a service's or add-on's logo for a dark background."""
    image = ((entry or {}).get("imageSet") or {}).get("darkThemeImage") or ""
    return image if str(image).startswith("https://") else ""


def _leaving(option) -> str:
    """Return when a subscription option leaves, as an ISO date, if soon."""
    expires = option.get("expiresOn")
    if not option.get("expiresSoon") or not isinstance(expires, int):
        return ""
    return datetime.fromtimestamp(expires, tz=UTC).date().isoformat()


def _option(option) -> dict:
    """Return the fields Floppy keeps of one streaming option."""
    service = option.get("service") or {}
    addon = option.get("addon") or {}
    return {
        "service": str(service.get("id") or "").lower(),
        "name": _normalise(service.get("name")),
        "label": str(service.get("name") or ""),
        "addon": _normalise(addon.get("name")),
        "addon_label": str(addon.get("name") or ""),
        "image": _image(addon) or _image(service),
        "type": str(option.get("type") or ""),
        "link": option.get("link") or "",
        "quality": _QUALITY.get(str(option.get("quality") or ""), ""),
        "price": str((option.get("price") or {}).get("formatted") or ""),
        "leaving": _leaving(option),
    }


def _options(media_type, tmdb_id, country, *, allow_network=True) -> list[dict] | None:
    """Return the title's streaming options in ``country``, or None if unknown.

    Without ``allow_network`` only a cached answer counts (the detail page's
    first paint must not wait on the API).
    """
    key = _cache_key(media_type, tmdb_id, country)
    cached = cache.get(key)
    if cached == _FAILED:
        return None
    if cached is not None:
        return cached
    if not allow_network:
        return None
    kind = "movie" if media_type == MediaTypes.MOVIE.value else "tv"
    try:
        response = requests.get(
            f"{BASE_URL}/shows/{kind}/{tmdb_id}",
            params={"country": country.lower(), "series_granularity": "show"},
            headers={"X-API-Key": credentials.get("streaming_availability", "api_key")},
            timeout=TIMEOUT,
        )
    except requests.exceptions.RequestException:
        logger.info("streaming_availability_lookup_failed key=%s error=network", key)
        cache.set(key, _FAILED, ERROR_TTL)
        return None
    if response.status_code == requests.codes.not_found:
        # The API does not know the title: nothing to link to.
        cache.set(key, [], CACHE_TTL)
        return []
    if not response.ok:
        logger.info(
            "streaming_availability_lookup_failed key=%s status=%s",
            key,
            response.status_code,
        )
        cache.set(key, _FAILED, ERROR_TTL)
        return None
    try:
        payload = response.json()
    except ValueError:
        logger.info("streaming_availability_lookup_failed key=%s error=body", key)
        cache.set(key, _FAILED, ERROR_TTL)
        return None
    options = (payload.get("streamingOptions") or {}).get(country.lower()) or []
    found = [
        _option(option)
        for option in options
        if isinstance(option, dict)
        and str(option.get("link") or "").startswith("https://")
    ]
    cache.set(key, found, CACHE_TTL)
    return found


def offers(media_type, tmdb_id, country, *, allow_network=True) -> list[dict] | None:
    """Return the title's options for the "Watch on" row, or None if unknown.

    None without a key, for another media type, or when the lookup failed:
    the row then stays TMDB's.
    """
    if (
        media_type not in (MediaTypes.MOVIE.value, MediaTypes.TV.value)
        or not tmdb_id
        or not country
        or not enabled()
    ):
        return None
    return _options(media_type, tmdb_id, country, allow_network=allow_network)


# TMDB names an add-on channel after the channel and its host service.
_CHANNEL_HOSTS = {"amazonchannel": "prime", "appletvchannel": "apple"}


def matches(option, provider_name) -> bool:
    """Return whether an option belongs to a TMDB provider.

    "Paramount+ Amazon Channel" is Prime Video's Paramount+ add-on, never
    Prime Video itself; any other name matches the service's own options.
    """
    name = _normalise(provider_name)
    for suffix, host in _CHANNEL_HOSTS.items():
        if name.endswith(suffix):
            return bool(
                option["addon"]
                and name.startswith(option["addon"])
                and option["service"] == host
            )
    if option["addon"]:
        return False
    return option["service"] == _service_id(provider_name) or option["name"] == name


def best(options, *, rent_buy=False) -> dict | None:
    """Return the option to link to: rent or buy ones first when ``rent_buy``."""
    if not options:
        return None
    preferred = [
        option for option in options if (option["type"] in RENT_BUY) == rent_buy
    ]
    return (preferred or options)[0]


def direct_link(media_type, tmdb_id, country, provider_name, *, rent_buy=False):
    """Return the title's page on a TMDB provider's service, or None.

    ``rent_buy`` prefers the service's rent or buy option (Apple TV Store,
    Amazon Video) over its subscription one, which can be another page.
    """
    if not provider_name:
        return None
    options = offers(media_type, tmdb_id, country) or []
    option = best(
        [option for option in options if matches(option, provider_name)],
        rent_buy=rent_buy,
    )
    return option["link"] if option else None
