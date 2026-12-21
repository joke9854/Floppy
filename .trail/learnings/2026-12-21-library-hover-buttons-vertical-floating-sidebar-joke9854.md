---
title: "Library hover buttons vertical, floating sidebar opens sideways only"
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
- User's choice (2026-12-21): the Library's hover buttons run down the poster's top-right corner like Home's and Discover's (32 px, 6 px apart, no dark scrim). `.ct-card-actions` in styles/toolbar.css is shared, so Collection and list pages changed with it.
- With a mouse the Next ep pill sits under the status badge (top 44 px, left 8 px), as the buttons took its corner.
- The floating sidebar keeps every part's height and icon position when it opens (shell.css, last block): the "You" label stays a hairline there. Labels show only in the attached sidebar.

## Tried and ruled out
- Matching only the rail's total height: rows still moved under the pointer. Compare each part's height and icon centre in both states.

## Watch out
- `.ct-library-card > a` also matches the Next ep pill, which is a link in the card: it broke the pill's arrow and focus ring until excluded with :not(.ct-next-ep).
