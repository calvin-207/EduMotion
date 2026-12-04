---
name: animation-builder
description: Compile approved storyboard and actual audio timeline into a HyperFrames project.
---
# Animation Builder

HyperFrames is the only canonical renderer. Lemo-Opuscar is a creative-direction/style source; do not run its independent video renderer in the EduMotion production path.

1. Read the approved storyboard, 09_时间轴.json and selected style tokens.
2. Use the EduMotion composition builder to create 10_hyperframes/index.html, package.json and assets/voiceover.mp3.
3. Preserve the task's output dimensions and frame rate.
4. Install only pinned project dependencies; use the pinned HyperFrames CLI.
5. Run edumotion snapshot PROJECT and edumotion preview PROJECT. Inspect every scene for CJK font fallback, clipping, mathematical accuracy, subtitle overlap, contrast and pacing.
6. Do not render until the human explicitly approves the animation stage.

All timed elements must be seekable, deterministic clips. Never use wall-clock timers, unseeded random values, external CDN-only scripts or guessed scene timestamps.
