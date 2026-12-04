---
name: lemo-style-curator
description: Translate a selected Lemo-Opuscar film style into an EduMotion visual system without replacing HyperFrames.
---

# Lemo Style Curator

Lemo-Opuscar is a creative-direction skill and library of style guides, not a required API service. Its upstream production technique can render through its own code/FFmpeg toolchain; EduMotion deliberately keeps HyperFrames as the only canonical renderer.

## Workflow
1. Read the selected upstream style's `STYLE.md`, plus the relevant directing and technique guidance.
2. Write an EduMotion `STYLE_ADAPTATION.md` recording: invariant visual grammar, palette, typography, material, camera/motion rules, sound palette, accessibility risks, and elements that must not be copied.
3. Convert the adaptation into versioned `styles/<style-id>/STYLE.md` and `tokens.json`.
4. Use original EduMotion educational scenes and exact math components. Never reuse the upstream demo's story, characters, shot sequence, music, logos or copyrighted assets.
5. Implement the look in HyperFrames HTML/CSS/SVG/GSAP. Keep all motion seekable and deterministic.
6. Run visual checks at scene start, midpoint and end. Reject any treatment that makes formulas, Chinese text or geometry hard to read.

## Teaching-first constraints
- Style is subordinate to mathematical accuracy and legibility.
- Keep one key concept per shot; allow enough time for the learner to read and think.
- Do not use rapid flashes, strobing, excessive camera shake or motion that competes with the explanation.
- Avoid tiny labels and text embedded in generated images.
- Keep narration, captions, and on-screen equations semantically consistent.
