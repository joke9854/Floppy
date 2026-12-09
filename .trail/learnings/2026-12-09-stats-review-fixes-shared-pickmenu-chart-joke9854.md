---
title: "Stats review fixes: shared PickMenu, chart options, API icons and hints"
author: Joke9854
date: 2026-12-09
branch: CineTrack-API
touches:
  - src/api/contracts/openapi-full.yaml
  - src/api/history_screen.py
  - src/api/library_screen.py
  - src/api/list_detail_screen.py
  - src/api/statistics_overviews.py
  - src/api/statistics_screen.py
  - src/api/tests/test_history_screen_api.py
  - src/api/tests/test_library_api_parity.py
  - src/api/tests/test_list_page_api.py
  - src/api/tests/test_statistics_screen_api.py
---

## Decided
- PickMenu moved from lib/history to lib/ui/PickMenu.svelte with its own pick-menu.css (.ct-pick-field, .ct-pick*). `required` drops the "none" row (Statistics preferences); `noMatches` is a prop. History's FilterSheet imports it from #lib/ui.
- StackedBars options are opt-in (integer, labelEvery, slant, counts) because it also draws Played Hours (one bar per day) and the overview charts. Axis steps come from charts.ts niceScale (1/2/5 x 10^n, about six steps, top = first step over the data).
- Durations use charts.ts durationLabel(hours, screen.preferences.duration_format), a port of stats_utils._format_hours_minutes / _format_long_units. API hours have 2 decimals, so minutes round back exactly.
- The Stats API now sends `icon` on consumption metrics and bonuses (clock, gamepad, book-open, repeat, checkmark) and `hint` on overview charts and lists (the game section's info notes). "Top N Authors/Artists/..." becomes "Top Authors" when N is 0 (_top in statistics_overviews.py).
- Type colours: charts.ts TYPE_COLOR (date-range.js MEDIA_TYPE_VISUALS). Type icons: MEDIA_ICONS from #lib/shell/nav.ts, the same icons as the sidebar.
- Overview cards: an odd chart count leads with the yearly chart across both columns, drawn at width 1040 (the SVG scales to the card, so a 360-wide chart blows up its text).

## Watch out
- The Django preview does not reload API code: restart django-throwaway after editing src/api, or new fields read as missing.
- The x in the game "Most Played" hint is the page's own msgid; it carries a noqa for ruff RUF001.
