---
title: "Web account pages, first-run setup and podcast by id (P4-P5 to P4-P7)"
author: Joke9854
date: 2026-11-30
branch: CineTrack-API
touches:
  - "web/src/routes/(app)/podcast/show/[id]/page.svelte.spec.ts"
  - web/vite.config.ts
  - ".impeccable/critique/2026-11-03T18-33-51Z__floppy-bingehub-stream.md"
---

## Decided
- P4-P5: no email confirmation or emailed reset to port. Floppy accounts have no email and the headless email/reset routes answer 404 on purpose; "reset" is the recovery-code form (POST /api/v1/auth/password/recover/). Web /signup uses allauth headless signup (Django's CustomSignupForm rules; closed unless REGISTRATION or the first account). GET /api/v1/auth/sign-in/screen/ gives login.html's switches (first run, signup open via the adapter, SOCIALACCOUNT_ONLY, REDIRECT_LOGIN_TO_SSO, providers).
- SSO buttons post to Django's provider sign-in; callbacks and the social sign-up form stay Django (no real provider to test). Sign-out now goes to /login?loggedout=1 so REDIRECT_LOGIN_TO_SSO does not sign straight back in.
- An inactive account's headless login answers 401 (wrong password is 400): the web says "inactive". There is no allauth.mfa here, so 401 has no other pending flow.
- P4-P6: the Django wizard stays the state machine. Each step's GET body became a page builder in users/onboarding_views.py (*_page: context dict or the redirect), GET /api/v1/setup/screen/?path= serializes it, and the step POST views are @answers_json (location = next step). The web wizard sends connecting to the web Settings > Import / Integrations (?open=<slug>&onboarding=1); a connect there records the source through _integration_redirect even on the JSON path.
- P4-P7: the show id gets its own route (details/podcast/show/<id>/, registered before the uuid route); a numeric uuid segment still means an iTunes id. A show with no uuid has no Track button.

## Tried and ruled out
- A "Finish setting up Floppy" link in the web shell: it needs onboarding status in user/sidebar/, which is in the public contract (openapi.yaml), so it is left out.
- Opening podcast pages signed out: Django's by-id page filters by request.user and fails for AnonymousUser.

## Watch out
- The vite dev proxy must list Django POST prefixes the web uses; /setup/ was missing, so step forms silently did nothing in dev (production nginx was fine).
- With the Browser pane hidden, tool clicks do not reach the page; script clicks do.
