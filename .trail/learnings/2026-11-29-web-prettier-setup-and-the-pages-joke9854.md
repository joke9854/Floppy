---
title: Web prettier setup and the pages still on Django after P4-O
author: Joke9854
date: 2026-11-29
branch: CineTrack-API
touches:
  - ".impeccable/critique/2026-11-03T18-33-51Z__floppy-bingehub-stream.md"
  - docs/plans/p4-screens.md
---

## Decided
- The web is formatted with prettier 3.10.1 + prettier-plugin-svelte 4.2.0 (`web/.prettierrc`: tabs, single quotes, width 120, no trailing commas). `npm run format` / `npm run format:check`; CI's web job runs the check. The one-off reformat is in `.git-blame-ignore-revs`.
- `endOfLine: "auto"`: with core.autocrlf=true, Windows checkouts are CRLF while the repo stores LF; prettier's default "lf" would fail format:check locally.
- `.prettierignore` skips `src/lib/api/schema.d.ts`: CI regenerates it with openapi-typescript and diffs it byte for byte.
- Audit of all 408 Django routes vs web routes: the remaining Django pages are listed in docs/plans/p4-screens.md ("Audit after P4-O").

## Watch out
- After prettier rewrites a CRLF checkout to LF, git shows the file as modified with an empty diff; `git checkout -- <file>` restores it.
- The Django v2 detail hero dropped `detail_title_block.html`, which held the only "Episode ordering" link; the web show page now links it via `episode_ordering_url`.
- A stopped background `vitest run` leaves node processes holding the browser port; later runs then time out in component tests. Kill the orphan before re-running.
