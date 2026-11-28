---
title: P4-M3a web Create Custom Entry and the API-type drift check
author: Joke9854
date: 2026-11-28
branch: CineTrack-API
touches:
  - ".impeccable/critique/2026-11-03T18-33-51Z__floppy-bingehub-stream.md"
  - web/src/lib/api/schema.d.ts
---

## Decided
- The web Create page posts the Django form itself (`POST /create`, with `@helpers.answers_json` under `@require_http_methods`). It sends every field the Django page posts, including the ones `x-show` hides, and dates as plain YYYY-MM-DD, so the server's date handling doesn't change.
- `parent_tv_matches` / `parent_season_matches` in `app/views.py` are shared by the Django search views and `GET /api/v1/create/parents/`. The API lives under `create/`, which keeps it clear of `search/<media_type>`.

## Watch out
- CI's "API types match the contract" step regenerates `web/src/lib/api/schema.d.ts` from `openapi-full.yaml` and fails on any diff. Run `npm run api:types` every time you regenerate the schema. M1 and M2 missed this; it was caught before the push.
- The Vite dev server only proxies the Django paths listed in `vite.config.ts`. A new Django form the web posts to (`/create`) 404s locally until it is added there. Production is one origin behind nginx.
- A season saved as Completed moves its show's status (`Season.save`). A manual show can read Completed after its season is created; that's server behaviour, not the web form.
- In the in-app browser, clicks on refs can land in the wrong field on long forms. Set values with form_input or JS and check what landed before submitting.
