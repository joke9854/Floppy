---
title: Status icon styles and landscape Recently Watched on the web
author: Joke9854
date: 2026-12-23
branch: CineTrack-API
touches:
  - src/api/contracts/openapi-full.yaml
  - src/api/details_screen.py
  - src/api/fork_views_users.py
  - src/api/home_screen.py
  - src/api/scopes.py
  - src/api/search_screen.py
  - src/api/settings_preferences_screen.py
  - src/api/tests/test_detail_public_api.py
  - src/api/tests/test_detail_screen_api.py
  - src/api/tests/test_fork_users.py
---

## Decided
- A title's status sits on its poster's border, in one of four styles the user picks in Appearance (`status_icon_style`: pill, tab, line, top_tab; pill is the default). One component draws them all, `StatusChip.svelte`. It goes right after the poster's frame inside the card's link, and is rendered without a status too, so titles in a row line up.
- Line draws no line when a card does not know the progress (detail rows, a half-watched movie): an empty line would read as 0%. With Progress Bar off it keeps its icon only.
- Recently Watched on Home is landscape: the still of the episode watched last, a movie's fanart.tv `moviethumb`, then the backdrop, then the poster cropped.
- An episode synced from a client can have no still, or its season's poster in its place. `backdrops.cached_episode_still` reads the cached TMDB season and queues a missing one, so Home never waits on a provider.
- Recently Watched shows no progress (the user's choice): the In Progress row does.
- No progress bar on posters (the user's choice): the status icon fills up to the progress while the card is hovered or has keyboard focus. Touch screens have no hover, so there it stays filled. Home's In Progress row keeps its bar.

## Tried and ruled out
- Placing the status as a sibling after the link, as before: the bottom styles need the frame's bottom edge, which differs per card shape.

## Watch out
- The Home sections are pickled for a day. Bump the version in their cache key when `HomeRowEntry` or what fills it changes; on a dev server, clear the user's Home cache by hand.
- `.ct-row` and `.ct-detail-rail` clip what goes above a poster: their 12px top padding is the Top tab's room.
- Same for fanart.tv: a new art slot needs a new cache key version, or titles cached earlier never get it.
- An empty search must not reach a provider: MusicBrainz answers 400, and the Search page showed an error for anyone whose last search was music (`build_media_search_context`).
- `cached_episode_still` runs on every Home request, outside the pickled sections: one small query and one cache read per show without a stored still.
- The Line style masks the poster's frame, which cuts any ring drawn outside it: its focus ring is an inset outline.
