---
title: Pictures load without old art; search history; card buttons on detail rows
author: Joke9854
date: 2026-12-23
branch: CineTrack-API
touches:
  - src/api/contracts/openapi-full.yaml
  - src/api/details_screen.py
  - src/api/scopes.py
  - src/api/search_screen.py
  - src/api/tests/test_detail_public_api.py
  - src/api/tests/test_detail_screen_api.py
  - src/api/urls.py
  - src/users/models.py
  - web/src/lib/api/schema.d.ts
  - web/src/lib/details/PeoplePanel.svelte
---

## Decided
- `fadeIn` (web/src/lib/media/fade.ts) owns how every content picture loads: a pulsing skeleton while it is on screen, then a fade. It watches `src`/`srcset`, because a page that opens another title keeps its `<img>` elements and the browser draws the old picture until the new one has loaded. New content pictures: class `ct-fade-img` plus `use:fadeIn`; add `is-plain` for one over something that already shows (backdrop, logo, fanart.tv's poster over TMDB's).
- The state is the `data-picture` attribute ('', waiting, loaded, faded, broken), styled in screen.css.
- The title logo and the text title share one grid cell in fanart.tv's 800x310 shape, so the page does not move. `art_pending` in the detail shell keeps that room on a title's first visit.
- More Like This and related lists use details/TitleCard.svelte with Home's CardActions. After a change the page reads the sections again and swaps only the poster rows: a title just added is an entry of its own, and its next status goes to media_status, not media_save.
- Search history is a table (users.SearchHistoryEntry), 20 per account, one entry per title. The web posts to /api/v1/search/history/ once results are on screen.

## Tried and ruled out
- Keeping the picture's state in classes: Svelte rewrites `className` when a class list changes, and the loaded state is lost.
- Recording searches in the Search screen's GET: links preload on hover, and type chips and paging read it again.
- `invalidateAll` after a card change: the sections fall back to their skeleton and the season picked is lost.

## Watch out
- `search/history/` must sit in api/urls.py before the `search/<media_type>/` route.
- Compare queries with casefold in Python: SQLite only ignores the case of ASCII letters.
- Locally pictures are cached, so the old-art bug hides. Delay image responses in Playwright to see it.
