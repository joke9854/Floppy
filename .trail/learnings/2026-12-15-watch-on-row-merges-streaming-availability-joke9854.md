---
title: "Watch on row merges Streaming Availability into TMDB's list"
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
- With a Streaming Availability key, the detail page's Watch on row is TMDB's providers merged with the API's options (`api/details_screen.py` `_watch_on`, `_streaming_offers`). TMDB tiles that match get the title's https link, price ("Rent 3.99 EUR · Buy 9.99 EUR"), best quality and leaving date; services only the API lists are appended (add-ons named "<Add-on> <Service> Channel"). TMDB-only tiles (Timvision, CHILI) keep the search link or TMDB's page.
- Quota: the sections request asks once per title and country (cached 7 days, key `streaming_availability_v2_*`). The shell never calls the API (`allow_network=False`): before an answer is cached its tiles go through `/watch-link/`. The web page prefers `sections.watch_on` over `shell.watch_on`.
- `watch_on.listed_by` ("tmdb" | "streaming_availability") drives the credits: "via Streaming Availability · JustWatch" when merged (TMDB's terms still need the JustWatch credit), "via JustWatch" otherwise.
- Poster status: one component (`lib/home/StatusChip.svelte`, class `ct-status-badge`) — the Library's filled circle, top-left — on Library, Home and detail rows. On Library cards the ⋯ menu and Next ep pill moved to the top-right. The Home In Progress card's ✓ mark-watched button is separate and unchanged.

## Tried and ruled out
- Naming the new field `source`: drf-spectacular's enum collision with the existing SourceEnum renamed it to Source2d1Enum and failed `--fail-on-warn`; an ENUM_NAME_OVERRIDES entry for the new enum did not stop the rename. Hence `listed_by`.

## Watch out
- "X Amazon Channel" / "X Apple TV Channel" match only the API's add-on options on that host (`streaming_availability.matches`), never the host's own subscription.
- A failed lookup caches a "failed" marker for an hour, distinct from `[]` (the API has no services), so a failure keeps TMDB's row and credit.
- The detail API already runs in `credentials.current_user_scope`, so a personal key works; tests cover it with `credentials.set_user`.
