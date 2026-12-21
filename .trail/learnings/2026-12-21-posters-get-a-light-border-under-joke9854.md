---
title: Posters and stills get the accent border under the pointer
author: Joke9854
date: 2026-12-21
branch: CineTrack-API
touches:
  - src/api/contracts/openapi-full.yaml
  - src/api/fork_views_users.py
  - src/api/tests/test_fork_users.py
  - web/src/lib/api/schema.d.ts
  - web/src/lib/collection/collection.css
  - web/src/lib/home/row.svelte.spec.ts
  - web/src/lib/library/LibraryCard.svelte
  - web/src/lib/library/library.css
  - web/src/lib/search/search.css
  - web/src/lib/shell/NavLink.svelte
---

## Decided
- User's request (2026-12-21/22): art under the pointer gets a 2 px `--color-accent` border: posters, Home's In progress cards, linked actor photos, season covers and episode stills. Shared rule in styles/screen.css, drawn as an outline inside the art; In progress cards, season covers and the episode strip draw their own.
- Season covers are 140 px wide (112 px on phones), up from 92.
- `.ct-row` has 4 px of top room (taken back with a negative margin): the row clipped the 3 px hover lift, which cut the border's top edge.

## Tried and ruled out
- White at 65%: the user preferred the site's blue.

## Watch out
- An outline is painted under transformed children: the In progress card's zoomed art hid it, so that card uses ::after. Computed style said it was there; only a screenshot showed it was not.
- Hover the card, not `.ct-poster-link`: the quick buttons sit outside the link, so the border would vanish over them.
