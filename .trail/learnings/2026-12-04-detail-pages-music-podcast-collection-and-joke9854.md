---
title: "Detail pages: music, podcast, collection and placeholders"
author: Joke9854
date: 2026-12-04
branch: CineTrack-API
cost: { minutes: 29, tokens: 257025 }
touches:
  - src/api/contracts/openapi-full.yaml
  - src/api/details_media_screen.py
  - src/api/details_screen.py
  - src/api/fork_urls.py
  - src/api/fork_views_details.py
  - src/api/scopes.py
  - src/api/tests/test_detail_media_screen_api.py
  - src/api/tests/test_detail_screen_api.py
  - src/api/tests/test_track_screen_api.py
  - src/api/track_screen.py
---

## Decided
- Artist, album and podcast pages use the movie hero: HeroActions with a `tracking` block shaped like a title's. Status changes go to `trackers/<kind>/<id>/status` (app/tracker_views.py), one field only: the track dialog's save forms clear score, dates and notes on a partial post.
- "Add collection data" opens its own dialog (CollectionDialog.svelte, GET /api/v1/collection-form/...). The track dialog has a Collection tab for single episodes only.
- Provider descriptions go through `plain_text` in api/details_screen.py (entities, Markdown, paragraphs).
- A missing image is "" in the music and podcast APIs; ArtBlank.svelte draws the type's icon, also when an image fails.
- Styles only the lazy sections use live in details/sections.css, not details.css (bundle budget).
## Tried and ruled out
- Waiting for invalidateAll() to show a new status or rating: provider reads make it take seconds. Show it at once and let the data catch up.
- Django's update_media_score for a podcast show: the old chip passes the show tracker's id, which names another row. Use update_podcast_show_score.
## Watch out
- A song's plays are its history rows with an end date, so any save adds a play. update_track_score saves without history.
- Sections.svelte has its own ORDER list: a new section key must be added there as well as in _SECTIONS.
- Play times on the music and podcast pages follow the browser's time zone; Django pages follow the server's TZ (default UTC).
