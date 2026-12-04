# EduMotion
Agent-driven educational animation production pipeline. It turns curriculum-aligned learning objectives into reviewed scripts, storyboard data, synchronized narration, deterministic animation projects, and quality-checked video deliverables.

## Quick start
Python 3.11+: `pip install -e ".[dev]"`, then `edumotion init-demo`, `edumotion status projects/MATH-G4-001`, `pytest -q`.

## Architecture
- `src/edumotion/`: workflow engine, CLI, validators.
- `.workbuddy/skills/`: orchestration and production skills.
- `curriculum/grade4/`: editable chapter map; verify against the actual textbook edition.
- `schemas/`: machine-readable artifact contracts.
- `styles/`, `components/`: visual tokens and reusable animation component specs.
- `projects/`: generated workspaces; `examples/`: safe sample inputs.

## Stages
task → research → questions → script → review → final_script → storyboard → voice → alignment → timeline → animation → render → inspection → delivery.

Human approval is required for review, final script, and final delivery. File existence alone never means a stage is complete.

## Providers
WorkBuddy orchestrates; Lemo-Opuscar provides creative direction; ElevenLabs generates speech/alignment; HyperFrames is canonical renderer; FFmpeg handles media inspection/post-processing. Verify provider versions and CLI before integration. Core tests require no API keys. See docs/.
