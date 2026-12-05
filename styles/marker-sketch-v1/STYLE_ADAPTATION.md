# Style adaptation record — Marker on Paper

## Creative direction

Use the Marker on Paper grammar for primary-school mathematics: the learner should feel that a teacher is solving one question on a clean sheet with a thick marker. Each sheet carries one visual idea. The style must never compete with the mathematical relationship.

### Three possible lesson structures

1. **Question → givens → unknown → solution → rule.** Best for worked problems and derivations; the learner sees the known information before the red target.
2. **Wrong intuition → counterexample → correction → rule.** Best for common misconceptions; one sheet per test and a final red correction.
3. **Concrete quantity → scaled comparison → surprising result.** Best for “how large / how far / how much” topics; the final answer is circled in red.

Default choice: structure 1 for procedural lessons, structure 2 for misconception-led lessons, and structure 3 for scale / magnitude lessons. The lesson treatment must record the actual choice before drawing.

## Invariants to preserve

- Paper: `#FAF9F5`; black ink: `#1B1C20`; blue given: `#2456D6`; red unknown/answer: `#E23B2E`.
- No yellow or grey fills; no decorative shadows; no logo or desk; no dirty paper effects.
- Upper-left question; upper-right circled sheet number; one main drawing per sheet.
- The algebra is drawn in the same semantic colours as its corresponding diagram.
- Chinese: LXGW Marker Gothic; Latin: Kalam Regular/Bold; both SIL OFL 1.1.
- Top-down framing only. Use a simple cut unless a content-specific push-through or peel is storyboarded.
- Captions use a torn paper slip at the bottom and stay in screen space.

## Technical translation to HyperFrames

- Each storyboard scene is a child composition and a single paper sheet.
- SVG/HTML math components remain data-driven; no generated image is used to depict equations or geometry.
- GSAP timeline events are seekable. Animation timing comes from the supplied character alignment or a scene-relative offset.
- Marker SVG strokes use round caps, a deterministic low-amplitude distortion filter and a thick line weight.
- Local WOFF2 files are embedded in the composition; no runtime Google Fonts dependency.

## Sound direction

The style calls for felt-marker pen-down, short hatch sounds, a soft page peel / push-through, and a small acoustic ensemble. EduMotion currently supplies narration and timeline alignment; style-specific foley and original score are not yet implemented. Do not represent the current silent render smoke test as a completed sound mix.

## Quality gates

1. Review three representative frames for each lesson: opening, mathematical transformation, final answer.
2. Check Chinese glyphs, equation legibility, line thickness and blue/red consistency at delivery resolution.
3. Watch the complete render at full speed with narration.
4. Check subtitle timing, audio-video duration, loudness and silence points.
5. Keep script and storyboard approvals false until a human reviewer has signed off.

## References

- Upstream style: https://github.com/lemomo-ai/lemo-opuscar/blob/main/styles/marker-paper/STYLE.md
- Upstream directing guidance: https://github.com/lemomo-ai/lemo-opuscar/blob/main/DIRECTOR.md
- Font sources and licences: `fonts/README.md`
