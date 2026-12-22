---
title: "Home In Progress card: times on a progress bar, check place is a setting"
author: Joke9854
date: 2026-12-22
branch: CineTrack-API
touches:
  - src/api/contracts/openapi-full.yaml
  - src/api/fork_views_users.py
  - src/api/home_screen.py
  - src/api/settings_preferences_screen.py
  - src/api/tests/test_home_screen_api.py
  - src/api/tests/test_settings_j2_api.py
  - src/app/home_sections.py
  - src/users/models.py
  - src/users/views.py
  - web/src/lib/api/schema.d.ts
---

## Decided
- The card's thin line became a glass bar holding the times: the episode's length (or what is left of it once started), then "20 left · 16h 40m". Based on a screenshot the user liked.
- The check sits beside the title (default) or on the picture. The user asked for both, so it is `User.progress_card_layout` (title / picture), in Settings > Preferences > Display & Layout.
- `time_left` in GET home/sections/ is now the whole show's time; it used to read `time_left_display`, which Home never sets. `episodes_left` is sent even when an episode is part-watched.
- An episode stored under its show's own title (Floppy's fallback when it never got the name) sends no title.

## Tried and ruled out
- Time beside the title with no bar: no room for the episode length, and the time changed meaning once an episode was started.
- `media.time_left`: with no stored runtime at all it falls back to a default length. Home shows no total instead of a made-up one.

## Watch out
- Home's sections are cached with their media: bump the key in `_sections_cache_key` when ContinueEntry gains fields, and drop `_episode_runtime_index` after use.
- Vitest has no Tailwind `sr-only`, so hidden text takes room there; use toBeInTheDocument beside it.
