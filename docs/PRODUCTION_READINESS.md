# Production readiness checklist

- [x] Lesson package, storyboard, exercises and HTML learning previews
- [x] Original-text alignment contract and SRT generation
- [x] Timeline-driven, whitelist-only animation event contract
- [x] Five selectable visual style profiles
- [x] Local font embedding contract for HyperFrames
- [x] Real HyperFrames render smoke passes on GitHub Actions (verified green on `main` @ `43a0ffc`, 2026-12-05)
- [x] MATH-G4-001: script review and final script approved by the project owner (2026-12-08; re-approved 2026-12-09 after the owner chose a speakable wording for the S002 narration, which had contained the display notation `1 | 0000 | 0000`)
- [x] Lesson-level technical smoke exists (`scripts/lesson_render_smoke.py`): the real storyboard through the real CLI command bodies with synthetic narration. On the dev machine it passes at 1920x1080 and 1280x720, with 8 narration-bound animation events rendered and checked frame by frame (2026-12-09)
- [x] Final regression by the QA agent (2026-12-08): pytest, ruff, curriculum audit 41/41, both smokes, all five visual styles, gate refusals with no side effects; every candidate lesson (41/41) builds a timeline and a composition
- [x] GitHub Actions pass on the branch head (2026-12-09, commit `db128aa`): the `test` jobs for Python 3.11, 3.12 and 3.13, including the wheel build and the Chromium learning-preview check, and both `Real render smoke` jobs, `render` and the `lesson` job added on 2026-12-08
- [x] Storyboard approval for MATH-G4-001 (owner, 2026-12-09): storyboard v7 with scene pauses and narration-bound animation plans
- [ ] Paid ElevenLabs voice generation on the approved lesson (`ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID` are still empty in `.env`; the first real scene doubles as the alignment probe)
- [ ] Human review of the rendered keyframes
- [ ] Compare word-level alignment against the final MP4
- [ ] Approve one complete 60–90 second sample lesson
- [ ] Batch-render the remaining lessons only after sample approval

A green unit-test job is not proof that an MP4 has been rendered. A synthetic silent render is not a teaching video. A successful render is not proof of mathematical or pedagogical correctness.
