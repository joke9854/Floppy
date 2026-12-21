---
title: "Library header: title with tools, types and a status menu under it"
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
- User's choice (2026-12-21) after three mockups: search, filter, sort and layout sit beside the title; under it the type bar, then status as a "Status: All" menu beside the types (accent border while a status is picked). No status tabs any more.
- The Shows / Seasons switch is gone by request. Music's and Comics' own views (Artists / Albums / Tracks, Comics / Issues) stay, at the right end of the types row.
- DOM order is the wide layout's. Phones flatten the toolbar and the types row (display: contents) and use order: title, types, then status with the tools.

## Tried and ruled out
- Types in a menu on the title: the user wants the types always visible.
- Types beside the title, as Discover: 10 types scroll at 1280 px.

## Watch out
- With TV and TV Seasons both on, nothing in the web app links to /library/season now; the page still works by address.
- Running vitest beside svelte-check, headless Chromium and the dev servers makes random component tests time out at 15 s; rerun alone before blaming the change.
