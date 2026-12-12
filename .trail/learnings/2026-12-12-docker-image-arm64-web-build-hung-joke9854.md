---
title: "Docker image: arm64 web build hung under QEMU"
author: Joke9854
date: 2026-12-12
branch: CineTrack-API
touches:
  - ".impeccable/critique/2026-11-03T18-33-51Z__floppy-bingehub-stream.md"
---

## Decided
- The Dockerfile's web_builder stage runs on $BUILDPLATFORM (86c81e04b): the adapter-node bundle is plain JS, so one native build is copied into both amd64 and arm64 images.

## Tried and ruled out
- Treating a cancelled "Docker Image" run as a code failure: on 66533488d the build job hit its 60-minute timeout because Vite hung at "rendering chunks" in the arm64 (QEMU) web build; the same step took ~2 min on f18c5733d.

## Watch out
- A push can produce no workflow runs at all (4a7c93155: Actions enabled, workflows active, no skip marker). Check `gh run list --commit <sha>`; the next push builds everything.
- Docker is not installed on the dev machine; the GitHub build is the only test of Dockerfile changes.
