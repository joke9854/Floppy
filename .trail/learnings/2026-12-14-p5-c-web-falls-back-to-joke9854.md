---
title: "P5-C: web falls back to Django; trailing slash and body limit traps"
author: Joke9854
date: 2026-12-14
branch: CineTrack-API
touches:
  - docs/install.md
  - docs/plans/p5-cutover.md
  - scripts/install/source_common.sh
  - scripts/install/templates/nginx.install.conf.tmpl
  - scripts/install/templates/supervisord.install.conf.tmpl
  - supervisord.conf
  - web/src/hooks.server.ts
  - web/src/lib/server/django.ts
  - web/src/routes/(app)/+layout.server.ts
  - ".impeccable/critique/2026-11-03T18-33-51Z__floppy-bingehub-stream.md"
---

## Decided
- After the cutover the web's route table decides who answers (web/src/lib/server/fallback.ts, wired in hooks.server.ts before the sign-in check): no matching route, a non-GET/HEAD on a route without form actions (ACTION_ROUTES: login, signup, recover; a spec globs +page.server.ts to keep it true), an Accept asking JSON and not HTML (never SvelteKit's own __data.json reads), or ?discover_debug=1 goes to Django unchanged (visitorCall keeps Content-Length so Django reads the body). Off unless FLOPPY_DJANGO_FALLBACK=1; P5-D turns it on.
- Kit 3 renamed its env modules ($env/dynamic/private no longer resolves); read process.env in server code, as django.ts does.

## Tried and ruled out
- Relying on SvelteKit's default trailingSlash: respond.js sends the 308 slash redirect for a matched route BEFORE handle runs, so a Django form posted at /tv/<id>/episode-ordering/ is redirected away from the slash and Django can't take a POST without it. The (app) layout sets trailingSlash = 'ignore' (server file: no client bundle cost).

## Watch out
- adapter-node's BODY_SIZE_LIMIT defaults to 512K; uploads that pass through Node to Django need BODY_SIZE_LIMIT=512M (set in both supervisord web programs).
- Testing: run the built server (FLOPPY_DJANGO_FALLBACK=1 PORT=8099 ORIGIN=http://localhost:8099 node build) against django-throwaway and compare each Django-bound request sent directly and through /next; an invalid list create (empty name) proves form bodies and CSRF pass without writing anything.
