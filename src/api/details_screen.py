"""The web detail page's data (v2 P4-C1): the Django movie and show page, as JSON.

`app.media_details_views.build_media_details_context` is the page's own
builder, and `app.season_details_views.build_season_details_context` the
show page's episode list, so this shows exactly what /details/... shows. The
page renders in two phases and so does this: the shell reads only caches;
the secondary phase fetches what is missing and fills the sections below the
hero. Values come from the template helpers the CineTrack v2 templates use
(`ct/detail_hero.html`, `ct/detail_secondary.html`, `ct/episode_row.html`).

Like the page, a GET can write (metadata it resolves, refreshes it queues),
which is why the route takes the session or the account token only.
"""

from __future__ import annotations

import html
import re
from types import SimpleNamespace
from urllib.parse import parse_qs, quote, urlencode

from django.conf import settings
from django.template.defaultfilters import floatformat
from django.templatetags.static import static
from django.urls import NoReverseMatch, reverse
from django.utils.html import strip_tags
from rest_framework import serializers

from app.models import MediaTypes, Sources, Status
from app.providers import streaming_availability
from app.templatetags import app_tags
from users.appearance import resolved_detail_layouts
from users.templatetags import user_tags

from .home_screen import HomeCardActionsSerializer, HomeCheckTargetSerializer

# The types whose page the web also draws (P4-L1): books, manga, games, comics
# and board games share one set of sections beside the movie and show page.
L1_TYPES = (
    MediaTypes.MANGA.value,
    MediaTypes.GAME.value,
    MediaTypes.BOOK.value,
    MediaTypes.COMIC.value,
    MediaTypes.BOARDGAME.value,
)
# Anime joins in P4-L3a: grouped anime (TMDB, TVDB) reads like a show, flat MAL
# anime lists its mapped episodes read-only.
DETAIL_SCREEN_TYPES = (
    MediaTypes.MOVIE.value,
    MediaTypes.TV.value,
    MediaTypes.ANIME.value,
    *L1_TYPES,
)
_SERIES_TYPES = (MediaTypes.TV.value, MediaTypes.ANIME.value)
DETAIL_PARTS = ("shell", "secondary", "season")

# The v2 sections in the order ct/detail_secondary.html renders them, with
# the layout zone each one's `detail_section_attrs` names. The v2 sections are
# a block, not a flex box, so the layout's order does not move them: a
# section the user's layout leaves out is hidden.
_SECTIONS = (
    ("episodes", "content"),
    ("history", "sidebar"),
    ("cast", "content"),
    ("related", "content"),
    ("recommendations", "content"),
    ("details", "sidebar"),
    ("collection", "sidebar"),
)
# The extended order for the L1 types (the layout family still filters it).
_SECTIONS_L1 = (
    ("episodes", "content"),
    ("history", "sidebar"),
    ("cast", "content"),
    ("related", "content"),
    ("recommendations", "content"),
    ("game_lengths", "content"),
    ("details", "sidebar"),
    ("genres", "sidebar"),
    ("studios", "sidebar"),
    ("collection", "sidebar"),
)
# Information grid keys the template leaves out.
_INFO_SKIPPED = {"themes", "format", "last_air_date", "seasons", "episodes"}
_INFO_SKIPPED_L1 = _INFO_SKIPPED - {"format"}


def _text(value) -> str:
    return "" if value is None else str(value)


# A Markdown link, whose text may hold escaped brackets (Open Library).
_MARKDOWN_LINK = re.compile(r"\[((?:\\.|[^\[\]\\])+)\]\(https?://[^)\s]*\)")


def plain_text(value) -> str:
    """Return a provider's description as plain text, its paragraphs kept.

    Providers send HTML, entities (BoardGameGeek) or Markdown (Open Library).
    Tags go before entities are read, so an escaped `<` stays text.
    """
    text = _text(value).replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?i)</p\s*>", "\n\n", text)
    text = html.unescape(strip_tags(text)).replace("\xa0", " ")
    text = _MARKDOWN_LINK.sub(r"\1", text)
    text = re.sub(r"\*\*(\S(?:.*?\S)?)\*\*", r"\1", text)
    text = re.sub(r"\\([\[\]()*_])", r"\1", text)
    # A Markdown rule on its own, or left inline by a provider's clean-up.
    text = re.sub(r"(?:^|\s)-{3,}(?=\s|$)", "\n\n", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n[ \t]+", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def date_span(subtitle, user) -> str:
    """Return an activity subtitle's dates (detail_activity_subtitle.html)."""
    subtitle = subtitle or {}
    start, end = subtitle.get("date_start"), subtitle.get("date_end")
    first = _text(user_tags.user_date_format(start, user)) if start else ""
    last = _text(user_tags.user_date_format(end, user)) if end else ""
    if first and last and first != last and not subtitle.get("collapse_same_day"):
        return f"{first} - {last}"
    return first or last


def share_text(part, total) -> str:
    """Return "3/10 • 30%", as the Collection section counts."""
    part, total = part or 0, total or 0
    return f"{part}/{total} • {round(part * 100 / total)}%" if total else f"{part}/{total}"


def _image(value, size: str) -> str:
    return app_tags.image_url(app_tags.tmdb_size(value or settings.IMG_NONE, size))


def _backdrop(media, *, allow_network: bool) -> str | None:
    """Return the hero backdrop: fanart.tv's background, else the provider's.

    None while fanart.tv has not been asked yet: the page keeps the first
    backdrop it gets, so the provider's would stay in fanart.tv's place. The
    sections ask, and bring one or the other.
    """
    fanart = app_tags.ct_fanart(media, allow_network=allow_network)
    if fanart is None:
        return None
    return fanart.get("background") or app_tags.ct_detail_backdrop(
        media, allow_network=allow_network
    )


def _fanart(media, *, allow_network: bool) -> dict:
    """Return fanart.tv's poster and title logo (ct/detail_fanart.html), or None each."""
    fanart = app_tags.ct_fanart(media, allow_network=allow_network) or {}
    return {
        "fanart_poster": app_tags.image_url(fanart["poster"]) if fanart.get("poster") else None,
        "logo": app_tags.image_url(fanart["logo"]) if fanart.get("logo") else None,
    }


def _links(context) -> list[dict]:
    """Return the links popover's sections (detail_action_buttons.html)."""
    return [
        {
            "title": _text(section.get("title")),
            "links": [
                {
                    "label": _text(entry.get("label")),
                    "url": _text(entry.get("url")),
                    "logo": app_tags.image_url(entry["logo_src"]) if entry.get("logo_src") else None,
                    "fallback": _text(entry.get("fallback_text"))[:4],
                }
                for entry in section.get("entries") or []
                if entry.get("url")
            ],
        }
        for section in context.get("detail_link_sections") or []
    ]


def _watch_url(provider_name, title, fallback) -> str | None:
    """Return where a "Watch on" chip goes: the service's search, else TMDB's page."""
    return streaming_availability.search_link(provider_name, title, fallback)


def _direct_route(request, media):
    """Return a chip's route through the watch-link redirect, or None.

    Only for a signed-in user with a Streaming Availability key, on a TMDB
    movie or show: the redirect asks for the title's page on the service when
    the chip is clicked, else it opens the search link.
    """
    if not _streaming_title(request, media):
        return None
    base = reverse(
        "watch_link",
        kwargs={"media_type": media["media_type"], "media_id": media["media_id"]},
    )

    def route(name, title, rent_buy):
        query = {"service": name, "title": title}
        if rent_buy:
            query["offer"] = "buy"
        return f"{base}?{urlencode(query)}"

    return route


def _streaming_title(request, media) -> bool:
    """Return whether Streaming Availability can answer for this page."""
    user = getattr(request, "user", None)
    return bool(
        getattr(user, "is_authenticated", False)
        and isinstance(media, dict)
        and media.get("source") == Sources.TMDB.value
        and media.get("media_type") in (MediaTypes.MOVIE.value, MediaTypes.TV.value)
        and media.get("media_id")
        and streaming_availability.enabled(user)
    )


def _streaming_offers(request, context, *, allow_network) -> list[dict] | None:
    """Return the title's Streaming Availability options, or None if unknown.

    The shell passes ``allow_network=False``: its first paint only reads what
    the sections request cached.
    """
    media = context.get("media")
    region = context.get("watch_on_region")
    if not region or not _streaming_title(request, media):
        return None
    return streaming_availability.offers(
        media["media_type"], media["media_id"], region, allow_network=allow_network
    )


def _watch_on_for(request, context, *, allow_network) -> dict | None:
    """Return the page's "Watch on" row, merged with Streaming Availability's."""
    media = context["media"]
    return _watch_on(
        context.get("watch_on"),
        media.get("title"),
        _direct_route(request, media),
        _streaming_offers(request, context, allow_network=allow_network),
    )


def _rent_buy(offers) -> str:
    if "rent" in offers and "buy" in offers:
        return "Rent · Buy"
    return "Rent" if "rent" in offers else "Buy"


def _offer_details(options, *, rent_buy) -> dict:
    """Return a chip's price, best quality and leaving date from its options."""
    prices = []
    if rent_buy:
        for kind in ("rent", "buy"):
            price = next(
                (o["price"] for o in options if o["type"] == kind and o.get("price")),
                "",
            )
            if price:
                prices.append(f"{kind.capitalize()} {price}")
    ranks = ("SD", "HD", "1440p", "4K")
    qualities = [o["quality"] for o in options if o.get("quality") in ranks]
    leaving = sorted(o["leaving"] for o in options if o.get("leaving"))
    return {
        "price": " · ".join(prices) or None,
        "quality": max(qualities, key=ranks.index) if qualities else None,
        "leaving": leaving[0] if leaving else None,
    }


def _streaming_only_chips(options, *, rent_buy, taken) -> list[dict]:
    """Return chips for services only Streaming Availability lists."""
    groups: dict[tuple, list[dict]] = {}
    for option in options:
        if (option["type"] in streaming_availability.RENT_BUY) != rent_buy:
            continue
        key = (option["service"], option["addon"])
        groups.setdefault(key, []).append(option)
    chips = []
    for group in groups.values():
        first = group[0]
        name = (
            f"{first['addon_label']} {first['label']} Channel"
            if first["addon"]
            else first["label"]
        )
        if not name or name in taken:
            continue
        taken.add(name)
        types = {option["type"] for option in group}
        if rent_buy:
            offer = _rent_buy(types)
        else:
            offer = "Subscription" if types - {"free"} else "Free"
        chips.append(
            {
                "name": name,
                "image": first["image"] or None,
                "offer": offer,
                "url": streaming_availability.best(group, rent_buy=rent_buy)["link"],
                **_offer_details(group, rent_buy=rent_buy),
            }
        )
    return chips


def _watch_on(watch_on, title=None, direct=None, offers=None) -> dict | None:
    """Return the "Watch on" chips: subscriptions, then rent or buy, and the link.

    ``offers`` (Streaming Availability's options, when known) gives each chip
    the title's link, price and quality, and adds services TMDB does not list.
    Without them, ``direct`` (from `_direct_route`) sends each chip through the
    watch-link redirect for the title's own page on the service.
    """
    if not watch_on:
        return None
    link = watch_on.get("link") or None
    used = set()
    empty = {"price": None, "quality": None, "leaving": None}

    def chip(provider, offer):
        name = _text(provider.get("provider_name"))
        rent_buy = offer not in ("Subscription", "Free")
        matched = [o for o in offers or [] if streaming_availability.matches(o, name)]
        own = [
            o for o in matched if (o["type"] in streaming_availability.RENT_BUY) == rent_buy
        ]
        if matched:
            used.update(id(o) for o in own or matched)
            url = streaming_availability.best(own or matched, rent_buy=rent_buy)["link"]
            details = _offer_details(own or matched, rent_buy=rent_buy)
        else:
            url = (
                direct(name, _text(title), rent_buy)
                if direct and name and offers is None
                else _watch_url(provider.get("provider_name"), _text(title), link)
            )
            details = empty
        return {
            "name": name,
            "image": app_tags.image_url(provider.get("image")),
            "offer": offer,
            "url": url,
            **details,
        }

    subscription = [
        chip(p, "Subscription" if "flatrate" in (p.get("offers") or []) else "Free")
        for p in watch_on.get("subscription") or []
    ]
    rent_buy = [
        chip(p, _rent_buy(p.get("offers") or [])) for p in watch_on.get("rent_buy") or []
    ]
    listed_by = "tmdb"
    if offers:
        rest = [o for o in offers if id(o) not in used]
        taken = {c["name"] for c in subscription + rent_buy}
        subscription += _streaming_only_chips(rest, rent_buy=False, taken=taken)
        rent_buy += _streaming_only_chips(rest, rent_buy=True, taken=taken)
        listed_by = "streaming_availability"
    return {
        "subscription": subscription,
        "rent_buy": rent_buy,
        "link": link,
        "listed_by": listed_by,
    }


# The score chips' logos (detail_score_chips.html); a provider without one
# shows its short name.
_PROVIDER_LOGOS = {
    Sources.TMDB.value: "img/tmdb-logo.png",
    Sources.MAL.value: "img/myanimelist-logo.svg",
    Sources.IGDB.value: "img/igdb-logo.png",
}
_SCORE_LOGOS = {
    "trakt_score": "img/trakt-logo.svg",
    "imdb_score": "img/imdb-logo.png",
    "mal_score": "img/myanimelist-logo.svg",
}


def _scores(context) -> list[dict]:
    """Return the score chips' values (detail_score_chips.html), without graphs."""
    media = context["media"]
    scores = []
    if media.get("score_count") is not None and media.get("score") is not None:
        provider = context.get("display_provider")
        logo = _PROVIDER_LOGOS.get(provider)
        scores.append(
            {
                "key": "provider",
                "label": _text(app_tags.source_readable(provider)),
                "short": _text(provider).upper()[:4],
                "logo": static(logo) if logo else None,
                "rating": _text(media.get("score")),
                "count": media.get("score_count"),
            }
        )
    for key, label in (
        ("trakt_score", "Trakt"),
        ("imdb_score", "IMDb"),
        ("mal_score", "MAL"),
    ):
        score = context.get(key)
        if score and score.get("rating") is not None:
            scores.append(
                {
                    "key": key.removesuffix("_score"),
                    "label": label,
                    "short": label,
                    "logo": static(_SCORE_LOGOS[key]),
                    "rating": _text(score.get("rating")),
                    "count": score.get("rating_count"),
                }
            )
    return scores


def _can_check(source) -> bool:
    """Whether the episode ensure endpoint takes this source (tmdb, manual)."""
    from .helpers import check_source_type

    return check_source_type(MediaTypes.TV.value, source)


def _library_type(media_type, item):
    """Return the bucket a check lands in: an anime page's own, else the row's Item's."""
    if media_type == MediaTypes.ANIME.value:
        return MediaTypes.ANIME.value
    return getattr(item, "library_media_type", None)


def _check_target(target, media_type=MediaTypes.TV.value) -> dict | None:
    if not target or not _can_check(target["source"]):
        return None
    return {
        "source": target["source"],
        "media_id": str(target["media_id"]),
        "season_number": target["season_number"],
        "episode_number": target["episode_number"],
        "library_media_type": MediaTypes.ANIME.value
        if media_type == MediaTypes.ANIME.value
        else target.get("library_media_type"),
    }


def _tracking(request, context) -> dict | None:
    """Return the hero's tracking actions (detail_track_action.html and its more row).

    The quick status menu posts `status` to `status_url` with `status_fields`
    (an entry's own media_status, which changes only the status; media_save
    adds an untracked title). The rating posts `score` to `score_url`. None
    on a public view or signed out.
    """
    user = request.user
    if context.get("public_view") or not user.is_authenticated:
        return None
    media = context["media"]
    media_type = context["media_type"]
    current = context.get("current_instance")
    if current is not None:
        status_url = reverse("media_status")
        status_fields = {
            "media_type": current.item.media_type,
            "instance_id": str(current.id),
        }
        score_url = (
            reverse("update_media_score", args=[media_type, current.id])
            + "?"
            + urlencode(
                {"media_id": media.get("media_id"), "source": media.get("source")}
            )
        )
    else:
        status_url = reverse("media_save")
        status_fields = {
            "media_id": str(media.get("media_id")),
            "source": _text(media.get("source")),
            "media_type": _text(media.get("media_type") or media_type),
        }
        if media.get("season_number") is not None:
            status_fields["season_number"] = str(media["season_number"])
        if media.get("library_media_type"):
            status_fields["library_media_type"] = _text(media["library_media_type"])
        score_url = None
    score = (
        app_tags.score_display(current.score, user) if current is not None else None
    )
    anime = MediaTypes.ANIME.value in (media_type, context.get("parent_media_type"))
    return {
        "status": getattr(current, "status", None) or None,
        "status_url": status_url,
        "status_fields": status_fields,
        "statuses": status_choices(),
        "score": float(score) if score is not None else None,
        "score_url": score_url,
        "scale_max": app_tags.rating_scale_max(user),
        "lists_url": str(app_tags.media_view_url("lists_modal", media) or ""),
        "tags_url": str(app_tags.media_view_url("tags_modal", media) or ""),
        "sync_url": str(app_tags.media_view_url("sync_metadata", media) or ""),
        "sync_fields": {"library_media_type": "anime" if anime else ""},
        "collection": media_type != MediaTypes.PODCAST.value,
        "history_url": "",
        "delete_plays": None,
    }


def status_choices() -> list[dict]:
    """Return the quick status menu's choices."""
    return [
        {"value": value, "label": _text(app_tags.media_status_readable(value))}
        for value, _label in Status.choices
    ]


def _action(context) -> dict | None:
    """Return the hero's filled button (ct/detail_hero.html)."""
    if context.get("public_view"):
        return None
    media_type = context["media_type"]
    if media_type not in (MediaTypes.MOVIE.value, *_SERIES_TYPES):
        return None
    current = context.get("current_instance")
    status = getattr(current, "status", None)
    if media_type == MediaTypes.MOVIE.value:
        if status == Status.COMPLETED.value:
            return {"kind": "watched", "episode": None}
        if current is None or status == Status.PLANNING.value:
            return {"kind": "mark", "episode": None}
        return None
    if not _can_check(context["media"].get("source")):
        # The ensure endpoint takes tmdb and manual only (flat MAL anime and
        # TVDB shows are read-only here): no mark-next, the Track button stays.
        return (
            {"kind": "completed", "episode": None}
            if status == Status.COMPLETED.value
            else None
        )
    target = app_tags.ct_detail_next_episode(context["media"], current)
    if target:
        return {"kind": "episode", "episode": _check_target(target, media_type)}
    # No named next episode: the page takes the first unwatched aired
    # episode of the season on screen, or stays green when completed.
    return {
        "kind": "completed" if status == Status.COMPLETED.value else "episode",
        "episode": None,
    }


def _meta(context) -> dict:
    media = context["media"]
    media_type = context["media_type"]
    details = media.get("details") or {}
    year = app_tags.release_year(details) or app_tags.release_year(media) or None
    percent = None
    if media_type in _SERIES_TYPES and not context.get("public_view"):
        progress = app_tags.ct_series_progress(media, context.get("current_instance"))
        percent = (progress or {}).get("percent") or None
    progress_text = None
    dates = None
    if media_type in L1_TYPES and not context.get("public_view"):
        subtitle = context.get("activity_subtitle") or {}
        progress_text = _text(subtitle.get("primary_text")) or None
        dates = date_span(subtitle, context.get("user")) or None
    sessions_query = None
    if (
        media_type in (*L1_TYPES, *_SERIES_TYPES)
        and not context.get("public_view")
        and context.get("activity_subtitle")
    ):
        sessions_query = urlencode(
            {
                "media_type": media_type,
                "media_id": str(media.get("media_id")),
                "source": str(media.get("source")),
                **(
                    {"logging_style": "sessions"}
                    if media_type in (MediaTypes.GAME.value, MediaTypes.BOARDGAME.value)
                    else {}
                ),
            }
        )
    series = None
    if media_type == MediaTypes.BOOK.value and media.get("series_name"):
        series = _text(media["series_name"])
        if media.get("series_position"):
            series += f" #{floatformat(media['series_position'], '-2')}"
    return {
        "type_label": _text(app_tags.media_type_readable(media_type)),
        "genres": [_text(genre) for genre in (media.get("genres") or [])[:2]],
        "year": _text(year) or None,
        "runtime": _text(details.get("runtime")) or None
        if media_type == MediaTypes.MOVIE.value
        else None,
        "certification": _text(details.get("certification")) or None
        if media_type == MediaTypes.MOVIE.value
        else None,
        "seasons": details.get("seasons") if media_type in _SERIES_TYPES else None,
        "percent": percent,
        "progress": progress_text,
        "dates": dates,
        "series": series,
        "sessions_query": sessions_query,
    }


def build_detail_shell(request, context) -> dict:
    """Return the hero: what the page's shell phase paints first, from caches."""
    media = context["media"]
    user = request.user
    current = context.get("current_instance")
    title = app_tags.display_title(media, user)
    return {
        "media_type": context["media_type"],
        "source": media.get("source"),
        "media_id": str(media.get("media_id")),
        "title": _text(title),
        "page_url": app_tags.media_url(media),
        "poster": _image(media.get("image"), "w500"),
        "poster_srcset": app_tags.tmdb_srcset(media.get("image"), "w342,w500,w780")
        or "",
        "backdrop": _backdrop(media, allow_network=False),
        **_fanart(media, allow_network=False),
        "art_pending": app_tags.ct_fanart(media, allow_network=False) is None,
        "links": _links(context),
        "meta": _meta(context),
        "scores": _scores(context),
        "my_score": getattr(current, "score", None) if current is not None else None,
        "status": getattr(current, "status", None) or None,
        "action": _action(context),
        "tracking": _tracking(request, context),
        "synopsis": plain_text(media.get("synopsis")),
        "watch_on": _watch_on_for(request, context, allow_network=False),
        "track_time": settings.TRACK_TIME,
        "public": bool(context.get("public_view")),
        # Beside the title on the Django page (detail_title_block.html): a
        # tracked show's episode ordering settings.
        "episode_ordering_url": reverse("episode_ordering_settings", args=[current.pk])
        if context["media_type"] == MediaTypes.TV.value
        and current is not None
        and not context.get("public_view")
        else "",
        # The page's Fix match button (detail_action_buttons.html), for a movie
        # or show the user tracks (the page 404s for anything else).
        "fix_match_url": reverse("match_fix", args=[context["match_item"].pk])
        if context["media_type"] in (MediaTypes.MOVIE.value, MediaTypes.TV.value)
        and context.get("match_item") is not None
        and current is not None
        and not context.get("public_view")
        else "",
        "graphs": [
            kind
            for kind, key in _GRAPH_KEYS
            if context.get(f"{key}_series_graph_data")
        ],
    }


# The ratings graph kinds and their context keys (detail_score_chips.html).
_GRAPH_KEYS = (("provider", "provider"), ("trakt", "trakt"), ("imdb", "imdb"))


def _graph(data) -> dict | None:
    """Return one ratings heatmap (series_graph_tooltip.html), or None."""
    if not data:
        return None
    return {
        "title": _text(data.get("title")),
        "row_label": _text(data.get("row_label")) or "E",
        "seasons": [
            {
                "label": _text(season.get("label")),
                "episodes": len(season.get("episodes") or []),
            }
            for season in data.get("seasons") or []
        ],
        "rows": [
            {
                "episode": row.get("ep"),
                "cells": [
                    {
                        "score": float(cell["score"])
                        if cell.get("score") is not None
                        else None,
                        "votes": cell.get("votes"),
                        "color": cell.get("color") or None,
                    }
                    for cell in row.get("cells") or []
                ],
            }
            for row in data.get("episode_rows") or []
        ],
        "legend": [
            {"label": _text(item.get("label")), "color": _text(item.get("color"))}
            for item in data.get("legend") or []
        ],
    }


def build_detail_graphs(context) -> dict:
    """Return the page's ratings graphs, from what is stored (no Trakt polling)."""
    return {
        kind: _graph(context.get(f"{key}_series_graph_data"))
        for kind, key in _GRAPH_KEYS
    }


def _card_actions(item, media, user) -> dict | None:
    """Return a poster card's status menu and custom lists, as Home's cards have.

    None on a public view, and for a card that names no title to act on.
    """
    media_id, source, media_type = (
        app_tags._ct_value(item, key) for key in ("media_id", "source", "media_type")
    )
    if not user.is_authenticated or not (media_id and source and media_type):
        return None
    if media is not None:
        status_url = reverse("media_status")
        fields = {"media_type": media.item.media_type, "instance_id": str(media.id)}
    else:
        status_url = reverse("media_save")
        fields = {
            "media_id": str(media_id),
            "source": str(source),
            "media_type": str(media_type),
        }
    return {
        "status": getattr(media, "status", None) or None,
        "status_url": status_url,
        "status_fields": fields,
        "lists_url": str(app_tags.media_view_url("lists_modal", item) or ""),
    }


def _card(entry, user, *, public=False) -> dict:
    """Return a related list's or More Like This's poster card (ct/poster_card.html)."""
    item = entry.get("item") if isinstance(entry, dict) and "item" in entry else entry
    media = entry.get("media") if isinstance(entry, dict) else None
    image = getattr(media, "card_image_override", None) or app_tags.ct_poster(item)
    image = image or settings.IMG_NONE
    released = app_tags._ct_value(item, "release_datetime")
    status = getattr(media, "aggregated_status", None) or getattr(media, "status", None)
    return {
        "media_type": app_tags._ct_value(item, "media_type"),
        "title": _text(app_tags.display_title(item, user)),
        "url": app_tags.media_url(item),
        "poster": _image(image, "w342"),
        "poster_srcset": app_tags.tmdb_srcset(image) or "",
        "subtitle": released.strftime("%Y") if released else "",
        "status": status or None,
        "actions": None if public else _card_actions(item, media, user),
    }


def _person(person, media, character_images=None) -> dict:
    """Return a person card (ct/person_card.html); crew cards show the job as role."""
    url = None
    if person.get("person_id") and person.get("name"):
        try:
            url = reverse(
                "person_detail",
                kwargs={
                    "source": media.get("source"),
                    "person_id": person["person_id"],
                    "name": app_tags.slug(person["name"]),
                },
            )
        except NoReverseMatch:
            url = None
    image = person.get("image")
    character = app_tags.ct_character_image(character_images, person)
    return {
        "name": _text(person.get("name")) or "Unknown",
        "role": _text(person.get("role")),
        "image": app_tags.image_url(image)
        if image and image != settings.IMG_NONE
        else None,
        "character_image": app_tags.image_url(character) if character else None,
        "url": url,
    }


def _crew_person(person, media) -> dict:
    """Return a crew card with its department, for the full cast panel."""
    return {**_person(person, media), "department": _text(person.get("department"))}


def _people_more(context) -> bool:
    """Whether the full cast or crew is longer than the rows show."""
    shown_cast = (context.get("cast_row") or {}).get("items") or []
    shown_crew = (context.get("crew_row") or {}).get("items") or []
    return len(context.get("detail_cast_all") or []) > len(shown_cast) or len(
        context.get("detail_crew_all") or []
    ) > len(shown_crew)


def build_detail_people(request, context) -> dict:
    """Return the title's full cast and crew (the rows show the first 20 each)."""
    media = context["media"]
    cast = context.get("detail_cast_all") or []
    character_images = (
        app_tags.ct_character_images({"request": request}, media) if cast else {}
    )
    return {
        "cast": [_person(person, media, character_images) for person in cast],
        "crew": [
            _crew_person(person, media)
            for person in context.get("detail_crew_all") or []
        ],
    }


def _plays(context, user) -> list[dict]:
    """Your Plays (movies): every entry that is not a plan, newest first."""
    plays = []
    for play in app_tags.ct_plays(context.get("user_medias")):
        if play.end_date:
            when = _text(app_tags.datetime_format(play.end_date, user))
        elif play.start_date:
            when = f"Started {app_tags.datetime_format(play.start_date, user)}"
        else:
            when = "No date"
        done = play.status == Status.COMPLETED.value
        plays.append(
            {
                "id": play.id,
                "status": play.status,
                "label": "Watched"
                if done
                else _text(app_tags.media_status_readable(play.status)),
                "when": when,
                "score": _text(play.score) if play.score is not None else None,
            }
        )
    return plays


def _info(context, user, *, authors=(), studios=()) -> list[dict]:
    """Return the Information grid (the page's labels and date formats)."""
    media = context["media"]
    details = media.get("details") or {}
    skipped = _INFO_SKIPPED_L1 if context["media_type"] in L1_TYPES else _INFO_SKIPPED
    rows = []
    for key, value in details.items():
        if key in skipped or not value:
            continue
        # The linked Authors and Studios rows replace the plain ones.
        if authors and key in (context.get("author_detail_keys") or ()):
            continue
        if studios and key in (context.get("studio_detail_keys") or ()):
            continue
        if key == "first_air_date":
            label = "Aired"
            text = _text(user_tags.user_date_format(value, user))
            last = details.get("last_air_date")
            if last and last != value:
                text += f" – {user_tags.user_date_format(last, user)}"  # noqa: RUF001  # the page's en dash
        else:
            if key == "studios" and context["media_type"] in _SERIES_TYPES:
                label = "Network"
            else:
                label = key.replace("_", " ").title()
            if isinstance(value, (list, tuple)):
                text = ", ".join(
                    _text(app_tags.iso_date_format(v, user)) for v in value
                )
            elif key in ("release_date", "air_date"):
                text = _text(user_tags.user_date_format(value, user))
            else:
                text = _text(value)
        rows.append({"label": label, "value": text})
    return rows


def _sections(user, media_type) -> list[str]:
    """Return the sections the user's detail layout shows, in page order."""
    family = user_tags.detail_layout_family(media_type)
    layouts = resolved_detail_layouts(
        getattr(user, "detail_page_layouts", {}) if user.is_authenticated else {}
    ).get(family, {})
    order = _SECTIONS_L1 if media_type in L1_TYPES else _SECTIONS
    return [key for key, zone in order if key in layouts.get(zone, [])]


def _episode(
    episode,
    show,
    season_number,
    user,
    next_number,
    media_type=MediaTypes.TV.value,
    *,
    read_only=False,
) -> dict:
    history = episode.get("history") or []
    watched = app_tags.watched_count(history)
    history_text = ""
    if history:
        first = history[0]
        if getattr(first, "dropped", False) and watched == 0:
            history_text = "Dropped"
        else:
            history_text = (
                f"Watched {watched} times · last" if watched > 1 else "Watched"
            )
            if getattr(first, "end_date", None):
                history_text += f" {app_tags.datetime_format(first.end_date, user)}"
    number = episode.get("episode_number")
    url = None
    if show.get("source") and show.get("media_id") and number is not None:
        try:
            url = reverse(
                "anime_episode_details"
                if media_type == MediaTypes.ANIME.value
                else "episode_details",
                kwargs={
                    "source": show["source"],
                    "media_id": show["media_id"],
                    "title": app_tags.slug(show.get("title") or ""),
                    "season_number": season_number,
                    "episode_number": number,
                },
            )
        except NoReverseMatch:
            url = None
    image = episode.get("image") or settings.IMG_NONE
    overview = _text(episode.get("overview"))
    # A signed-out visitor has no spoiler settings (episode_row.html reads
    # them off AnonymousUser as blanks).
    spoilers = user.is_authenticated
    show_overview = bool(overview) and (
        bool(history) or not (spoilers and user.hide_episode_overviews)
    )
    air_date = episode.get("air_date")
    item = episode.get("item")
    return {
        "episode_number": number,
        "display_number": episode.get("display_episode_number") or number,
        "title": _text(episode.get("title")),
        "still": _image(image, "w300"),
        "still_srcset": app_tags.tmdb_srcset(image, "w185,w300,w500") or "",
        "placeholder": image == settings.IMG_NONE,
        "air_date": _text(user_tags.user_date_format(air_date, user))
        if air_date
        else "Unknown date",
        "aired": bool(air_date) and air_date <= _now(),
        "runtime": _text(episode.get("runtime")) or None,
        "overview": overview if show_overview else "",
        "blurred": spoilers and bool(user.obfuscate_episodes) and not history,
        "watched": bool(history),
        "history": history_text,
        "is_next": next_number is not None and number == next_number and not history,
        "url": url,
        "check": {
            "source": show.get("source"),
            "media_id": str(show.get("media_id")),
            "season_number": season_number,
            "episode_number": number,
            "library_media_type": _library_type(media_type, item),
        }
        if not read_only
        and episode.get("actions_enabled", True)
        and number is not None
        and _can_check(show.get("source"))
        else None,
    }


def _now():
    from django.utils import timezone

    return timezone.now()


def build_detail_season(request, show_context, season_number) -> dict | None:
    """One season of a show page's episode list (the season's own fragment)."""
    from app.season_details_views import build_season_details_context

    show = show_context["media"]
    media_type = show_context["media_type"]
    context = build_season_details_context(
        request,
        show.get("source"),
        show.get("media_id"),
        app_tags.slug(show.get("title") or ""),
        season_number,
        MediaTypes.ANIME.value if media_type == MediaTypes.ANIME.value else None,
    )
    if not isinstance(context, dict):
        return None
    season = context["media"]
    user = request.user
    next_target = app_tags.ct_detail_next_episode(
        show, show_context.get("current_instance")
    )
    next_number = (
        next_target["episode_number"]
        if next_target and next_target["season_number"] == season_number
        else None
    )
    progress = None
    if not context.get("public_view"):
        numbers = app_tags.ct_series_progress(season, context.get("current_instance"))
        if numbers:
            progress = {
                "watched": numbers["watched"],
                "total": numbers["total"],
                "percent": numbers["percent"],
                "dashes": [
                    {"label": _text(dash["label"]), "percent": dash["percent"]}
                    for dash in numbers["dashes"]
                ],
            }
    load_more = context.get("episode_load_more")
    details = season.get("details") or {}
    year = app_tags.release_year(details)
    cast_row = context.get("cast_row") or {}
    character_images = (
        app_tags.ct_character_images({"request": request}, season) if cast_row.get("total") else {}
    )
    info = {
        "title": _text(season.get("season_title")) or "Season",
        "poster": _image(season.get("image"), "w185")
        if season.get("image") and season.get("image") != settings.IMG_NONE
        else None,
        "year": _text(year) or None,
        "episodes": details.get("episodes") or None,
        "runtime": _text(details.get("runtime")) or None,
        "score": _text(season.get("score")) if season.get("score") else None,
        "synopsis": strip_tags(_text(season.get("synopsis"))).strip(),
        "cast": [
            _person(person, show, character_images)
            for person in cast_row.get("items") or []
        ]
        if cast_row.get("total")
        else [],
    }
    return {
        "number": season_number,
        "info": info,
        "progress": progress,
        "episodes": [
            _episode(
                episode,
                show,
                season_number,
                user,
                next_number,
                media_type,
                read_only=bool(context.get("public_view")),
            )
            for episode in season.get("episodes") or []
            if isinstance(episode, dict)
        ],
        "load_more": {
            "querystring": _text(load_more.get("querystring")),
            "label": _text(load_more.get("label")),
        }
        if load_more
        else None,
    }


def _issues(media, user) -> list[dict]:
    """Return a comic volume's issues (issue_row.html) from the page's episodes."""
    issues = []
    for episode in media.get("episodes") or []:
        if not isinstance(episode, dict):
            continue
        number = _text(episode.get("issue_number"))
        title = _text(episode.get("title"))
        try:
            url = reverse(
                "media_details",
                kwargs={
                    "source": episode.get("source"),
                    "media_type": episode.get("media_type"),
                    "media_id": episode.get("media_id"),
                    "title": app_tags.slug(title or number),
                },
            )
        except NoReverseMatch:
            url = None
        image = episode.get("image")
        issues.append(
            {
                "number": number,
                "title": title,
                "image": _image(image, "w342")
                if image and image != settings.IMG_NONE
                else None,
                "cover_date": _text(episode.get("cover_date")),
                "read": bool(episode.get("history")),
                "url": url,
                "media_type": MediaTypes.COMIC_ISSUE.value,
                "source": _text(episode.get("source")),
                "media_id": _text(episode.get("media_id")),
            }
        )
    return issues


def _flat_episodes(context, user) -> list[dict]:
    """Return a flat MAL anime's mapped episodes, read-only (this page of them).

    Each row links to the mapped provider's anime episode page (its own
    media_id, source and season, as ct/detail_secondary.html does) and has no
    check: the ensure endpoint takes no MAL show.
    """
    media = context["media"]
    episodes = media.get("episodes")
    if media.get("source") != Sources.MAL.value or not isinstance(episodes, list):
        return []
    rows = []
    for episode in episodes:
        if not isinstance(episode, dict) or not episode.get("source"):
            continue
        row_show = {
            "source": episode["source"],
            "media_id": episode.get("media_id"),
            "title": media.get("title"),
        }
        rows.append(
            _episode(
                episode,
                row_show,
                episode.get("season_number") or 0,
                user,
                None,
                MediaTypes.ANIME.value,
                read_only=True,
            )
        )
    return rows


def _flat_note(context) -> str:
    """Return "This entry maps to TMDB Season 2 (episodes 1-12)." for a mapped entry."""
    target = context.get("grouped_preview_target")
    display = context.get("display_provider")
    if not isinstance(target, dict) or display == context.get("identity_provider"):
        return ""
    note = f"This entry maps to {_text(display).upper()} "
    note += _text(target.get("season_title")) or "season"
    start, end = target.get("episode_start"), target.get("episode_end")
    if start and end:
        note += f" (episodes {start}-{end})"
    elif start:
        note += f" (starting at episode {start})"
    return note + "."


def _issues_more(load_more) -> dict | None:
    """Return the next page of issues: its number and the "Show" label."""
    if not load_more:
        return None
    try:
        page = int(parse_qs(_text(load_more.get("querystring"))).get("episode_page", [""])[0])
    except ValueError:
        return None
    return {"page": page, "label": _text(load_more.get("label"))}


def _game_lengths(context) -> dict:
    """Return a game's Time to Beat (game_lengths_section.html), no icon keys.

    Every game gets it, as on the page: without data or a fetch it says the
    figures are not available yet.
    """
    lengths = context.get("game_lengths") or {}
    pending = bool(context.get("game_lengths_pending"))
    return {
        "available": bool(lengths.get("available")),
        "pending": pending,
        "source_label": _text(lengths.get("source_label")),
        "source_url": lengths.get("source_url") or None,
        "cards": [
            {
                "label": _text(card.get("label")),
                "value": _text(card.get("value")),
                "count": card.get("count") or 0,
            }
            for card in lengths.get("cards") or []
        ],
    }


def _authors(context) -> list[dict]:
    """Return the linked authors (detail_secondary_content.html)."""
    authors = []
    for author in context.get("authors_linked") or []:
        try:
            url = reverse(
                "person_detail",
                kwargs={
                    "source": author["source"],
                    "person_id": author["person_id"],
                    "name": app_tags.slug(author["name"]),
                },
            )
        except (NoReverseMatch, KeyError):
            continue
        authors.append({"name": _text(author["name"]), "url": url})
    return authors


def _studios(context) -> list[dict]:
    studios = []
    for studio in (context.get("studios_linked") or [])[:12]:
        name = studio.get("name") if isinstance(studio, dict) else getattr(studio, "name", "")
        studios.append(
            {
                "name": _text(name) or "Unknown Studio",
                "url": app_tags.studio_url(studio) or None,
            }
        )
    return studios


def _genres(media, media_type) -> list[dict]:
    try:
        base = reverse("medialist", kwargs={"media_type": media_type})
    except NoReverseMatch:
        return []
    return [
        {"name": _text(genre), "url": f"{base}?genre={quote(_text(genre))}"}
        for genre in media.get("genres") or []
    ]


def _selected_season(request, context) -> int | None:
    covers = app_tags.ct_season_covers(
        context["media"],
        request.GET.get("season")
        or (
            app_tags.ct_detail_next_episode(
                context["media"], context.get("current_instance")
            )
            or {}
        ).get("season_number"),
    )
    for cover in covers:
        if cover["current"]:
            return cover["number"]
    return None


def build_detail_sections(request, context) -> dict:
    """Return the sections below the hero: the page's secondary phase."""
    media = context["media"]
    user = request.user
    media_type = context["media_type"]
    seasons = []
    season = None
    if media_type in _SERIES_TYPES and (media.get("related") or {}).get("seasons"):
        selected = _selected_season(request, context)
        seasons = [
            {
                "number": cover["number"],
                "label": _text(cover["label"]),
                "short": _text(cover["short"]),
                "image": _image(cover["image"], "w185") if cover["image"] else None,
                "current": cover["current"],
            }
            for cover in app_tags.ct_season_covers(media, selected)
        ]
        if selected is not None:
            season = build_detail_season(request, context, selected)
    public = bool(context.get("public_view"))
    related = []
    for name, items in (media.get("related") or {}).items():
        if name in ("seasons", "recommendations") or not items:
            continue
        related.append(
            {
                "name": name.replace("_", " ").title(),
                "cards": [_card(entry, user, public=public) for entry in items],
            }
        )
    cast_row = context.get("cast_row") or {}
    crew_row = context.get("crew_row") or {}
    # TVDB's character pictures for the Characters tab (a title's first read
    # takes 0.5 to 1.9 s, then a week's cache), as the page reads them.
    character_images = (
        app_tags.ct_character_images({"request": request}, media) if cast_row.get("total") else {}
    )
    recommendations = (context.get("recommendations_row") or {}).get("items") or []
    l1 = media_type in L1_TYPES
    authors = _authors(context) if l1 else []
    studios = _studios(context) if l1 else []
    flat_episodes = (
        _flat_episodes(context, user)
        if media_type == MediaTypes.ANIME.value and not seasons
        else []
    )
    return {
        "backdrop": _backdrop(media, allow_network=True),
        **_fanart(media, allow_network=True),
        "watch_on": _watch_on_for(request, context, allow_network=True),
        "sections": _sections(user, media_type),
        "seasons": seasons,
        "season": season,
        "plays": _plays(context, user)
        if media_type == MediaTypes.MOVIE.value and not public
        else [],
        "history_url": f"{reverse('history')}?media_type={media_type}"
        f"&media_id={media.get('media_id')}&source={media.get('source')}",
        "related": related,
        "cast": [
            _person(person, media, character_images) for person in cast_row.get("items") or []
        ]
        if cast_row.get("total")
        else [],
        "crew": [_person(person, media) for person in crew_row.get("items") or []]
        if crew_row.get("total")
        else [],
        "cast_view_all_url": cast_row.get("view_all_url") or None,
        "people_more": _people_more(context),
        "recommendations": [_card(entry, user, public=public) for entry in recommendations]
        if (media.get("related") or {}).get("recommendations")
        else [],
        "info": _info(context, user, authors=authors, studios=studios),
        "issues": _issues(media, user) if media_type == MediaTypes.COMIC.value else [],
        "issues_more": _issues_more(context.get("episode_load_more"))
        if media_type == MediaTypes.COMIC.value
        else None,
        "game_lengths": _game_lengths(context)
        if media_type == MediaTypes.GAME.value
        else None,
        "flat_episodes": flat_episodes,
        "flat_more": _issues_more(context.get("episode_load_more"))
        if flat_episodes
        else None,
        "flat_note": _flat_note(context) if flat_episodes else "",
        "authors": authors,
        "studios": studios,
        "genres": _genres(media, media_type) if l1 else [],
        "collection": _owned(context, user),
        "public": public,
        "owner_notes": _owner_notes(context),
    }


def _collection_entry(entry, media_type, user) -> dict:
    """Return an owned copy (collection_entry_summary.html): its lines and date."""
    from .track_screen import collection_entry_lines

    if isinstance(entry, dict):
        # A season's copies summed up (get_season_collection_metadata).
        entry = SimpleNamespace(
            **{
                "media_type": "",
                "resolution": "",
                "hdr": "",
                "audio_codec": "",
                "audio_channels": "",
                "bitrate": None,
                "is_3d": False,
                "purchase_price": None,
                "purchase_location": "",
                "collected_at": None,
                **entry,
            }
        )
    return {
        "lines": collection_entry_lines(entry, game=media_type == MediaTypes.GAME.value),
        "date": _text(user_tags.user_date_format(entry.collected_at, user))
        if entry.collected_at
        else "",
    }


def _owned(context, user) -> dict | None:
    """Return the Collection section (detail_collection_section.html), or None.

    Like the v2 page, a title with nothing collected has no section: its form
    opens from the hero's More menu.
    """
    media_type = context["media_type"]
    if context.get("public_view") or not user.is_authenticated:
        return None
    entries = list(context.get("collection_entries") or [])
    if not entries and context.get("collection_entry"):
        entries = [context["collection_entry"]]
    stats = context.get("collection_stats") or {}
    if not entries and not stats.get("collected_episodes"):
        return None
    return {
        "stats": [
            {"label": label, "value": share_text(stats.get(part), stats.get(total))}
            for label, part, total in (
                ("Collected seasons", "collected_seasons", "total_seasons"),
                ("Collected episodes", "collected_episodes", "total_episodes"),
            )
            if part in stats
        ],
        "entries": [_collection_entry(entry, media_type, user) for entry in entries],
    }


def _owner_notes(context) -> list[str]:
    """Return a public list owner's notes on the title (detail_notes_section.html).

    Only on a ``?public_view=1&public_list=`` link to a public list that holds
    the title and includes notes; the page's builder checks all three. A
    signed-in user's own notes wait for the Track dialog (P4-D).
    """
    if not context.get("public_notes_view"):
        return []
    return [
        entry.notes.strip()
        for entry in context.get("notes_entries") or []
        if (entry.notes or "").strip()
    ]


def build_detail_screen(request, media_type, source, media_id, part) -> dict | object:
    """Return the detail page's ``part`` for the web, or the page's redirect."""
    from django.http import HttpResponse

    from app.media_details_views import build_media_details_context

    if part == "trailers":
        # The page's ?fragment=trailers: no page context, only TMDB's videos.
        from app import carousel as carousel_media
        from app.providers import services

        try:
            trailers = carousel_media.resolve_trailers(media_type, source, media_id)
        except services.ProviderAPIError:
            trailers = []
        return {
            "trailers": [
                {
                    "key": _text(trailer.get("key")),
                    "name": _text(trailer.get("name") or trailer.get("type")),
                    "type": _text(trailer.get("type")),
                    "season": trailer.get("season"),
                }
                for trailer in trailers
                if trailer.get("key")
            ]
        }

    built = build_media_details_context(
        request,
        source,
        media_type,
        media_id,
        "",
        # A season reads the show from the warm caches the sections left.
        secondary=part in ("secondary", "people"),
    )
    if isinstance(built, HttpResponse):
        return built
    context, _template = built
    if part == "shell":
        return build_detail_shell(request, context)
    if part == "graphs":
        return build_detail_graphs(context)
    if part == "people":
        return build_detail_people(request, context)
    if part == "season":
        try:
            number = int(request.GET.get("season", ""))
        except ValueError:
            number = _selected_season(request, context)
        return (
            build_detail_season(request, context, number)
            if number is not None
            else None
        )
    return build_detail_sections(request, context)


# --- serializers -------------------------------------------------------------


class DetailScoreSerializer(serializers.Serializer):
    """The detail page's score."""

    key = serializers.CharField(help_text="provider, trakt, imdb or mal.")
    label = serializers.CharField()
    short = serializers.CharField(help_text="The chip's badge: TMDB, Trakt, IMDb, MAL.")
    logo = serializers.CharField(
        allow_null=True, help_text="The source's logo, shown instead of `short`."
    )
    rating = serializers.CharField()
    count = serializers.IntegerField(allow_null=True)


class DetailWatchChipSerializer(serializers.Serializer):
    """The detail page's watch chip."""

    name = serializers.CharField()
    image = serializers.CharField(allow_null=True)
    offer = serializers.CharField()
    url = serializers.CharField(
        allow_null=True,
        help_text="With a Streaming Availability key: the title's page on the "
        "service, or Floppy's watch-link redirect before the API has answered. "
        "Else the service's search for the title, else TMDB's watch page.",
    )
    price = serializers.CharField(
        allow_null=True,
        help_text="Streaming Availability's prices: Rent 3.99 EUR · Buy 9.99 EUR.",
    )
    quality = serializers.CharField(
        allow_null=True, help_text="The best quality offered: SD, HD, 1440p, 4K."
    )
    leaving = serializers.DateField(
        allow_null=True, help_text="When the title leaves the service, if soon."
    )


class DetailWatchOnSerializer(serializers.Serializer):
    """The detail page's watch on."""

    subscription = DetailWatchChipSerializer(many=True)
    rent_buy = DetailWatchChipSerializer(many=True)
    link = serializers.CharField(allow_null=True)
    listed_by = serializers.ChoiceField(
        choices=["tmdb", "streaming_availability"],
        help_text="Whose list the row shows: TMDB's (JustWatch's), or TMDB's "
        "merged with Streaming Availability's. Each needs its credit.",
    )


class DetailMetaSerializer(serializers.Serializer):
    """The detail page's meta."""

    type_label = serializers.CharField()
    genres = serializers.ListField(child=serializers.CharField())
    year = serializers.CharField(allow_null=True)
    runtime = serializers.CharField(allow_null=True)
    certification = serializers.CharField(allow_null=True)
    seasons = serializers.IntegerField(allow_null=True)
    percent = serializers.IntegerField(allow_null=True)
    progress = serializers.CharField(
        allow_null=True,
        help_text="Books, manga, games, comics: your progress line (Progress: 120/300).",
    )
    dates = serializers.CharField(
        allow_null=True, help_text="When you played or read it, in your date format."
    )
    series = serializers.CharField(
        allow_null=True, help_text="Books: the series and the book's place in it."
    )
    sessions_query = serializers.CharField(
        allow_null=True,
        help_text=(
            "The query of GET /api/v1/history/sessions/ for the activity line; "
            "null without an activity line or in a public view."
        ),
    )


class DetailActionSerializer(serializers.Serializer):
    """The detail page's action."""

    kind = serializers.CharField(
        help_text=(
            "mark: log a movie play; watched: the movie is watched; episode: "
            "mark `episode` watched (null: the first unwatched aired episode "
            "of the season on screen); completed: a completed show."
        )
    )
    episode = HomeCheckTargetSerializer(allow_null=True)


class DetailLinkSerializer(serializers.Serializer):
    """A link chip: a provider page or an external database."""

    label = serializers.CharField()
    url = serializers.CharField()
    logo = serializers.CharField(allow_null=True)
    fallback = serializers.CharField(allow_blank=True, help_text="Badge text without a logo.")


class DetailLinkSectionSerializer(serializers.Serializer):
    """A group of links in the links popover."""

    title = serializers.CharField()
    links = DetailLinkSerializer(many=True)


class DetailStatusChoiceSerializer(serializers.Serializer):
    """One status in the quick status menu."""

    value = serializers.CharField()
    label = serializers.CharField()


class DetailDeletePlaysSerializer(serializers.Serializer):
    """Delete every play of an artist or album."""

    url = serializers.CharField(help_text="POST with the CSRF token.")
    label = serializers.CharField()
    confirm = serializers.CharField(help_text="Ask this first.")


class DetailTrackingSerializer(serializers.Serializer):
    """The hero's tracking actions: status menu, rating, lists, tags, sync."""

    status = serializers.CharField(
        allow_null=True, help_text="The entry's status; null untracked."
    )
    status_url = serializers.CharField(
        help_text=(
            "POST `status` with `status_fields` as a form (media_status, or "
            "media_save for an untracked title)."
        )
    )
    status_fields = serializers.DictField(child=serializers.CharField())
    statuses = DetailStatusChoiceSerializer(many=True)
    score = serializers.FloatField(allow_null=True, help_text="Your score on your scale.")
    score_url = serializers.CharField(
        allow_null=True,
        help_text="POST `score` (and `toggle`) as a form; null untracked.",
    )
    scale_max = serializers.IntegerField(help_text="5 or 10.")
    lists_url = serializers.CharField(allow_blank=True, help_text="The lists dialog (JSON).")
    tags_url = serializers.CharField(allow_blank=True, help_text="The tags dialog (JSON).")
    sync_url = serializers.CharField(allow_blank=True, help_text="POST to sync metadata.")
    sync_fields = serializers.DictField(child=serializers.CharField(allow_blank=True))
    collection = serializers.BooleanField(
        help_text="Whether the title takes collection data."
    )
    history_url = serializers.CharField(
        allow_blank=True,
        help_text="The History page for it; blank opens the Activity History dialog.",
    )
    delete_plays = DetailDeletePlaysSerializer(
        allow_null=True, help_text="Delete all plays (artists and albums)."
    )


class DetailShellSerializer(serializers.Serializer):
    """The detail page's shell."""

    media_type = serializers.CharField()
    source = serializers.CharField()
    media_id = serializers.CharField()
    title = serializers.CharField()
    page_url = serializers.CharField(
        help_text="The Django page, for every action not here yet."
    )
    poster = serializers.CharField()
    poster_srcset = serializers.CharField(allow_blank=True)
    backdrop = serializers.CharField(allow_null=True)
    fanart_poster = serializers.CharField(
        allow_null=True, help_text="fanart.tv's poster, shown in place of `poster`."
    )
    logo = serializers.CharField(allow_null=True, help_text="fanart.tv's title logo.")
    art_pending = serializers.BooleanField(
        help_text="fanart.tv has not been asked yet: the sections may still bring a logo."
    )
    links = DetailLinkSectionSerializer(many=True)
    meta = DetailMetaSerializer()
    scores = DetailScoreSerializer(many=True)
    my_score = serializers.FloatField(allow_null=True)
    status = serializers.CharField(allow_null=True)
    action = DetailActionSerializer(allow_null=True)
    tracking = DetailTrackingSerializer(allow_null=True)
    synopsis = serializers.CharField(allow_blank=True)
    watch_on = DetailWatchOnSerializer(allow_null=True)
    track_time = serializers.BooleanField()
    public = serializers.BooleanField(
        help_text="A public view (signed out, or ?public_view=1): no tracking, no actions."
    )
    episode_ordering_url = serializers.CharField(
        allow_blank=True, help_text="A tracked show's Episode ordering page (Django); blank otherwise."
    )
    fix_match_url = serializers.CharField(
        allow_blank=True, help_text="A tracked movie's or show's Fix match page (Django); blank otherwise."
    )
    graphs = serializers.ListField(
        child=serializers.CharField(),
        help_text="The ratings graphs this show has (provider, trakt, imdb): GET details/<type>/<source>/<id>/graphs/.",
    )


class DetailSeasonCoverSerializer(serializers.Serializer):
    """The detail page's season cover."""

    number = serializers.IntegerField()
    label = serializers.CharField()
    short = serializers.CharField()
    image = serializers.CharField(allow_null=True)
    current = serializers.BooleanField()


class DetailDashSerializer(serializers.Serializer):
    """One episode's dash in a season's progress strip."""

    label = serializers.CharField()
    percent = serializers.IntegerField()


class DetailProgressSerializer(serializers.Serializer):
    """The detail page's progress."""

    watched = serializers.IntegerField()
    total = serializers.IntegerField(allow_null=True)
    percent = serializers.IntegerField()
    dashes = DetailDashSerializer(many=True)


class DetailEpisodeSerializer(serializers.Serializer):
    """The detail page's episode."""

    episode_number = serializers.IntegerField(allow_null=True)
    display_number = serializers.CharField(allow_null=True)
    title = serializers.CharField(allow_blank=True)
    still = serializers.CharField()
    still_srcset = serializers.CharField(allow_blank=True)
    placeholder = serializers.BooleanField()
    air_date = serializers.CharField()
    aired = serializers.BooleanField()
    runtime = serializers.CharField(allow_null=True)
    overview = serializers.CharField(allow_blank=True)
    blurred = serializers.BooleanField()
    watched = serializers.BooleanField()
    history = serializers.CharField(allow_blank=True)
    is_next = serializers.BooleanField()
    url = serializers.CharField(allow_null=True)
    check = HomeCheckTargetSerializer(allow_null=True)


class DetailLoadMoreSerializer(serializers.Serializer):
    """The detail page's load more."""

    querystring = serializers.CharField()
    label = serializers.CharField()


class DetailPersonSerializer(serializers.Serializer):
    """A cast or crew card; crew cards carry the job as `role`."""

    name = serializers.CharField()
    role = serializers.CharField(allow_blank=True)
    image = serializers.CharField(allow_null=True)
    character_image = serializers.CharField(
        allow_null=True, help_text="TVDB's picture of the character, for the Characters tab."
    )
    url = serializers.CharField(allow_null=True)


class DetailSeasonInfoSerializer(serializers.Serializer):
    """A season's info dialog (the season fragment's #ct-season-info)."""

    title = serializers.CharField()
    poster = serializers.CharField(allow_null=True)
    year = serializers.CharField(allow_null=True)
    episodes = serializers.IntegerField(allow_null=True)
    runtime = serializers.CharField(allow_null=True)
    score = serializers.CharField(allow_null=True, help_text="TMDB's season score.")
    synopsis = serializers.CharField(allow_blank=True)
    cast = DetailPersonSerializer(many=True)


class DetailSeasonSerializer(serializers.Serializer):
    """The detail page's season."""

    number = serializers.IntegerField()
    info = DetailSeasonInfoSerializer()
    progress = DetailProgressSerializer(allow_null=True)
    episodes = DetailEpisodeSerializer(many=True)
    load_more = DetailLoadMoreSerializer(allow_null=True)


class DetailPlaySerializer(serializers.Serializer):
    """The detail page's play."""

    id = serializers.IntegerField(help_text="The entry's id (media_delete's instance_id).")
    status = serializers.CharField()
    label = serializers.CharField()
    when = serializers.CharField()
    score = serializers.CharField(allow_null=True)


class DetailCardSerializer(serializers.Serializer):
    """The detail page's card."""

    media_type = serializers.CharField(allow_null=True)
    title = serializers.CharField()
    url = serializers.CharField()
    poster = serializers.CharField()
    poster_srcset = serializers.CharField(allow_blank=True)
    subtitle = serializers.CharField(allow_blank=True)
    status = serializers.CharField(
        allow_null=True, help_text="The user's status, for the chip."
    )
    actions = HomeCardActionsSerializer(
        allow_null=True, help_text="Null on a public view, or for a card with no title to act on."
    )


class DetailRelatedSerializer(serializers.Serializer):
    """The detail page's related."""

    name = serializers.CharField()
    cards = DetailCardSerializer(many=True)


class DetailInfoSerializer(serializers.Serializer):
    """The detail page's info."""

    label = serializers.CharField()
    value = serializers.CharField(allow_blank=True)


class DetailCollectionEntrySerializer(serializers.Serializer):
    """One owned copy."""

    lines = serializers.ListField(child=serializers.CharField())
    date = serializers.CharField(allow_blank=True, help_text="When it was collected.")


class DetailCollectionSerializer(serializers.Serializer):
    """The Collection section: counts and owned copies."""

    stats = DetailInfoSerializer(many=True)
    entries = DetailCollectionEntrySerializer(many=True)


class DetailIssueSerializer(serializers.Serializer):
    """A comic volume's issue."""

    number = serializers.CharField(allow_blank=True)
    title = serializers.CharField(allow_blank=True)
    image = serializers.CharField(allow_null=True)
    cover_date = serializers.CharField(allow_blank=True)
    read = serializers.BooleanField()
    url = serializers.CharField(allow_null=True)
    media_type = serializers.CharField(help_text="comicissue, for the track dialog.")
    source = serializers.CharField()
    media_id = serializers.CharField()


class DetailIssuesMoreSerializer(serializers.Serializer):
    """The next page of a volume's issues."""

    page = serializers.IntegerField(help_text="Pass it as `episode_page`.")
    label = serializers.CharField(allow_blank=True)


class DetailGameLengthCardSerializer(serializers.Serializer):
    """One Time to Beat figure."""

    label = serializers.CharField()
    value = serializers.CharField()
    count = serializers.IntegerField(help_text="The submissions behind it.")


class DetailGameLengthsSerializer(serializers.Serializer):
    """A game's Time to Beat."""

    available = serializers.BooleanField()
    pending = serializers.BooleanField(
        help_text="The figures are being fetched in the background."
    )
    source_label = serializers.CharField(allow_blank=True)
    source_url = serializers.CharField(allow_null=True)
    cards = DetailGameLengthCardSerializer(many=True)


class DetailNamedLinkSerializer(serializers.Serializer):
    """An author, studio or genre, with the Django page it opens."""

    name = serializers.CharField()
    url = serializers.CharField(allow_null=True)


class DetailSectionsSerializer(serializers.Serializer):
    """The detail page's sections."""

    backdrop = serializers.CharField(allow_null=True)
    watch_on = DetailWatchOnSerializer(allow_null=True)
    sections = serializers.ListField(
        child=serializers.CharField(),
        help_text="The visible sections, in the user's detail layout order.",
    )
    seasons = DetailSeasonCoverSerializer(many=True)
    season = DetailSeasonSerializer(allow_null=True)
    plays = DetailPlaySerializer(many=True)
    history_url = serializers.CharField()
    related = DetailRelatedSerializer(many=True)
    cast = DetailPersonSerializer(many=True)
    crew = DetailPersonSerializer(many=True)
    cast_view_all_url = serializers.CharField(allow_null=True)
    people_more = serializers.BooleanField(
        help_text="The full cast or crew is longer than `cast` and `crew` (20 each): "
        "GET .../people/ has everyone."
    )
    recommendations = DetailCardSerializer(many=True)
    info = DetailInfoSerializer(many=True)
    issues = DetailIssueSerializer(
        many=True, help_text="Comics: this page of the volume's issues."
    )
    issues_more = DetailIssuesMoreSerializer(allow_null=True)
    flat_episodes = DetailEpisodeSerializer(
        many=True,
        help_text="Flat MAL anime: this page of the mapped episodes, read-only.",
    )
    flat_more = DetailIssuesMoreSerializer(allow_null=True)
    flat_note = serializers.CharField(
        allow_blank=True, help_text="Where the flat entry maps (TMDB or TVDB)."
    )
    game_lengths = DetailGameLengthsSerializer(allow_null=True)
    authors = DetailNamedLinkSerializer(many=True)
    studios = DetailNamedLinkSerializer(many=True)
    genres = DetailNamedLinkSerializer(many=True)
    collection = DetailCollectionSerializer(
        allow_null=True, help_text="Null when nothing is collected."
    )
    fanart_poster = serializers.CharField(allow_null=True)
    logo = serializers.CharField(allow_null=True)
    public = serializers.BooleanField(
        help_text="A public view (signed out, or ?public_view=1): no tracking, no actions."
    )
    owner_notes = serializers.ListField(
        child=serializers.CharField(),
        help_text=(
            "A public list owner's notes on the title, for ?public_view=1&public_list=<ref> "
            "when that list holds it and includes notes; empty otherwise."
        ),
    )


class DetailTrailerSerializer(serializers.Serializer):
    """A YouTube trailer or teaser (ct/trailers.html)."""

    key = serializers.CharField(help_text="The YouTube video id.")
    name = serializers.CharField()
    type = serializers.CharField()
    season = serializers.IntegerField(allow_null=True)


class DetailCrewPersonSerializer(DetailPersonSerializer):
    """A crew card in the full list, with the department it is grouped under."""

    department = serializers.CharField(
        allow_blank=True, help_text="TMDB's department: Directing, Writing, ..."
    )


class DetailPeopleSerializer(serializers.Serializer):
    """A movie's or show's full cast and crew, in the provider's order."""

    cast = DetailPersonSerializer(many=True)
    crew = DetailCrewPersonSerializer(many=True)


class DetailTrailersSerializer(serializers.Serializer):
    """A movie's or show's trailers: its own first, then each season's."""

    trailers = DetailTrailerSerializer(many=True)


class DetailGraphSeasonSerializer(serializers.Serializer):
    """A ratings graph column."""

    label = serializers.CharField()
    episodes = serializers.IntegerField(help_text="How many rated episodes it has.")


class DetailGraphCellSerializer(serializers.Serializer):
    """A ratings graph cell: null score and color for an episode with no rating."""

    score = serializers.FloatField(allow_null=True)
    votes = serializers.IntegerField(allow_null=True)
    color = serializers.CharField(allow_null=True)


class DetailGraphRowSerializer(serializers.Serializer):
    """A ratings graph row: one episode (or season) across the seasons."""

    episode = serializers.IntegerField(allow_null=True)
    cells = DetailGraphCellSerializer(many=True)


class DetailGraphLegendSerializer(serializers.Serializer):
    """A ratings graph legend entry."""

    label = serializers.CharField()
    color = serializers.CharField()


class DetailGraphSerializer(serializers.Serializer):
    """A ratings heatmap: rows are episodes, columns seasons."""

    title = serializers.CharField()
    row_label = serializers.CharField(help_text="E for episodes, S for seasons.")
    seasons = DetailGraphSeasonSerializer(many=True)
    rows = DetailGraphRowSerializer(many=True)
    legend = DetailGraphLegendSerializer(many=True)


class DetailGraphsSerializer(serializers.Serializer):
    """The detail page's ratings graphs; null for a kind with no stored data."""

    provider = DetailGraphSerializer(allow_null=True)
    trakt = DetailGraphSerializer(allow_null=True)
    imdb = DetailGraphSerializer(allow_null=True)
