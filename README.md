# EduMotion

**EduMotion** is an agent-driven educational animation production system. It converts a curriculum-aligned learning objective into a reviewed script, storyboard, timestamped narration, synchronized timeline, editable HyperFrames composition, quality-checked MP4 and delivery bundle.

## Quick start

Requirements: Python 3.11+, Node.js 22.19+, npm, FFmpeg and FFprobe.

```bash
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows: .venv\\Scripts\\activate
pip install -e ".[dev]"
cp .env.example .env
edumotion doctor
edumotion init-demo
edumotion status projects/MATH-G4-001
pytest -q
```

Configure `ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID` in the ignored local `.env` before voice synthesis. Never commit credentials.

## Production pipeline

`task → research → questions → script → review → final_script → storyboard → voice → alignment → timeline → animation → render → inspection → delivery`

Human approval gates:
- `review`: the review JSON must explicitly say approved and have no blocking issue.
- `final_script`: human approval is required before storyboard production.
- `animation`: inspect HyperFrames preview/snapshots and approve before rendering.
- `delivery`: approve the technically checked final bundle before publishing.

The manifest enforces dependency state, approval gates, output hashes, input hashes, artifact existence and configured JSON Schemas. Upstream changes invalidate the changed stage and all downstream stages.

## CLI production loop

Run commands from the repository root. WorkBuddy should orchestrate the stages and never bypass human gates.

```bash
# Begin a stage, create/validate its outputs, then mark it complete.
edumotion start projects/MATH-G4-001 task
edumotion validate projects/MATH-G4-001 task
edumotion complete projects/MATH-G4-001 task

# Repeat start / complete for research, questions and script.
# After review outputs are ready:
edumotion start projects/MATH-G4-001 review
# Open 05_改稿.html, export 05_审核意见.json, then:
edumotion complete projects/MATH-G4-001 review
edumotion approve projects/MATH-G4-001 review

# Complete and approve final_script; complete storyboard.
# Synthesize narration and timestamped alignment:
edumotion start projects/MATH-G4-001 voice
edumotion voice projects/MATH-G4-001
edumotion complete projects/MATH-G4-001 voice

edumotion start projects/MATH-G4-001 alignment
edumotion align projects/MATH-G4-001
edumotion complete projects/MATH-G4-001 alignment

edumotion start projects/MATH-G4-001 timeline
edumotion timeline projects/MATH-G4-001
edumotion complete projects/MATH-G4-001 timeline

edumotion start projects/MATH-G4-001 animation
edumotion compose projects/MATH-G4-001
edumotion complete projects/MATH-G4-001 animation
edumotion snapshot projects/MATH-G4-001
edumotion preview projects/MATH-G4-001
# Inspect the preview, then explicitly approve:
edumotion approve projects/MATH-G4-001 animation

edumotion start projects/MATH-G4-001 render
edumotion render projects/MATH-G4-001
edumotion complete projects/MATH-G4-001 render

edumotion start projects/MATH-G4-001 inspection
edumotion inspect projects/MATH-G4-001
edumotion complete projects/MATH-G4-001 inspection

edumotion start projects/MATH-G4-001 delivery
edumotion deliver projects/MATH-G4-001
edumotion complete projects/MATH-G4-001 delivery
edumotion approve projects/MATH-G4-001 delivery
```

The sample project is intentionally **not approved** because the actual textbook edition is unknown. It demonstrates artifact contracts; it must not be treated as a completed teaching video.

## Architecture

- `src/edumotion/`: Python workflow engine, CLI, math/timeline validators, media checks and providers.
- `.workbuddy/skills/`: orchestration and focused production Skills.
- `curriculum/grade4/`: editable initial chapter map; verify against the learner's actual textbook.
- `schemas/`: task, review, storyboard, alignment, timeline and quality contracts.
- `styles/`: original EduMotion visual systems and reusable tokens.
- `components/`: deterministic educational animation component catalog.
- `examples/`: non-approved sample project; `projects/`: working production projects.

## Providers

- **WorkBuddy** orchestrates Skills and stage transitions.
- **Lemo-Opuscar** is used as a creative-direction/style-guide source; EduMotion adapts selected visual rules into its own tokens.
- **ElevenLabs** generates speech and original-character timestamps.
- **HyperFrames** is the sole canonical HTML-to-MP4 renderer.
- **FFmpeg/FFprobe** perform media probing, cover extraction and technical inspection.

HyperFrames CLI and GSAP versions are pinned in generated projects. The first CLI target is HyperFrames 0.10.13. Local rendering requires Node.js 22.19+ and FFmpeg.

## Test boundaries

`pytest` and GitHub Actions test the Python workflow, JSON contracts, provider adapters with mocked HTTP/process boundaries, timeline generation, composition output and media-check logic. A mock test is not proof that an actual ElevenLabs account, local font, HyperFrames/Chrome/FFmpeg installation or provider quota works. A real production render must be smoke-tested on the target machine and visually reviewed frame by frame.
