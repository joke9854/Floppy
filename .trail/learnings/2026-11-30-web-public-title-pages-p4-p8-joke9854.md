---
title: "Web public title pages (P4-P8): signed out and public_view links"
author: Joke9854
date: 2026-11-30
branch: CineTrack-API
touches:
  - docs/plans/floppy-v2.md
  - docs/plans/p4-screens.md
  - src/api/authentication.py
  - src/api/contracts/openapi-full.yaml
  - src/api/details_screen.py
  - src/api/episode_screen.py
  - src/api/fork_views_details.py
  - src/api/list_detail_screen.py
  - src/api/tests/test_episode_screen_api.py
  - web/src/lib/api/schema.d.ts
---

## Decided
- A title's web page (movie, tv, anime, manga, game, book, comic, boardgame) and a show's episode pages open signed out and for a public list card's link `?public_view=1&public_list=<ref>`. Django's builder already computes `public_view` (anonymous or public_view=1) and the owner's notes; the API reads only needed `SessionOrSignedOut` plus a `public` flag (shell, sections, episode) and `owner_notes` (sections).
- The six detail reads and the episode read share `_TitlePageRead` in `api/fork_views_details.py`. `SignedOutVisitor` and `admit_signed_out` now live in `api/authentication.py` (moved from list_detail_screen) and run before the builder.
- The web passes `public_view`/`public_list` on to every read with `publicQuery` + `withQuery` (`web/src/lib/details/api.ts`). `WEB_DETAIL` takes exactly `?public_view=1&public_list=<ref>`; `isPublicPath` takes the eight title types and tv/anime episode paths.
- `owner_notes` is public-view only; a signed-in user's own notes still wait for the Track dialog (P4-D).
- Person and studio pages stay behind sign in (Django's are login-required too). Podcasts stay on Django signed out until P4-P7.

## Tried and ruled out
- Using `data.username` to hide controls: a signed-in viewer on `?public_view=1` must lose them too, so the payload's `public` decides.

## Watch out
- `SignedOutVisitor` answers User field defaults, and `hide_episode_overviews` defaults to True: gate spoiler settings on `user.is_authenticated` (Django's templates read them off AnonymousUser as blanks), or signed-out visitors get hidden overviews.
- In the dev browser, a tool click on an episode link sometimes does not navigate; an element click via JS does. It is the tool, not the route.
