---
title: "Direct Watch on links: Streaming Availability API, click-time redirect"
author: Joke9854
date: 2026-12-15
branch: CineTrack-API
touches:
  - README.md
  - src/api/contracts/openapi-full.yaml
  - src/api/details_screen.py
  - src/app/media_details_views.py
  - src/app/providers/credentials.py
  - src/app/urls.py
  - src/app/views.py
  - src/config/settings.py
  - web/src/lib/api/schema.d.ts
  - web/src/lib/details/WatchPanel.svelte
---

## Decided
- Watch on tiles get direct links from Movie of the Night's Streaming Availability API (free self-serve key, 1,000 requests/month), as an optional per-user key in Settings > Metadata (`streaming_availability`, env `STREAMING_AVAILABILITY_API_KEY`). The service list stays TMDB's.
- The lookup happens only when a tile is clicked: tiles link to `/watch-link/tmdb/<type>/<id>?service=&title=[&offer=buy]` (app/media_details_views.watch_link), which calls `GET /v4/shows/{movie|tv}/{tmdb_id}?country=it` once per title+country, caches 7 days (failures 1 hour), and redirects. Fallback: the service's own search (search_link), else TMDB's watch page. Every redirect target is built server-side (https API link, fixed search URLs, TMDB), so it is not an open redirect.
- TMDB names map to API service ids by normalising ("+" -> "plus") plus an alias table; "... Amazon Channel" maps to prime; rent/buy tiles prefer rent/buy options.
- The terms require attribution with a link to https://www.movieofthenight.com/about/api: shown in the Watch on panel when the tiles are routed.
## Tried and ruled out
- JustWatch's documented API (apis.justwatch.com/docs/api/) is the Content Partner API: a token only after a contract. It has the links Trakt uses (offers[].urls.standard_web), but no self-serve key.
- Watchmode: free plan has real web_url but is non-commercial only, caps caching at 30 days, bars sharing data with third parties, 3 countries; paid starts at $349/month.
- Looking links up when the page opens: would spend the 1,000/month quota on every page view.
## Watch out
- In Italy the API has no Timvision, RaiPlay or Chili: those tiles always use the fallback.
- A running local Django must be restarted to pick up the new route; the web app passes /watch-link/ to Django through its fallback (no DJANGO_ONLY entry needed).
