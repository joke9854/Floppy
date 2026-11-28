---
title: P4-M3b/c list Add New Item and Recommend on the web
author: Joke9854
date: 2026-11-28
branch: CineTrack-API
touches:
  - ".impeccable/critique/2026-11-03T18-33-51Z__floppy-bingehub-stream.md"
---

## Decided
- The list's Add New Item and Add Recommendation are one web screen (`web/src/lib/listsearch/`) with a `mode`. The Django search and preview logic moved into `search_for_list` and `preview_for_list` (`lists/views_helpers.py`), which the Django views and `GET /api/v1/lists/<id>/search[/preview]/` share.
- Both submit views carry `@helpers.answers_json`. An "already in this list" or "already recommended" outcome comes back as `saved: true` with the info message, the same as the Django toast.

## Watch out
- A DRF `ChoiceField` named `mode` gets an enum component called `ModeEnum`, which collided with an existing one; drf-spectacular then renamed both. Use a CharField, or check the schema diff for `-` lines.
- SvelteKit 3's `goto` takes `replace` and `reset: false`. `replaceState`, `keepFocus` and `noScroll` are gone. Use `invalidateAll()` to reload a page's data.
- The local TMDB preview can take more than 6 s. Wait for the dialog's content rather than a fixed delay.
