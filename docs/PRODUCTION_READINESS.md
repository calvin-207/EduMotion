# Production readiness checklist

- [x] Lesson package, storyboard, exercises and HTML learning previews
- [x] Original-text alignment contract and SRT generation
- [x] Timeline-driven, whitelist-only animation event contract
- [x] Five selectable visual style profiles
- [x] Local font embedding contract for HyperFrames
- [x] Real HyperFrames render smoke passes on GitHub Actions
- [ ] Human review of the rendered keyframes
- [ ] Paid ElevenLabs voice generation on a small approved lesson
- [ ] Compare word-level alignment against the final MP3
- [ ] Approve one complete 60–90 second sample lesson
- [ ] Batch-render the remaining lessons only after sample approval

A green unit-test job is not proof that an MP4 has been rendered. A synthetic silent render is not a teaching video. A successful render is not proof of mathematical or pedagogical correctness.


## Curriculum status

The 41 Grade 4 lesson packages pass the structural audit (required artifacts, JSON shape, scene/question counts, narration fields, visual component declarations and answer indices). All 41 remain pending human script and storyboard approval. This is not a claim that every mathematical statement or textbook mapping has been independently verified.

## Marker on Paper status

The HyperFrames adaptation now uses a paper-sheet layout, marker typefaces and semantic ink palette. It is an approximation, not yet a full match: marker ribbon/density rendering, handwriting skeleton animation, peel/push-through transitions and style-specific sound design remain open.
