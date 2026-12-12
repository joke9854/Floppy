---
title: Comic issue web page on /next
author: Joke9854
date: 2026-12-12
branch: CineTrack-API
touches:
  - docs/plans/floppy-v2.md
  - web/src/lib/paths.spec.ts
  - web/src/lib/paths.ts
  - web/src/routes/login/+page.svelte
  - web/vite.config.ts
  - ".impeccable/critique/2026-11-03T18-33-51Z__floppy-bingehub-stream.md"
  - web/src/lib/auth/returns.ts
  - src/api/issue_screen.py
  - web/src/lib/server/public.ts
---

## Decided
- Comic issues get a dedicated SvelteKit route `details/[source]/comicissue/[id]/[[title]]` (static segment wins over `[type]`), not a branch in the generic detail page: keeps the Detail page budget (120.2/121 kB) untouched; the issue page has its own 121 kB budget entry (117.3 kB).
- Data comes from a web-only `GET /api/v1/details/comicissue/<source>/<id>/` (`src/api/issue_screen.py`, `IssueScreenView`), built on `build_media_details_context(..., "comicissue", ..., secondary=False)`; registered before the generic `details/<media_type>/...` route in `fork_urls.py`, mapped `{"GET": NEVER}` in `VIEW_SCOPES`.
- Mark Read opens the Track dialog (as Django), not the one-click `markWatched`. Collection section always shows for signed-in users (empty text + "+"), because the issue page has no More menu; `_owned` would hide it.
- Sidebar order comes from the `comic_issue` layout family in `users/appearance.py`.

## Tried and ruled out
- Previewing via the shared `django-throwaway` (8001): it runs `--noreload`, so new endpoints are missing until it restarts. Adding extra entries to the shared `.claude/launch.json` was refused by the permission classifier.

## Watch out
- Signed-out access to /next routes is allowlisted in `web/src/lib/server/public.ts`; a new public detail type must be added there too (it was not for comicissue as of 5fd7fc89c).
- Authors on the issue page stay empty: `authors_linked` is only filled for book/comic/manga in the secondary phase (Django's issue page shows none either).
- `detailLink` hrefs have no `/next` base under vitest.
