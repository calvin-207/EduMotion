# EduMotion

**EduMotion** is an agent-driven educational animation production system. It converts a learning objective into a reviewed script, storyboard, timestamped narration, synchronized timeline, editable HyperFrames composition, quality-checked MP4 and delivery bundle.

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

`task → research → questions → script → review → final_script → storyboard preview/review → voice → alignment → timeline → animation → render → inspection → delivery`

Human approval gates:
- `review`: the review JSON must explicitly say approved and have no blocking issue.
- `final_script`: human approval is required before storyboard production.
- `storyboard`: inspect `07_分镜预览.html` and approve `07_分镜审核.json` before spending ElevenLabs credits.
- `animation`: inspect HyperFrames preview/snapshots and approve before rendering.
- `delivery`: approve the technically checked final bundle before publishing.

The manifest enforces dependency state, approval gates, output hashes, input hashes, artifact existence and configured JSON Schemas. Upstream changes invalidate the changed stage and all downstream stages.

## CLI production loop

Run commands from the repository root. WorkBuddy should orchestrate the stages and never bypass human gates.

```bash
edumotion start projects/MATH-G4-001 task
edumotion validate projects/MATH-G4-001 task
edumotion complete projects/MATH-G4-001 task
# Repeat start / complete for research, questions and script.

edumotion start projects/MATH-G4-001 review
# Open 05_改稿.html, export 05_审核意见.json, then:
edumotion complete projects/MATH-G4-001 review
edumotion approve projects/MATH-G4-001 review

# Complete and approve final_script before storyboard.
edumotion start projects/MATH-G4-001 storyboard
# Create/update 07_分镜.json, then generate the no-audio review page:
edumotion storyboard-preview projects/MATH-G4-001
# Open 07_分镜预览.html; edit 07_分镜审核.json after a human review.
edumotion complete projects/MATH-G4-001 storyboard
edumotion approve projects/MATH-G4-001 storyboard

# Only after storyboard approval, generate paid narration:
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

The sample project is intentionally **not approved** because human review has not happened. It is an independent enrichment lesson, not a claim of alignment to a particular textbook edition.

## Architecture

- `src/edumotion/`: Python workflow engine, CLI, math/timeline validators, media checks and providers.
- `.workbuddy/skills/`: orchestration and focused production Skills.
- `curriculum/grade4/`: cross-edition topic map and 41-lesson candidate backlog; verify against the learner's actual textbook.
- `schemas/`: task, review, storyboard, alignment, timeline and quality contracts.
- `styles/`: five original EduMotion visual systems, style guides and reusable tokens. The Grade 4 lesson set defaults to the marker-on-white-paper adaptation.
- `components/`: deterministic educational animation component catalog.
- `motions/` (timeline contract in `docs/MOTION_EVENTS.md`): whitelisted, seekable motion events bound to exact narration words.

The HyperFrames composition is split into one subcomposition per shot. The real render smoke workflow checks CJK font embedding, HyperFrames lint/check, and a synthetic MP4 render. It does not call ElevenLabs or approve a lesson.
- `examples/`: non-approved sample project; `projects/`: working production projects.

## Providers

- **WorkBuddy** orchestrates Skills and stage transitions.
- **Lemo-Opuscar** is used for creative-direction/style guidance; approved choices are normalized into versioned EduMotion tokens.
- **ElevenLabs** generates per-scene speech and original-character timestamps; scene MP3s are cached and merged with aligned pause offsets.
- **HyperFrames** is the sole canonical HTML-to-MP4 renderer.
- **FFmpeg/FFprobe** perform media probing, cover extraction and technical inspection.

HyperFrames CLI and GSAP versions are pinned in generated projects. The first CLI target is HyperFrames 0.10.13. Local rendering requires Node.js 22.19+ and FFmpeg.

## Test boundaries

`pytest` and GitHub Actions test the Python workflow, JSON contracts, provider adapters with mocked HTTP/process boundaries, timeline generation, composition output and media-check logic. A mock test is not proof that an actual ElevenLabs account, local font, HyperFrames/Chrome/FFmpeg installation or provider quota works. A real production render must be smoke-tested on the target machine and visually reviewed frame by frame.


## Curriculum audit and Marker on Paper style

- Audit the 41 Grade 4 lesson packages: `python scripts/audit_curriculum.py --json-out build/curriculum-audit.json`.
- Download the OFL handwriting fonts: `python scripts/download_fonts.py`. Marker-style `edumotion compose` also prepares the fonts automatically.
- The Marker on Paper adaptation, its HyperFrames limitations and remaining style gates are documented in `styles/marker-sketch-v1/STYLE.md` and `styles/marker-sketch-v1/STYLE_ADAPTATION.md`.

A structural audit pass does not approve educational content or publish a lesson. Script and storyboard review remain human gates.
