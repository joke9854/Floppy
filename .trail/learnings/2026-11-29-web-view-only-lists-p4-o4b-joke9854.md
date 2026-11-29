---
title: Web view-only lists (P4-O4b) and whose data a list viewer sees
author: Joke9854
date: 2026-11-29
branch: CineTrack-API
touches:
  - ".impeccable/critique/2026-11-03T18-33-51Z__floppy-bingehub-stream.md"
---

## Decided
- Another user's public list opens on the web view-only (`is_public_view` in `build_list_detail_context`). Private lists of others stay 404; signed-out visitors and share-view stay Django.
- A viewer's cards come from the owner's tracking (`media_user`), so the payload must not carry the owner's row ids: `_viewer_card` in `api/list_detail_screen.py` nulls `track.instance_id`, blanks `next_episode_url` (worked out from the owner's progress) and points the title at Django's `?public_view=1&public_list=<ref>` detail view, as `media_card.html` does.
- Editor-only URLs are blanked server-side, not just hidden. Activity and Recommendations are editor-only views (`user_can_edit`) even though Django's viewer menu links them. `list_detail_columns` only needs `user_can_view`, so the column menu stays for viewers.
- A viewer's smart list sends the summary only (`_summary_only`): no saved rules, builder options or save URL.

## Watch out
- `_Table.cells` renders cell templates with its own Context: anything a cell template reads (here `show_public_notes`) must be passed in, or the template default applies. The list table includes `media` columns, Notes included.
- `strip_tags` keeps HTML escapes; `_cell_text` and `_sort_detail` now `html.unescape` their text (the web escapes text itself).
- The List page is at 113.8 of 115 kB: gate existing markup on `list.can_edit` rather than adding components.
