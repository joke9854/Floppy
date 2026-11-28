---
title: P4-M2 web search palette and its bundle cost
author: Joke9854
date: 2026-11-28
branch: CineTrack-API
touches:
  - ".impeccable/critique/2026-11-03T18-33-51Z__floppy-bingehub-stream.md"
  - web/src/lib/search/palette.ts
---

## Decided
- The web palette reads `GET /api/v1/search/palette/`, built from `build_command_palette` in `app/search_views.py`, which the Django palette view now shares. With no `media_type`, the API falls back to the user's `last_search_type`, as the Django top bar's hidden input does.
- `paletteHref` (`web/src/lib/search/palette.ts`) maps Django paths: `/` -> Home, `/calendar`, `/medialist/<type>` -> `libraryHref`, everything else -> `detailHref`. Pages with no web screen stay Django links.
- The palette state lives in `palette.svelte.ts`. `openPalette()` imports `Palette.svelte` on first use and the shell renders `<palette.Palette />`. Ctrl/Cmd+K is always prevented; `/` is ignored while typing.

## Tried and ruled out
- Opening the palette from Discover through a window event, so the page doesn't import the module: Discover got bigger (115.08 kB), not smaller.

## Watch out
- Any lazy `import()` adds a `__vite__mapDeps` preload list. The palette loader cost every page about 1 kB.
- Check pages for components that still import `#lib/ui/Dialog.svelte` statically, which pulls bits-ui's dialog onto the page. Discover's ListsDialog did; switching it to LazyDialog freed about 4 kB. Others still do: PlaysDialog, SessionsDialog, RatingsGraph, the lists dialogs, PreferencesDialog.
- The in-app browser's key action sends an empty key for `/`. Test `/` by dispatching a KeyboardEvent.
- Windows reserves ports 63305-63404, so the vitest browser project fails with EACCES. Run it with `VITEST_BROWSER_PORT=51234`.
