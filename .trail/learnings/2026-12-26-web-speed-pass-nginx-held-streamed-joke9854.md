---
title: "Web speed pass: nginx held streamed pages, saved pages carried whole shows, Discover rebuilt while you waited"
author: Joke9854
date: 2026-12-26
branch: CineTrack-API
touches:
  - nginx.conf
  - scripts/install/templates/nginx.install.conf.tmpl
  - src/api/home_screen.py
  - src/api/statistics_overviews.py
  - src/api/tests/test_track_screen_api.py
  - src/app/db_retry.py
  - src/app/discover/tab_cache.py
  - src/app/home_sections.py
  - src/app/image_cache.py
  - src/app/media_list_views.py
---

## Decided
- A details page streams its slow sections behind the hero, but nginx kept everything after its first 4 KB until the reply was whole, so the page waited for the sections (first data at 250 ms, page at 800 ms on beta). `hooks.server.ts` now sends `X-Accel-Buffering: no` on `text/html` and `text/sveltekit-data`; both nginx configs also list `text/sveltekit-data` in `gzip_types` (it went out uncompressed).
- `Item.watch_providers` is about 146 KB of JSON per title and was decoded for every title in every query. `LazyJSONField` decodes it on first read; it deconstructs as a plain JSONField, so no migration.
- Home and Statistics save their cards without prefetched seasons/episodes (`_lighten`, `_without_prefetched`). Anything dropped is read from the database if asked for.
- Custom statistics ranges (recap months, compare) are kept 10 minutes under a key that names the history version, so any play or rating is a new key.
- Discover: with saved rows, `get_tab_rows` never rebuilds in the request. It used to when a refresh was already running (5 to 6 s right after hiding or planning a title).
- Web actions show at the press and are saved behind it: Discover hide/plan, list moves (queued, one save after another), "Mark as watched" on a movie.
- The Activity History makes the missing history record for plays saved in bulk (web tick, CineTrack), or they could not be listed or deleted.

## Tried and ruled out
- `.defer("watch_providers")` query by query: many places select items; the field itself was the right spot.
- `proxy_buffering off` for the whole site location: it would also apply to scripts and images. The header covers only pages.
- Garbage collection pauses: already frozen in `config/gunicorn.py`.

## Watch out
- TV and Season history models have no `end_date`; filtering on it gave a 500 in their Activity History.
- nginx is not available on the dev PC: the header was checked on the built Node server, the nginx half only in the container (CI) and on beta.
- The desktop app's built-in browser refuses service workers ("unknown error occurred when fetching the script"); the script itself is fine and the Chromium e2e covers it.
- Opening `/discover?media_type=x` by API saves x as the user's last Discover tab.
