---
title: Web Episode ordering page (P4-P1)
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
  - src/app/episode_order_views.py
  - web/scripts/check-budgets.js
  - web/src/lib/api/schema.d.ts
  - web/src/lib/shell/nav.spec.ts
---

## Decided
- P4-P (2026-11-30) moves the last Django pages to the web; the plan and the kept list (OAuth device pages, Stremio configure, Discover debug, /admin/) are in docs/plans/p4-screens.md.
- Episode ordering is a full web page at /next/tv/<id>/episode-ordering, not a dialog: a preview lists every viewing with a multi-select of the order's episodes.
- Choices come from GET /api/v1/tv/<id>/episode-ordering/screen/ (scope NEVER), built from app.episode_order_views.owned_tv and available_orders. Preview and Apply post the Django form (app.episode_order_views.episode_ordering_settings), which answers JSON when Accept is application/json: {saved, preview}, {saved, message} or {saved: false, error}. HTML posts are unchanged.
- The show page's link goes through detailHref; WEB_DETAIL has /tv/<id>/episode-ordering.

## Tried and ruled out
- answers_json for this view: it drops the view's error text (the view renders, it queues no message), so the view answers JSON itself.

## Watch out
- A preview fetches every season from TMDB/TVDB and can take 20+ s on a long show; the page shows a loading line.
- Some TMDB episode groups come back with 0 episodes on the Django page too (Friends "Aired Order"); not a web bug.
- Tests must mock app.episode_order_views.available_orders / selected_order: both call providers.
