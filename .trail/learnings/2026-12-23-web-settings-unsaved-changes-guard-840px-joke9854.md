---
title: "Web Settings: unsaved-changes guard, 840px column, container grids"
author: Joke9854
date: 2026-12-23
branch: CineTrack-API
touches:
  - src/api/contracts/openapi-full.yaml
  - src/api/details_screen.py
  - src/api/fork_views_users.py
  - src/api/home_screen.py
  - src/api/scopes.py
  - src/api/search_screen.py
  - src/api/settings_preferences_screen.py
  - src/api/tests/test_detail_public_api.py
  - src/api/tests/test_detail_screen_api.py
  - src/api/tests/test_fork_users.py
---

## Decided
- The whole Settings page (title, 220px nav, column) is capped at 1156px and centred, so the content column is 840px. 932px barely changed anything on a 1440px screen; 760px squeezed the four Import and status icon columns.
- Grids inside Settings count their columns with `@container settings` (the column's width), not with viewport media queries: at 1024px the column is only about 620px wide.
- Leaving with unsaved edits asks first: `LeaveGuard.svelte` holds the one `beforeNavigate`, pages register with `trackUnsaved` / `trackEdits` (`unsaved.svelte.ts`).
- Clearer English wording for preference fields is applied by the API only in English (`_english`, `_heading` in `settings_preferences_screen.py`), so Django's translations keep working.

- The save bar shows only while something is unsaved, then 2.5 s of "updated". It is hidden with `visibility`, not removed, so its place stays reserved and nothing jumps; its `role=status` text sits outside it so screen readers still hear it.

## Tried and ruled out
- Integration panels as shallow `pushState` entries: SvelteKit does not call `beforeNavigate` for Back between them, so edits were lost without a question. They are real `goto` navigations now.
- Stretching the last odd preference across both columns: it made one select twice as wide as the rest.

## Watch out
- `.ct-settings-page` is a size container. Check hints, dialogs and the sticky save bar when changing it.
- In a full-page screenshot the sticky save bar sits over the middle of the page. That is the screenshot, not a bug.
- The authenticator QR on Account is not always there yet when a screenshot is taken.
