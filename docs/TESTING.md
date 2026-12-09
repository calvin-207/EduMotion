# Testing and acceptance

## Automated CI
GitHub Actions runs on Python 3.11, 3.12 and 3.13. It installs the package, builds a wheel, checks Ruff rules and runs pytest. The wheel test verifies runtime config, schemas, demo assets and style tokens are included.

## Test layers
- State machine: dependency gates, approval gates, invalid transitions, input/output hashes, invalidation and path safety.
- Contracts: task, review, storyboard, alignment, timeline and quality JSON Schemas.
- Provider adapters: ElevenLabs HTTP and HyperFrames subprocess boundaries with mocks.
- Deterministic media logic: timestamp-to-scene mapping, SRT generation, composition HTML, FFprobe result handling and delivery bundles.
- End-to-end simulation: all 14 stages from task creation through final delivery approval, with provider/media boundaries mocked.
- Backlog contracts (`tests/test_lesson_backlog_composes.py`): every candidate lesson in `curriculum/grade4` builds a timeline and a composition from a synthetic alignment. It guards against engine changes that only show up on real storyboards, such as a default animation that targets an element the scene does not render.
- Packaged data parity (`tests/test_packaged_data_matches_sources.py`): every file under `src/edumotion/data` (config, schemas, style tokens, the demo copy of the sample lesson) equals its source at the repository root. The copies are made by hand, so a changed `schemas/*.json`, `styles/*/tokens.json` or sample file must be copied over in the same commit.
- Real-toolchain technical smokes (local scripts and the "Real render smoke" workflow, not pytest): `scripts/real_render_smoke.py` renders a three-scene synthetic composition; `scripts/lesson_render_smoke.py` drives the real `edumotion` command bodies (voice, align, timeline, compose, render, inspect, deliver) on a real storyboard with synthetic silent narration and a relative project path, then extracts one frame per scene. Both write only under `build/`, never call the paid provider, run no pipeline state machine and change no approval state. A smoke passes when `check.ok` is true and lint is warning-free; craft findings are reported by code, not gated.

## Running the smokes locally
```bash
python scripts/real_render_smoke.py                                  # what CI runs
python scripts/lesson_render_smoke.py --skip-render                  # about half a minute: the CLI up to compose + lint/check
python scripts/lesson_render_smoke.py                                # full run at the task resolution, frames in build/lesson-render-smoke/frames/
python scripts/lesson_render_smoke.py --lesson projects/MATH-G4-001  # point at a production storyboard
python scripts/lesson_render_smoke.py --resolution 1280x720 --out build/lesson-render-smoke-720p
```
Both scripts read the local `.env` (for example `EDUMOTION_CJK_FONT`); on Linux they prefer fontconfig's Noto Sans CJK SC. The lesson smoke keeps its scratch project in `build/<out>/project/` with the same artifact names a real project uses; it has no `manifest.json`. One run per `--out` directory: a second run is refused by `.smoke.lock` before it deletes anything, so never launch two smokes on the same directory (use a different `--out` for parallel work). Inspect the extracted frames yourself: a green smoke is not a judgement of mathematics, layout or readability. HyperFrames' craft `line_unread` rule assumes English reading speed and does not fit Chinese captions; never move provider timestamps to silence it.

## Real-world acceptance
A mocked test is not proof of a real ElevenLabs account, paid quota, voice ID, local font, Node.js, HyperFrames/Chrome or FFmpeg installation. Before production use:
1. Run edumotion doctor on the target machine.
2. Perform one small real ElevenLabs TTS smoke test with the configured voice.
3. Generate one real HyperFrames composition and inspect lint/check/snapshots.
4. Render one real MP4 and verify it with FFprobe.
5. Have a human inspect every scene for mathematical correctness, font fallback, clipping, contrast, subtitle timing and pacing.

Do not report skipped real-provider checks as passed. Automated checks cannot certify pedagogy or visual quality.
