---
title: The Docker smoke test greps web page markup
author: Joke9854
date: 2026-12-22
branch: CineTrack-API
touches:
  - ".github/workflows/docker-image.yml"
  - ".impeccable/critique/2026-11-03T18-33-51Z__floppy-bingehub-stream.md"
---

## Decided
- The "Run and restart test image" step in docker-image.yml looks for `class="ct-library-head"` in the Library page (was `ct-library-bar`, removed with the new header in b43bef503, which failed the build and skipped publishing the image).

## Watch out
- Before renaming or removing a class or data-testid in web/src, run `git grep <name> -- .github`: the local unit, build and e2e checks do not cover this step.
- `grep -q` fails that step without a message; find the line by the last echo that did print.
