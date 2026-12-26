---
title: Home episode names and pages waiting behind posters
author: Joke9854
date: 2026-12-25
branch: CineTrack-API
touches:
  - ".github/workflows/docker-image.yml"
  - src/api/contracts/openapi-full.yaml
  - src/api/home_screen.py
  - src/api/tests/test_home_screen_api.py
  - src/app/tasks.py
  - src/config/asgi.py
  - src/config/tests/test_asgi.py
  - src/events/calendar/tv.py
  - src/events/tests/calendar/test_tv.py
  - web/src/app.html
---

## Decided
- The calendar (events/calendar/tv.py) created every episode Item with the show's title, so only watched or synced episodes had a real name. It now stores the provider's name, and `app/episode_names.py` repairs old ones: Home reads names in one query, live (not in the cached sections), and queues `fill_episode_names` at most once a day per season for the rest.
- A name already stored is never replaced, whatever its language. "Episode 5" and its translations count as no name; "Chapter 5" is a name.
- Posters (`/image-cache/`) have their own slots in `config/asgi.py`'s ConcurrencyLimit, as many as the pages have. A poster not saved yet is downloaded inside its request, and in the shared slots 40 new ones made Home take 10.4 s instead of 0.3 s (now 0.24 s, measured against the real ASGI app with 1 s simulated downloads).
- The web app preloads a page's code on hover but its data only on press. Hovering the sidebar used to load every page's data.

## Tried and ruled out
- Uncapped posters: each one decodes with Pillow and may write to disk, so they keep a cap.
- Reading names from the cached TMDB season on each Home request: unpickles whole seasons; the Item title is one query.

## Watch out
- The poster cause was reproduced locally only; the server's nginx log (`rt=`) had not been read when this was written.
- `curl ... | grep -q` in docker-image.yml fails at random with exit 23 under pipefail and leaves no image for a green commit. Capture curl's output first.
