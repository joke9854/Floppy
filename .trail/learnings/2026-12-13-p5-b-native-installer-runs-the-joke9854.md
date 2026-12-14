---
title: "P5-B: native installer runs the web app on a pinned Node 24"
author: Joke9854
date: 2026-12-13
branch: CineTrack-API
touches:
  - docs/install.md
  - docs/plans/p5-cutover.md
  - scripts/install/source_common.sh
  - scripts/install/templates/nginx.install.conf.tmpl
  - scripts/install/templates/supervisord.install.conf.tmpl
  - ".impeccable/critique/2026-11-03T18-33-51Z__floppy-bingehub-stream.md"
  - nginx.conf
  - web/package-lock.json
---

## Decided
- The source installer (scripts/install/source_common.sh) downloads an official Node build into <root>/node, pinned (NODE_VERSION, FLOPPY_NODE_VERSION overrides), verified against the release's SHASUMS256.txt; the system Node is never used. It builds web/ with npm ci + npm run build (output in logs/web-build.log) and supervisord runs it as program web on a loopback port from state (WEB_PORT, first free from 8002); the install nginx routes /next/ as the container's nginx.conf does.
- Node major follows the container: Alpine 3.24 ships Node 24 / npm 11.

## Tried and ruled out
- Node 22 LTS: its npm 10 rejects web/package-lock.json as out of sync ("Missing: @sveltejs/kit@2.70.4 from lock file"); the lockfile is written by npm 11.

## Watch out
- Testing on Windows: WSL Debian has no curl/wget/python3; stub curl with files fetched on Windows, and copy web/ to /tmp without node_modules so the Windows checkout's packages stay intact. Run wsl with MSYS_NO_PATHCONV=1 or Git Bash rewrites /mnt/c paths.
- Vite prints plugin timing notices on stderr; keep the build output in the log, or the installer floods.
