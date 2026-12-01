---
title: Design review fixes for Home and Discover on the web
author: Joke9854
date: 2026-12-01
branch: CineTrack-API
touches:
  - src/api/tests/test_discover_screen_api.py
  - src/app/discover_views.py
  - web/src/lib/discover/ListsDialog.svelte
  - web/src/lib/discover/discover.css
  - web/src/lib/discover/lists-dialog.css
  - web/src/lib/home/Row.svelte
  - web/src/lib/home/home.css
  - web/src/lib/shell/Shell.svelte
  - web/src/lib/shell/shell.css
  - web/src/lib/strings.ts
---

## Decided
- Pre-P5 design review compares each /next page with its Django page (desktop attached + floating sidebar, phone), including menus, dialogs, toasts and CTAs; the user picks fix or keep per difference.
- Kept new: top spacing on every page, sidebar icons, uppercase section labels, 38px attached rows, Discover card hover/phone actions, grey bottom toast, poster sizes. Took old: blue active sidebar item and avatar (--color-avatar), account divider, Home section gaps (16/32px), 16px phone side margins, Discover row headings 20/22px, 36px hero-to-row gap.
- Discover Hide/Add to Planning/Undo answer at once (SvelteSet of removed keys filters rows and hero) and invalidate('floppy:discover') runs behind; the reload rebuilds rows and took ~36s locally.
- Django no longer saves the Hidden view as last_discover_type (_save_last_discover_type); a saved "hidden" opens All.
- Shared Row has mouse-only page arrows centred on the card art (--ct-row-art-middle); Dialog has an opt-in closeLabel (× and text-xl heading), used by the lists dialog.

## Tried and ruled out
- Fitting the floating rail by shrinking only the list: Django's rail fits at 900px only because its search icon is 20px and it overflows the screen; the web needs 38px compact rows, 8px rail gaps and hairline group dividers, plus 34px rows in the wide floating state under 960px tall.

## Watch out
- The throwaway Django and the web share one DB: a Hide on one side changes the other's screenshots; undo or unhide before comparing.
- Vitest browser tests need VITEST_BROWSER_PORT on this Windows machine (63315 is reserved).
- getByText matches substrings: a card title also matches the toast that quotes it; use exact: true.
