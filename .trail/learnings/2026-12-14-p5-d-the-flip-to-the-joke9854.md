---
title: "P5-D: the flip to the root and the self-redirect trap"
author: Joke9854
date: 2026-12-14
branch: CineTrack-API
touches:
  - ".github/workflows/docker-image.yml"
  - docs/plans/p5-cutover.md
  - entrypoint.sh
  - nginx.conf
  - scripts/install/templates/nginx.install.conf.tmpl
  - scripts/install/templates/supervisord.install.conf.tmpl
  - src/api/tests/test_oauth_app_signin.py
  - src/app/tests/test_collection_quick_add.py
  - src/app/tests/test_error_views.py
  - src/app/tests/test_middleware.py
---

## Decided
- Base '' (vite.config.ts); nginx sends a fixed Django-only list (api, _allauth, accounts, o, admin, image-cache, webhook, stremio-addon, rss, apis, select2, jsi18n, /serviceworker.js) straight to Django and everything else to Node, whose fallback (FLOPPY_DJANGO_FALLBACK=1) does the rest. The dev proxy uses the same list (DJANGO_ONLY) and dev turns the fallback on.
- /next/* answers 302 to the root during the beta soak; 301 after (P5-F).
- LOGIN_URL = "/login"; Django's /accounts/login/ stays the no-script fallback, so no loop.

## Tried and ruled out
- Relying on SvelteKit's client to full-load after a failed __data.json: with no server load in the root layout, load_root_error_page renders the error page instead. The root +error.svelte does location.replace when the 409 carries django: true.
- `location ^~ /next/` in nginx: ^~ skips regex locations, so /next/service-worker.js (the retiring worker) would be redirected. Plain prefix.

## Watch out
- Any web load that redirects to "Django's address" loops at the root when that address is the page's own; use djangoAnswers(locals, url, target) from lib/server/fallback.ts.
- Django pages must not register /serviceworker.js (base.html), or they take scope / back from the web's worker.
- BASE_URL (sub-path installs) is not supported by the web app: its base is build-time.
