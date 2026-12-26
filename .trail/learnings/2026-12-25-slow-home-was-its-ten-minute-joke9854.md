---
title: "Slow Home was its ten minute rebuild, not posters"
author: Joke9854
date: 2026-12-25
branch: CineTrack-API
touches:
  - ".github/workflows/docker-image.yml"
  - src/api/contracts/openapi-full.yaml
  - src/api/home_screen.py
  - src/api/tests/test_home_screen_api.py
  - src/app/cache_utils.py
  - src/app/home_sections.py
  - src/app/image_cache.py
  - src/app/tasks.py
  - src/app/tests/test_home_sections.py
  - src/app/tests/test_image_cache.py
---

Corrects the cause given in the 2026-12-25 "home episode names and pages waiting" learning: posters are the second cause.

## Decided
- The server log settled it: `slow_request` for `/api/v1/home/sections/` showed 4.9 s and 4.5 s with 80 queries, each on the first visit more than 10 minutes after the last. The saved copy had expired and the visitor waited for the rebuild.
- Home sections are kept 24 h and count as old after 10 minutes. An old copy is served at once with `refreshing: true`, a Celery task rebuilds it, and the web page reads Home again every 3 s, at most 4 times.
- A write clears the copy and queues a rebuild 5 s later. A generation token stops a rebuild that a write overtook from saving old data.
- Posters the provider answers with a 4xx are remembered for 6 h, so Discover does not fetch the same missing ones on each visit.

## Tried and ruled out
- Blaming posters alone: reproduced locally, but the log showed only one page held up by them (Calendar, 2.9 s).
- `vi.mock('$app/navigation', async (original) => ...)` in a browser spec: loading the original inside the factory deadlocks and vitest never exits. Use a plain object, including `goto` and `invalidateAll`.

## Watch out
- The first Home visit of a day, or one within seconds of a write, still builds while the visitor waits.
- `duration_ms` in `slow_request` starts after the request got one of the 4 places; nginx `rt=` has the wait too.
- `docker logs` can stop at a damaged spot after a power cut. Read the file itself: `sudo cat <LogPath> | tr -d '\000'`.
- Tests in the Home spec leave a 700 ms refresh behind; a test that counts `invalidate` calls has to run first.
- Give long test runs a `timeout`: the deadlock above sat unnoticed for two hours.
