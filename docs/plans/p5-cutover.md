# P5: cutover

Part of `floppy-v2.md`. Started 2026-12-13. SvelteKit serves `/`; the Django
templates go, except the kept list in `p4-screens.md` (OAuth device pages,
Stremio configure, Discover debug, `/admin/`).

## Decisions (user, 2026-12-13)

- **Native installs get the web app.** The source installer
  (`scripts/install`, Linux and macOS) runs only Django today: no Node, no
  web. It builds the web and runs it under supervisord behind its nginx, as
  the container does, before the cutover ships.
- **Gate before stable:** a real sign-in from the CineTrack app on beta
  after the flip, through `/o/authorize/` and `/o/device/` (a board Test
  item). The other open beta checks (P2-B, P2-C, P3) don't gate it.

## Why the flip is not just nginx

Under `/next` the prefix kept the two apps apart. At the root they share
paths: the web's pages (`/`, `/calendar`, `/collection`, `/create`,
`/discover`, `/history`, `/lists`, `/search`, `/statistics`, `/tags`,
`/details/...`, `/list/<ref>`, `/list/<ref>/add`, `/list/<ref>/recommend`,
`/matches/<id>`, `/person/...`, `/studio/...`, `/podcast/show/<id>`,
`/settings/<page>`, `/setup/...`, `/tv/<id>/episode-ordering`,
`/user/<name>`) are also Django URLs, and the web still posts Django forms at
several of them (Settings, setup, episode ordering, match fix answer JSON for
`Accept: application/json`). `/login`, `/signup` and `/recover` have
SvelteKit actions, so "every POST goes to Django" breaks them too.

So the web's route table decides, not a prefix list:

- nginx sends what is only Django straight to Gunicorn: `/api/`,
  `/_allauth/`, `/accounts/`, `/o/`, `/admin/`, `/static/`, `/image-cache/`,
  `/_floppy-image-cache/`, `/health/`, `/webhook/`, `/stremio-addon/`,
  `/rss/`, `/apis/`, `/select2/`, `/jsi18n/`. Everything else goes to Node.
- Node's `handle` hook passes a request on to Django when no web page
  answers it: no matching route; a method other than GET/HEAD on a route
  with no actions; `Accept` asking for JSON and not HTML; Discover debug
  (`?discover_debug=1`).

## Slices

| Slice | Content | Status |
| --- | --- | --- |
| P5-A | Sign-in hand-off prep, safe before the flip: sign-up returns to a Django return (`/o/authorize/` from an app) instead of setup, and its no-script fallback keeps `next`; `returns.ts` adds the social account connections (`/accounts/3rdparty/`) and Discover debug | Pushed 2026-12-13 (`7f087613b`) |
| P5-B | Native installs run the web: the installer downloads a pinned Node 24 (checksum-verified, inside the installation), builds `web/`, supervisord runs it, the install nginx routes `/next/` to it as the container does | Committed 2026-12-14: Node, checksum refusal and the web build tested on Debian (WSL); nginx and macOS untested |
| P5-C | The Node fallback to Django (`handle` hook above), built and tested while the base is still `/next` | Committed 2026-12-14. `lib/server/fallback.ts` decides, `hooks.server.ts` forwards before any sign-in check, off unless `FLOPPY_DJANGO_FALLBACK=1`. Checked through the built server against Django: proxied answers match direct ones (statuses, redirects, bodies, a form body with its CSRF token) |
| P5-D | The flip, one commit: base `''`; nginx (container and install) `/` to Node with the Django-only list; `/next/*` answers 301 to the same path at the root; a last `/next/service-worker.js` that unregisters itself so open tabs and installed apps move to the root worker; `FLOPPY_DJANGO_FALLBACK=1` in both web programs; `LOGIN_URL` to the web `/login`, `LOGIN_REDIRECT_URL` and the logout redirect to web paths; Django redirects and `reverse()` links to removed pages checked; the dev proxy | Built 2026-12-14, uncommitted: checked on the built server against Django, in a browser and with the e2e tests; nginx untested here (the image smoke test covers it) |
| P5-E | Beta soak: the CineTrack sign-in gate, then stable | Not started |
| P5-F | Remove the Django templates and their views except the kept list, as its own commit after the soak | Not started |

The no-script sign-in stays Django's allauth pages (`/accounts/login/`,
`/accounts/signup/`, `/accounts/password/recover/`): only `LOGIN_URL` points
at the web, so the web's no-script fallback to `/accounts/login/` cannot loop.
They join the kept list in P5-F.

P5-C notes:

- SvelteKit answers a matched route's trailing-slash redirect (308) before
  the `handle` hook runs, and Django's URLs end in a slash, so a form posted
  at `/tv/<id>/episode-ordering/` would be sent to the slash-less address,
  where Django cannot take a POST. The app layout sets `trailingSlash =
  'ignore'`: both forms of a page's address render, and the hook sees the
  slashed URL unchanged.
- adapter-node refuses request bodies over 512 kB by default; uploads to
  Django (imports) pass through Node after the flip, so both web programs
  set `BODY_SIZE_LIMIT=512M`, nginx's `client_max_body_size`.
- The routes with form actions (`ACTION_ROUTES`: login, sign-up, recovery)
  keep their POSTs; a test fails when a route gains actions and the list
  doesn't name it.

P5-D notes:

- A web load that leaves a page to Django redirected to Django's address;
  at the root that is the page's own address, so it would loop (a song's
  page, music and podcast fallbacks, lists and Settings pages the web does
  not draw). `djangoAnswers` redirects only when the address differs, and
  otherwise marks the request: the hook hands a document request to Django
  and answers an in-app navigation with a 409 (`django: true`), which the
  root error page turns into a full page load (SvelteKit's own fallback to a
  full load needs a server load in the root layout, which there isn't).
- Service workers: Django pages no longer register `/serviceworker.js`, or
  they would take the root back from the web's worker (scope `/`), which
  clears the Django worker's caches. `/next/service-worker.js` is a retiring
  worker: it unregisters the old `/next/` registration and reloads its tabs.
- `/next/...` answers a 302 to the same path at the root. It becomes a 301
  after the soak (P5-F), so a rollback during P5-E is not cached by browsers.
- `FLOPPY_START_WEB=false` is ignored with a warning: the web app serves the
  pages. `LOGIN_URL` is `/login` and the logout redirect `/login?loggedout=1`.
- Open: `BASE_URL` (serving Floppy under a sub-path, from upstream, not
  documented here) does not work with the web app, whose base is fixed when
  it is built.
- On the throwaway database `/medialist/episode` answers 500 from Django
  directly too: not the fallback, but worth a look before P5-F.
