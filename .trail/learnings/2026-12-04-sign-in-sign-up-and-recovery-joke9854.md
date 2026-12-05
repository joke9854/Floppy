---
title: "Sign-in, sign-up and recovery pages on the web: A15 design"
author: Joke9854
date: 2026-12-04
branch: CineTrack-API
touches:
  - ".github/workflows/docker-image.yml"
  - src/api/contracts/openapi-full.yaml
  - src/api/details_media_screen.py
  - src/api/details_screen.py
  - src/api/fork_urls.py
  - src/api/fork_views_account.py
  - src/api/fork_views_details.py
  - src/api/scopes.py
  - src/api/tests/test_detail_media_screen_api.py
  - src/api/tests/test_detail_screen_api.py
---

## Decided
- The web's signed-out pages share `web/src/lib/auth/Entrance.svelte` (poster wall, feature panel, footer), as Django's entrance_v2.html. Sign-up and recovery wear it too, instead of Django's older card.
- Posters come with `GET /api/v1/auth/sign-in/screen/` (`posters`, from `app.login_wall`'s cache; a miss schedules one refresh and answers []).
- Recovery asks for one code at a time, the authenticator's first. Both new pages check the two passwords before posting, because a recovery try counts towards the rate limit.
- The sign-in, sign-up and recovery bundle budget is 66 kB (was 60): Svelte and the router alone are about 45.
## Tried and ruled out
- The Django wall's fixed 150px tiles stop short at 2560px. The tile size now grows with the screen so 12 by 6 tiles always cover it, tilt included.
## Watch out
- allauth headless answers a locked sign-in with 400 and code `too_many_login_attempts`, not 429, even for the right password.
- A form subclassing `SetPasswordForm` that sets `error_messages` must merge the parent's, or a password mismatch raises KeyError (500).
- The settings page's content loads after navigation, so a `#hash` needs its own scrollIntoView (Account.svelte, `#authenticator`).
- docker-image.yml's smoke test greps the sign-in page's h1: change both together.
- Before P5: the web sign-in only returns to web paths (`safeNext`); `/o/authorize` (CineTrack app sign-in) still needs the Django login.
