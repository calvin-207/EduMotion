# Marker on Paper — EduMotion adaptation

Source grammar: [Lemo-Opuscar Marker on Paper](https://github.com/lemomo-ai/lemo-opuscar/tree/main/styles/marker-paper). This is a visual-language adaptation for EduMotion, not a copy of its demo film, shot sequence, artwork or renderer.

## Invariants

- The frame is a warm, matte-white sheet: `#FAF9F5`. No desk, pad edge, stationery props, logo, card UI or decorative background.
- Black `#1B1C20` builds the drawing and mathematical structure. Blue `#2456D6` means a given quantity. Red `#E23B2E` means the unknown or the final answer. The same quantity keeps the same colour in the drawing and the equation.
- One question or one reasoning step per sheet. A scene is a sheet; the page number is circled in the upper-right; the question is upper-left.
- Marker lines are thick, round-capped and slightly irregular, not thin UI strokes. At 1920 px wide, target 6–10 px. The SVG filter is deterministic and restrained so geometry remains readable.
- Use LXGW Marker Gothic for Chinese and Kalam for Latin labels and numerals. Both are OFL 1.1; fonts are fetched from a pinned Google Fonts commit and embedded as WOFF2.
- Subtitles sit on a paper slip at the bottom, with torn ends, a fine rule and no dark rounded rectangle.
- No yellow, grey marker fills, glow, vignette, film grain, scan dirt, drop shadows, excessive bounce or random transitions.

## Teaching adaptation

The upstream style's "one sheet per step" becomes one seekable HyperFrames scene per storyboard scene. Existing semantic math visuals remain data-driven. Markup may use `.given`, `.unknown` and `.answer` classes to retain the blue/red meaning. The display equation is red only when it represents the answer or target; otherwise mark its semantic class explicitly.

Animation should reveal a stroke or one mathematical change at a time. The existing timeline supports deterministic reveal/draw, highlight, pulse, split and merge events. The default cut between scenes is intentionally plain until a push-through or peel is explicitly authored. Do not add fades, slides or generic page-flip transitions.

## HyperFrames implementation status

Implemented:
- warm paper canvas and top-left question / circled page number composition
- per-scene child compositions with independent seekable timelines
- marker-style line treatment and semantic ink tokens
- Chinese and Latin marker typefaces, embedded as local WOFF2 assets
- paper subtitle slip
- word-triggered and scene-relative animation events

Still to implement before claiming a full stylistic match:
- a true variable-width marker ribbon / ink-density compositor (current SVG treatment is a deterministic approximation)
- skeleton-based letter-by-letter handwriting reveal
- a true push-through match cut and paper peel transition
- pen-down / paper-peel foley and an original score following the style's sound palette
- a complete shot-by-shot treatment and visual review for every lesson

The current renderer remains HyperFrames. The upstream Lemo renderer is not invoked.
