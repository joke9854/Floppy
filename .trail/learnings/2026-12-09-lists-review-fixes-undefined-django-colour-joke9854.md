---
title: "Lists review fixes: undefined Django colour names, list page budget"
author: Joke9854
date: 2026-12-09
branch: CineTrack-API
touches:
  - src/api/contracts/openapi-full.yaml
  - src/api/library_screen.py
  - src/api/list_detail_screen.py
  - src/api/tests/test_library_api_parity.py
  - src/api/tests/test_list_page_api.py
  - src/lists/views_recommendations.py
  - web/src/lib/api/schema.d.ts
  - web/src/lib/library/CardMenu.svelte
  - web/src/lib/library/LibraryCard.svelte
  - web/src/lib/library/ViewMenu.svelte
---

## Decided
- Lists page and list page were brought back to the Django layout (2026-12-09 review): switch-card list form at 600px with a sticky footer (Dialog `medium`), import dialogs with intro text, Cancel and ×, Edit Item Order inside the sort menu, a grid/table segmented switch, type filter labels in the plural (API `media_types` uses media_type_readable_plural), "16% complete" tooltip as a button with a CSS ::after tip.
- A smart list's toolbar outside edit mode renders SmartRules with `compact` (search, types, statuses only); those controls save the rules, as on the Django page.
- tokens.css now aliases Django's colour names: --color-text-muted, --color-border, --color-warning-text. They were used in 67+ places (Lists, Discover, Settings, Stats, profile, episode order) but never defined, so "muted" text rendered white.

## Tried and ruled out
- Keeping the list form and import styles in lists.css: the list page eagerly loads lists.css, which pushed it over 120 kB. They live in list-form.css, imported by ListForm, ImportDialog and ListRecommendations.
- Icons on Select Items and Edit Smart Rules: each lucide icon is its own file; with them the list page was 120.1 kB.

## Watch out
- List page is at 119.8 / 120 kB. Anything new there must load lazily.
- Before trusting a var(--color-…) in a ported stylesheet, check it exists in lib/styles/tokens.css.
