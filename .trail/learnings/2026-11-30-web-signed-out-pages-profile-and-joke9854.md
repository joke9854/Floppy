---
title: "Web signed-out pages: profile and public lists (P4-P3, P4-P4)"
author: Joke9854
date: 2026-11-30
branch: CineTrack-API
touches:
  - docs/plans/floppy-v2.md
  - docs/plans/p4-screens.md
  - src/api/authentication.py
  - src/api/contracts/openapi-full.yaml
  - src/api/fork_urls.py
  - src/api/fork_views_details.py
  - src/api/list_detail_screen.py
  - src/api/scope_schema.py
  - src/api/scopes.py
  - src/api/tests/test_list_page_api.py
---

## Decided
- The web's first signed-out pages are /user/<name> (profile) and /list/<ref> (public list). web/src/lib/server/public.ts isPublicPath lets them past the sign-in redirect in hooks.server.ts; a list's other pages (add, recommend, create...) stay behind sign in. Both are served private, no-store.
- (app)/+layout.svelte draws Django's base_public frame (name, Sign in with next, footer) inline with Tailwind utilities when there is no user, instead of Shell; (app)/+layout.server.ts skips the sidebar call. It is inline, not a component, because the layout ships with every page and the List page sits at its 115 kB budget (114.8).
- API: api.authentication.SessionOrSignedOut admits request.auth is None (session or anonymous) and refuses every token with 403; ListPageView and ProfileScreenView use it and keep scope NEVER. ScopedAutoSchema adds {} to security and a 403 for such views, so the contract test treats them as public.
- Signed out, the list builder raises one 404 ("List not found") for private and missing lists; the web loader turns a signed-out 404 into sign in with next.
- The card and table builders read user display settings; for a signed-out visitor list_detail_screen swaps request.user for _SignedOutVisitor (AnonymousUser, with the User model's field defaults for missing attributes).
- Profile cards come from lists.views_list_browse.public_profile_lists (shared with the Django view); lists_screen._card is not reused (it marks a non-owner's lists Shared).

## Tried and ruled out
- permission_classes = []: authentication still runs, so a token would read an endpoint scoped NEVER.
- A (public) route group: it cannot hold the same /list/[ref] path as (app).
- A PublicFrame component in the layout: +0.7 kB on every page; the inline markup is +0.4.

## Watch out
- Tests that a token is refused must use a valid token (IntegrationToken.generate with scopes ["*"]) and expect 403; an unknown key is 401 and proves nothing.
- Signed-out list cards still open Django ?public_view=1 title pages; list/share-view is Django too. Neither is in P4-P yet.
