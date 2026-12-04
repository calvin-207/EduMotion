---
name: hyperframes-renderer
description: Build and render deterministic educational animations with the HyperFrames HTML-to-MP4 framework.
---

# HyperFrames Renderer

HyperFrames is the sole canonical renderer in EduMotion. WorkBuddy creates or edits a project in `10_hyperframes/`; it must not introduce a second video renderer.

## Required project contract
- Root composition: `index.html`, `#root[data-composition-id]`, `data-duration`, `data-width`, `data-height`.
- Every timed visual/audio/caption element has `class="clip"`, `data-start`, `data-duration`, and `data-track-index`.
- Register one paused GSAP timeline per composition at `window.__timelines["<composition-id>"]`.
- Animations must be seekable and deterministic. No Date.now(), unseeded random, timers, network fetches, autoplay media or infinite repeats.
- Keep all media under `assets/`; use local pinned dependencies, never CDN-only assets.
- Use explicit local CJK font files with `@font-face`; do not rely on the host OS font list.
- Audio is a separate `<audio id=...>` clip. Do not control playback with JS.
- Keep text and diagrams inside title-safe/action-safe areas. Math geometry and labels must be exact, generated from structured data/SVG, not image-model guesses.

## Build and acceptance loop
1. Generate composition from approved storyboard + real timeline/alignment; do not invent scene timings.
2. Run `npx hyperframes lint --json`.
3. Run `npx hyperframes check --json`; fix all errors and review warnings.
4. Run `npx hyperframes snapshot --review`; inspect every scene for Chinese font fallback, clipping, contrast, formulas, timing and visual continuity.
5. Render only after the preview/review gate is passed, using the exact pinned CLI version: `npx hyperframes render --output ../11_预览.mp4 --fps 30 --quality delivery --json`.
6. Verify the resulting MP4 with ffprobe; CLI success alone is not acceptance.

Use the Python `HyperFramesRunner` adapter for lint/check/render so command execution, timeout and failure handling are consistent. Never claim a real render passed when only a mocked adapter test ran.
