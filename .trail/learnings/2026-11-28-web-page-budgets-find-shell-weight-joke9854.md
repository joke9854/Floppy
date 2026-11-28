---
title: "Web page budgets: find shell weight with a sourcemap build, load tap-opened dialogs lazily"
author: Joke9854
date: 2026-11-28
branch: CineTrack-API
touches:
  - docs/plans/floppy-v2.md
  - docs/plans/p4-screens.md
  - src/app/search_views.py
  - web/src/lib/ui/LazyDialog.svelte
  - ".impeccable/critique/2026-11-03T18-33-51Z__floppy-bingehub-stream.md"
---

## Decided
- The shell's phone sheets imported bits-ui's Dialog statically, so every /next page carried it (~4 kB gzip with its shared chunks). `web/src/lib/ui/LazyDialog.svelte` (same props as Dialog.svelte) fetches Dialog on first open; the shell, the detail page and MediaHero use it. List went 115.0 -> 111.8 kB. Use LazyDialog for any new dialog opened by a tap.
- A page that keeps a static `Dialog.svelte` import while the shell goes lazy can grow (~0.4 kB from the re-split): switch those pages too, then re-measure every page.
- LazyDialog resets `open` when the import fails, so a later tap can retry.

## Tried and ruled out
- Lazy-loading only the shell's DropdownMenu: Library and List use bits-ui menus statically, so the menu/popper chunks stay on those pages anyway.

## Watch out
- To attribute chunk weight, build with `npx vite build --sourcemap` and sum `sourcesContent` per chunk's .map. That build adds a sourceMappingURL comment to every file and inflates `npm run budgets` by about 1 kB, so rebuild normally (`npm run build`) before reading budgets.
- Don't import `#lib/library/lazy.ts` from the shell: Vite attached library.css to that chunk.
- bits-ui moves focus into a dialog after its open animation; check focus a moment after opening, and use real key presses (synthetic keydown Escape is ignored).
