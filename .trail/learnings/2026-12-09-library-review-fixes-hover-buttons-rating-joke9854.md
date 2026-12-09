---
title: "Library review fixes: hover buttons, rating, empty state, toolbar row"
author: Joke9854
date: 2026-12-09
branch: CineTrack-API
touches:
  - src/api/contracts/openapi-full.yaml
  - src/api/library_screen.py
  - src/api/tests/test_library_api_parity.py
  - web/src/lib/api/schema.d.ts
  - web/src/lib/library/CardMenu.svelte
  - web/src/lib/library/LibraryCard.svelte
  - web/src/lib/library/ViewMenu.svelte
  - web/src/lib/library/lazy.ts
  - web/src/lib/library/library.css
  - web/src/lib/library/menu-strings.ts
---

## Decided
- Library cards: desktop (hover: hover) gets the old page's three round hover buttons (CardActions.svelte, lazy via lazy.ts cardActions on first mouse hover or focus); touch screens keep the "⋯" CardMenu. Both share editTracking in lib/library/track.ts.
- Card `rating` (user's score in their scale, "" when unrated/hidden) and screen `empty` ({tracked, title, text, browse_label, browse_url}, null when results exist) come from api/library_screen.py, using the Django template's own msgids. `tracked` is an exists() on the type's model, run only when the page is empty.
- Toolbar: Search/Filter/Sort beside the tabs, Columns/Grid-Table/View settings in .ct-toolbar-end (margin-left:auto). ≥768px the bar wraps instead of squeezing (search min 180px). Phone: search flex 1 1 40px and 6px gaps keep grid view on one row; table view wraps the end group.
- Failed covers lazy-load ArtBlank via fadeIn's onbroken callback.
- Person page "View in History" uses detailLink, so it opens /next/history in place; the History API already honours person_source/person_id.

## Watch out
- Library page budget is 119.3 of 120 kB: anything new on the card or page must load lazily.
- Tests run in a hover-capable browser, so the "⋯" menu is display:none there; the spec injects a style to simulate touch.
