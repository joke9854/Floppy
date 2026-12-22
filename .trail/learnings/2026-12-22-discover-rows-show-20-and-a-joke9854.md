---
title: Discover rows show 20 and a See All page that pages the source
author: Joke9854
date: 2026-12-22
branch: CineTrack-API
touches:
  - src/api/contracts/openapi-full.yaml
  - src/api/details_screen.py
  - src/api/discover_screen.py
  - src/api/fork_urls.py
  - src/api/fork_views_details.py
  - src/api/scopes.py
  - src/api/settings_preferences_screen.py
  - src/api/settings_screen.py
  - src/api/tests/test_settings_screen_api.py
  - src/app/discover/artwork.py
---

## Decided
- The user wants 20 titles in a Discover row, and a See All page that loads more as the reader nears the end.
- `VISIBLE_ITEMS_PER_ROW` (20) is how many show. `MAX_ITEMS_PER_ROW` (12) stays as the ranking window (Top Picks quotas, comfort phases, the 60-title buffer) and the RSS feeds' length: changing it changes what is recommended.
- `app/discover/row_list.py` keeps a visit's list in the cache and only adds to it, so a cursor stays valid after a Hide or Add to Planning (those delete the row caches). Tracked and hidden titles are left out when a page is read.
- The list goes on with the row's own source: Trakt, or its TMDB/MyAnimeList fallback when Trakt answers nothing for page 1. Rows ranked from the library (Top Picks, Comfort, Clear Out Next) end with the up to 60 titles they ranked; board games and podcasts have one chart.
- The server sends each row's `see_all` address: the All tab repeats row keys, one per type.

## Tried and ruled out
- Paging by position in the row cache: a Hide mid-way rebuilds it in another order, so titles repeat or go missing.
- Full metadata per title for Trakt's missing posters: a page of 24 waits on 24 slow reads. `TMDB_ADAPTER.poster` reads the small record, 8 at a time, kept for 7 days.

## Watch out
- Poster reads share the 5-per-second limit, so a new Trakt page can take about 5 seconds the first time anyone opens it.
- Without Redis (a local Windows server) every uncached provider request first waits 4 seconds: a new source page takes about 13 seconds there. It is not the page.
- Trakt itself was only covered with mocks: the test server has no Trakt key.
- A source answers a failed read and its real end the same way, with nothing. The list asks once more before it ends; ending on the first empty page cut lists short after a passing error.
- With no worker running, opening Discover after a Hide rebuilds the rows inside the request (25 to 50 seconds without Redis). With a worker the saved rows show at once.
