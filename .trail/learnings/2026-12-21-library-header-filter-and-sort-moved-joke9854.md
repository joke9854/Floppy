---
title: "Library header: Filter and Sort moved beside Status"
author: Joke9854
date: 2026-12-21
branch: CineTrack-API
touches:
  - src/api/contracts/openapi-full.yaml
  - src/api/fork_views_users.py
  - src/api/tests/test_fork_users.py
  - web/src/lib/api/schema.d.ts
  - web/src/lib/collection/collection.css
  - web/src/lib/library/LibraryCard.svelte
  - web/src/lib/library/library.css
  - web/src/lib/shell/NavLink.svelte
  - web/src/lib/shell/Shell.svelte
  - web/src/lib/shell/ShellHost.test.svelte
---

## Decided
- User's follow-up (2026-12-21) to the Library header: Filter and Sort sit right after Status in the types row, with 32 px between the count and that row and 24 px above the posters. Search, Grid / Table and View settings stay beside the title. This replaces where the earlier note of the same day put Filter and Sort.
- The types bar scrolls down to 240 px, then the row wraps; without that floor Music's Artists / Albums / Tracks squeeze it to nothing on tablets.

## Watch out
- On phones everything is one flex row ordered with `order`; .ct-toolbar-end needs order 1 to stay after Filter and Sort.
