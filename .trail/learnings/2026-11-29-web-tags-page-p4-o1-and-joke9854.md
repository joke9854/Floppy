---
title: Web Tags page (P4-O1) and the arm64 Docker build hang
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
  - src/app/tag_views.py
  - web/scripts/check-budgets.js
  - web/src/lib/api/schema.d.ts
  - web/src/lib/details/link.ts
---

## Decided
- The web Tags page reads GET /api/v1/tags/screen/ (web-only, scope NEVER), not the public GET /api/v1/tags/: that one has no per-type breakdown and lives in the public contract. Both the Django page and the screen use app.tag_views.tag_index_rows, so the sorts and the linkable-types filter stay identical.
- Tag chips go through details/link.ts genreLink: it maps any Django /medialist/<type>?<query> to the web Library, and the Library already reads ?tag=.
- Delete posts to Django's tag_delete (no item_id answers an empty 200, so response.ok is enough; no answers_json needed). /tag_delete had to join the Vite dev proxy list.
- Chips show the readable type ("TV Show"); Django title-cases the stored value ("Tv").

## Tried and ruled out
- The Docker Image run for dcfcd1da8 sat 6 hours in the arm64 `npm run build` (vite "transforming...") and was cancelled at the job limit; a plain re-run passed. It was a QEMU emulation hang, not the code. The build job has no timeout-minutes, so a hang burns 6 hours.

## Watch out
- In the dev server the first open of a LazyDialog compiles Dialog.svelte, so a click in the first second or two seems to do nothing. Retry before debugging.
- Browser-pane coordinate clicks on dialog buttons can land on the backdrop and close the dialog; click the button element through JS instead.
