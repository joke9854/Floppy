---
title: "Settings review fixes: JSON authenticator and server port, shared switch and Hint"
author: Joke9854
date: 2026-12-09
branch: CineTrack-API
touches:
  - src/api/contracts/openapi-full.yaml
  - src/api/history_screen.py
  - src/api/library_screen.py
  - src/api/list_detail_screen.py
  - src/api/settings_data_screen.py
  - src/api/statistics_overviews.py
  - src/api/statistics_screen.py
  - src/api/tests/test_history_screen_api.py
  - src/api/tests/test_library_api_parity.py
  - src/api/tests/test_list_page_api.py
---

## Decided
- Settings design review (2026-12-09): all 24 items applied as suggested. Settings uses the site-wide 1536px container; its content column is no longer capped at 760px.
- Django form views answer JSON when the web asks (`wants_json`): account.html's authenticator actions (`authenticator_secret`, `enable_authenticator` returning `recovery_codes` once, `regenerate_recovery_codes`, `start_authenticator_setup`/`disable_authenticator` returning a fresh secret + QR) and `update_server_port` (`_json_update`). A configured authenticator never returns its secret.
- Advanced payload carries `server_port` (error details only for superusers); metadata providers carry `logo`; export urls carry `letterboxd_logo` (built from STATIC_URL).
- Shared UI moved to `web/src/lib/ui/`: `switch.css` (`.ct-switch`, use `role="switch"`), `Hint.svelte` + `hint.css` (with `end` prop), `PickMenu`. Import file pickers use `lib/settings/import/FileButton.svelte` (auto-submits single-file sources; `autosubmit={false}` for multi-file forms).
- Shell page bundle budget raised 120 -> 121 kB on user request: icons and nav.ts shared by the shell and settings pages split into extra chunks (Album 120.9 is the tightest).

## Tried and ruled out
- `ruff format` on whole Django files: reflows unrelated code. Only `ruff check` and hand edits.
- `readAnswer()` for responses with extra fields: it drops them; read the JSON directly (Account authenticator, server port).

## Watch out
- Screenshots of Account and RSS show the test account's pending authenticator secret, QR and feed token: blur them before sending anywhere.
- The settings `.ct-settings-dialog h2.is-danger` needs its own flex rule; section headings get flex from `.ct-settings-section h2` only.
