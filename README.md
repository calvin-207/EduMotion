# EduMotion

Agent-driven educational animation production pipeline. It turns curriculum-aligned learning objectives into reviewed scripts, storyboard data, synchronized narration, deterministic animation projects, and quality-checked video deliverables.

## Quick start

Python 3.11+:

```bash
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows: .venv\\Scripts\\activate
pip install -e ".[dev]"
edumotion init-demo
edumotion status projects/MATH-G4-001
pytest -q
```

## Architecture

- `src/edumotion/`: workflow engine, CLI and validators.
- `.workbuddy/skills/`: orchestration and production skills.
- `curriculum/grade4/`: editable chapter map; verify against the actual textbook edition.
- `schemas/`: machine-readable artifact contracts.
- `styles/` and `components/`: visual tokens and reusable animation component specifications.
- `projects/`: generated workspaces; `examples/`: safe sample inputs.

## Production stages

`task → research → questions → script → review → final_script → storyboard → voice → alignment → timeline → animation → render → inspection → delivery`

Review, final script and delivery require explicit human approval. File existence alone never means a stage is complete.

## Providers

WorkBuddy orchestrates; Lemo-Opuscar provides creative direction; ElevenLabs generates narration/alignment; HyperFrames is the canonical renderer; FFmpeg handles media inspection and post-processing. Verify provider versions and CLI before integration. Core tests require no API keys.

See `docs/` and `CONTRIBUTING.md`. The included MATH-G4-001 is intentionally non-approved because the textbook edition has not been confirmed.
