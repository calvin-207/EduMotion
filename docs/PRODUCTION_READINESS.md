# Production readiness checklist

- [x] Lesson package, storyboard, exercises and HTML learning previews
- [x] Original-text alignment contract and SRT generation
- [x] Timeline-driven, whitelist-only animation event contract
- [x] Five selectable visual style profiles
- [x] Local font embedding contract for HyperFrames
- [x] Real HyperFrames render smoke passes on GitHub Actions (verified green on `main` @ `43a0ffc`, 2026-12-05)
- [ ] Human review of the rendered keyframes
- [ ] Paid ElevenLabs voice generation on a small approved lesson
- [ ] Compare word-level alignment against the final MP3
- [ ] Approve one complete 60–90 second sample lesson
- [ ] Batch-render the remaining lessons only after sample approval

A green unit-test job is not proof that an MP4 has been rendered. A synthetic silent render is not a teaching video. A successful render is not proof of mathematical or pedagogical correctness.
