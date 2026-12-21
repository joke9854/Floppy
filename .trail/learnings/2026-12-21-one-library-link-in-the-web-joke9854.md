---
title: "One Library link in the web sidebar, type bar on every width, Home-size grid"
author: Joke9854
date: 2026-12-21
branch: CineTrack-API
touches:
  - src/api/contracts/openapi-full.yaml
  - src/api/fork_views_users.py
  - src/api/tests/test_fork_users.py
  - web/src/lib/api/schema.d.ts
  - web/src/lib/library/LibraryCard.svelte
  - web/src/lib/library/library.css
  - web/src/lib/shell/NavLink.svelte
  - web/src/lib/shell/Shell.svelte
  - web/src/lib/shell/ShellHost.test.svelte
  - web/src/lib/shell/nav.spec.ts
---

## Decided
- User's choice (2026-12-21): the sidebar has one Library link (Shell.svelte) instead of an icon per media type; the Library page's type bar shows on every width. The link opens the type opened last: cookie `floppy_library` (LAST_LIBRARY_COOKIE in lib/shell/nav.ts), written by the shell and read by (app)/+layout.server.ts so SSR draws the right href.
- It is current on any /library/<type>, title page or typed search (`inLibrary`), as the phone bar's button.
- The Library and list grids follow Home's poster size: 160 px columns with 24 px gaps from 1024 px, stretched to end the row flush (user accepted the stretch); 140 px floor at 768-1023; on phones 3 or 2 across from `mobile_grid_layout`, now in GET user/sidebar/ and passed as layout data `mobileGrid`.
- The header's "N in progress" is the whole type's count, so it shows only when no search, status or filter narrows the list.

## Tried and ruled out
- Exactly 160 px posters: leaves a gap at the right edge of the grid.
- 160 px columns at 768-1023 px: three stretched 217 px posters.

## Watch out
- Route stylesheets stay loaded after client navigation, and hovering a link can load them. discover.css's `.ct-type-switch { display: flex }` overrode library.css's `display: none`, so the bar appeared only after visiting Discover. Give each screen its own class names (now `.ct-library-types`) or scope under the page's root.
- Two headless sign-ins at once against the throwaway Django can fail; run detail_shot-style scripts one at a time.
