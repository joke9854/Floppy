---
title: Home In Progress phantom cards and Home poster card actions
author: Joke9854
date: 2026-12-14
branch: CineTrack-API
touches:
  - src/api/contracts/openapi-full.yaml
  - src/api/home_screen.py
  - src/api/tests/test_home_screen_api.py
  - src/app/home_sections.py
  - src/app/tests/test_home_sections.py
  - src/events/calendar/other.py
  - src/events/calendar/tv.py
  - src/events/tests/calendar/test_tv.py
  - web/src/lib/api/schema.d.ts
  - web/src/lib/home/ComingCard.svelte
---

## Decided
- build_continue_watching's released/unwatched counts are only a prefilter. A TV show card is kept only when it has a target episode (part-watched, next_episode_target, or the new _point_show_past_last_watched fallback: max watched number + 1 in a tracked, non-paused/dropped season, when released). Cards without a ✓ (no target) are dropped.
- Real cause seen on beta (2026-12-14): Naruto/Shippuden use absolute numbering in tracked seasons (S4 = E159-E220), so `count - played` counted E1-E158 as unwatched; Percy Jackson / Only Murders had every tracked season watched but still qualified. All four had check=null and showed the year.
- A released season the user does not track no longer puts a show in In Progress (it has no target); Airing/Coming Soon still show it.
- Item.image stuck on IMG_NONE (show tracked before TMDB had art) is now filled by the calendar refresh (events/calendar/tv.py get_seasons_to_process, other.py) via helpers.refresh_item_image_if_missing; before, only opening the detail page fixed it.
- Home Recently Watched and Coming Soon cards carry `actions` (status, status_url=media_status, status_fields, lists_url) plus top-level `statuses`; Coming Soon episode events act on the show's TV record. Web: lib/home/CardActions.svelte (Discover-style hover buttons: status menu + Add to lists).
## Tried and ruled out
- Dropping target-less cards alone broke test_show_with_release_dated_episodes_and_no_events_qualifies: next_episode_target reads only season Events, so shows known only by episode release dates need the fallback.
## Watch out
- Home start page bundle budget is 121 kB: ListsDialog is imported lazily on first use and CardActions uses lib/strings.ts (not details/strings.ts) to stay under it (120.4 kB).
- api/details_screen imports api/home_screen, so home_screen must not import details_screen at module level.
