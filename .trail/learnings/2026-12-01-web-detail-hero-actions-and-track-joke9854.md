---
title: Web detail hero actions and Track dialog from the design review
author: Joke9854
date: 2026-12-01
branch: CineTrack-API
touches:
  - src/api/contracts/openapi-full.yaml
  - src/api/details_screen.py
  - src/api/episode_screen.py
  - src/api/tests/test_detail_screen_api.py
  - src/api/tests/test_episode_screen_api.py
  - src/app/metadata_sync_views.py
  - src/app/save_views.py
  - src/app/tag_views.py
  - src/app/tests/views/test_ct_detail.py
  - src/app/tests/views/test_tags.py
---

## Decided
- The detail hero's status menu, rating, "+" lists and more menu use Django's own endpoints: media_status (now @helpers.answers_json), update_media_score / update_episode_score, lists_modal, tags_modal (new JSON branch), tag_item_toggle, tag_create, sync_metadata (now @helpers.answers_json). The shell API carries them as `tracking`; the episode API as `tracking` plus `poster`.
- Site-wide content width is 1536px (old Tailwind `container`), not 1400px.
- Track dialog: 72rem with a side tab column from md up; phones keep the sheet with top tabs. Dates are one control (native input, clear, Shortcuts menu). Notes use NotesEditor with a small escaped Markdown renderer (lib/track/markdown.ts), no new dependency.
## Tried and ruled out
- Sampling the poster accent from the visible poster URL: the browser reuses its non-CORS cached copy and the canvas load fails on phones. Sample TMDB's w92 copy (same key as Django's posterAccent.js), retry once with a query string.
## Watch out
- SvelteKit's server fetch drops Accept-Language; hooks.server.ts now forwards it, or Django has no Watch on region.
- The detail and episode pages sit at 119/120 kB: HeroActions, RatingChip and posterAccent load lazily with placeholders.
- New Django paths used from the web need entries in web/vite.config.ts's dev proxy list (production nginx sends them to Django already).
