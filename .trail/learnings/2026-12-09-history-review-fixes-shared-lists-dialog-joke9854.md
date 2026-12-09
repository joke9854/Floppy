---
title: "History review fixes: shared lists dialog per row, PickMenu filter dropdowns"
author: Joke9854
date: 2026-12-09
branch: CineTrack-API
touches:
  - src/api/contracts/openapi-full.yaml
  - src/api/history_screen.py
  - src/api/library_screen.py
  - src/api/list_detail_screen.py
  - src/api/tests/test_history_screen_api.py
  - src/api/tests/test_library_api_parity.py
  - src/api/tests/test_list_page_api.py
  - src/lists/views_recommendations.py
  - web/scripts/check-budgets.js
  - web/src/lib/api/schema.d.ts
---

## Decided
- History (2026-12-09 review) follows the other revised pages where the old Django look clashed: the type bar stays the Library/Discover segmented bar (no icons, grey selection), row icons stay the Library card's (pencil, list-plus, history) but get the old round grey backgrounds. Width is the site-wide 1536px container with 16px phone margins.
- Add to custom lists opens the shared Lists dialog (lib/discover/ListsDialog.svelte) from a per-row `lists_url` (lists_modal) in the History screen API; the page-wide `lists` choices and the native select are gone.
- Filter History uses the shared Dialog (sheet + closeLabel) and lib/history/PickMenu.svelte: an inline dropdown with checks, multi for Media type, single with a search box for Genre and Implied Genre. Its panel opens in flow (not absolute) so the scrolling dialog never clips it.
- The filter button is the old round blue button with a red count badge, placed where the Stats page keeps its round button (104px above the phone bar).

## Tried and ruled out
- An absolute dropdown panel inside the dialog: the dialog scrolls (overflow-y auto), so the last fields' panels were clipped.

## Watch out
- On phones the row hides the history button (as Django) so episode titles fit, and the month bar shrinks to stay on one row.
- The type bar still scrolls sideways on tablets, same as Library and Discover.
