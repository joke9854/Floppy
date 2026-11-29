---
title: "Web Collection page (P4-O2): class collisions and shared dialog CSS"
author: Joke9854
date: 2026-11-29
branch: CineTrack-API
touches:
  - docs/plans/floppy-v2.md
  - docs/plans/p4-screens.md
  - src/api/contracts/openapi-full.yaml
  - src/api/fork_urls.py
  - src/api/fork_views_details.py
  - src/api/scopes.py
  - src/app/collection_views.py
  - web/scripts/check-budgets.js
  - web/src/lib/api/schema.d.ts
  - web/src/lib/discover/ListsDialog.svelte
---

## Decided
- The web Collection page reads GET /api/v1/collection/screen/ (web-only, scope NEVER). Django's collection_list and the screen share app.collection_views.collection_list_context, so filters, sorts, paging (a too-high page answers the last one) and the partial badge stay identical. The public GET /api/v1/collection/ is untouched.
- Serializers are named CollectionScreen*; a bare `CollectionEntry` schema name is too generic next to the public collection API.
- The page edits nothing, as Django's: cards open the Track dialog (episode cards also link their history) and the Lists dialog. The Track dialog has a Collection tab only for single episodes (D5), so don't describe it as the place to edit any entry.

## Tried and ruled out
- Page classes named ct-collection__*: the Track dialog's CollectionTab (track.css) already owns .ct-collection__grid, and once the dialog loads, its rule turned the page grid into one or two huge columns. Page classes are now ct-collection-page__*.

## Watch out
- SvelteKit keeps loaded CSS for the whole session, so a class name in a lazily loaded component's CSS can restyle a page loaded earlier or later. Before naming a page's classes, grep src/lib for the prefix.
- The Lists dialog's styles lived in discover.css, so the dialog was unstyled outside Discover. They are now in lib/discover/lists-dialog.css, imported by ListsDialog.svelte, with its empty state renamed ct-lists-dialog-empty (lists.css owns .ct-lists-empty).
- The web has no prettier config or dependency: `npx prettier --write` rewrites files with double quotes and spaces. Use --use-tabs --single-quote --print-width 120 --trailing-comma none, or leave formatting alone.
