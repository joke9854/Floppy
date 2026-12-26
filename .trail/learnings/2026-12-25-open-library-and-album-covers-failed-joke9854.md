---
title: Open Library and album covers failed on archive.org redirects
author: Joke9854
date: 2026-12-25
branch: CineTrack-API
touches:
  - ".github/workflows/docker-image.yml"
  - src/api/contracts/openapi-full.yaml
  - src/api/home_screen.py
  - src/api/tests/test_home_screen_api.py
  - src/app/cache_utils.py
  - src/app/home_sections.py
  - src/app/image_cache.py
  - src/app/tasks.py
  - src/app/tests/test_home_sections.py
  - src/app/tests/test_image_cache.py
---

## Decided
- About 18 Discover covers answered 404 on every visit. The covers exist: covers.openlibrary.org and coverartarchive.org answer with a redirect to archive.org and then to a *.archive.org node, and the image cache only followed redirects to approved hosts.
- The archive is followed as a redirect from those two hosts only (`ARCHIVE_BACKED_HOSTS`, `_may_follow`). It is not in `APPROVED_IMAGE_HOSTS`, because anyone can upload there.

## Tried and ruled out
- Adding archive.org to the approved hosts: any upload there could then be proxied as artwork.

## Watch out
- These covers are slow the first time: 5 to 12 s each with four at once. After that they come from the cache.
- A refused redirect logs nothing, so it looks like a missing picture. Decode the token in the `/image-cache/` address (base64 before the colon) to see the real address.
