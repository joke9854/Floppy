---
title: "Detail backdrop waits for fanart.tv, and card options live in Settings > Appearance"
author: Joke9854
date: 2026-12-22
branch: CineTrack-API
touches:
  - src/api/contracts/openapi-full.yaml
  - src/api/details_screen.py
  - src/api/settings_preferences_screen.py
  - src/api/settings_screen.py
  - src/api/tests/test_settings_screen_api.py
  - src/app/tests/test_fanart.py
  - src/users/views.py
  - web/src/lib/api/schema.d.ts
  - web/src/lib/details/EpisodeRow.svelte
  - web/src/lib/details/sections.css
---

## Decided
- `api.details_screen._backdrop` returns None while fanart.tv has not been asked about the title (`ct_fanart` is None, not `{}`). The web page keeps the first backdrop it gets (`shell.backdrop ?? sections.backdrop`), so a cached TMDB backdrop in the shell stayed for good on a title's first visit. The sections ask fanart.tv and bring its background, or TMDB's when it has none.
- Settings > Appearance holds what cards look like: mobile grid, In Progress cards, card subtitles, progress bar, title display. Preferences keeps formats, language, sorting and behaviour.
- Both forms save those five through `users.views._update_card_look`: a field left out, or an unknown value, keeps what is stored, so a Preferences save cannot undo Appearance.
- A bigger episode picture is for desktop only (1024 px and up, 192 px wide). Phones keep 80 px and tablets 112 px; the user asked for that.

## Tried and ruled out
- Letting the page prefer `sections.backdrop` over the shell's: the TMDB picture would show first, then change.
- 120 px episode pictures on a phone: most titles were cut off, and two-line titles made the rows uneven.

## Watch out
- `ct_fanart` has three answers: None (not asked yet), `{}` (no key, or nothing there) and the art. `or {}` hides the difference.
- `--ct-ep-still` in details/sections.css sets the picture, the overview's indent and the skeleton's height; `sizes` in EpisodeRow.svelte must follow it.
