---
title: "Web Monthly recap and collaborator search (P4-O3, O4a)"
author: Joke9854
date: 2026-11-29
branch: CineTrack-API
touches:
  - ".impeccable/critique/2026-11-03T18-33-51Z__floppy-bingehub-stream.md"
  - docs/plans/p4-screens.md
---

## Decided
- The Monthly recap page reads GET /api/v1/statistics/recap/screen/ from app.statistics_views.build_recap, shared with the Django view. Save image is a TypeScript port of static/js/statisticsRecap.js (lib/statistics/recap.ts): same 1080x1350 canvas, share sheet on touch, download elsewhere.
- The collaborator search (GET /api/v1/lists/collaborators/search/) matches Django's select2 picker: username__icontains over all users from one character; the signed-in user is left out, at most 20, ordered by Lower(username) so SQLite and Postgres agree.

## Watch out
- Locally the recap says "Still counting" forever: day caches are built by a Celery task and the throwaway setup has no worker. Run app.tasks.build_statistics_days_task(user_id, "YYYY-MM-01", "YYYY-MM-DD") once in a script (the local cache is file-based, so the server sees it).
- View-only lists (O4b) are not a UI-only change: Django draws a viewer's cards from the owner's tracking and the owner's notes only with include_notes. See the O4b findings in docs/plans/p4-screens.md before building.
