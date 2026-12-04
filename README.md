# EduMotion

Agent-driven educational animation production system. EduMotion turns curriculum-aligned learning objectives into reviewed scripts, storyboard data, synchronized narration, deterministic animation projects, and quality-checked video deliverables.

> Initial implementation focuses on a reliable local-first pipeline and a Grade 4 mathematics reference curriculum. External providers are adapters; the core pipeline remains testable without API credentials.

## Goals

- Curriculum-aware content production with explicit source and fact checks.
- Human approval gates for learning content and final delivery.
- Typed, versioned artifacts between stages (Markdown for people, JSON for machines).
- Deterministic tools for schema validation, arithmetic checks, dependency invalidation, and manifests.
- Incremental rebuilds: only downstream artifacts of changed inputs become stale.
- Provider adapters for WorkBuddy, Lemo-Opuscar, ElevenLabs, HyperFrames, and FFmpeg.
- Reproducible tests and a runnable demo that does not require paid services.

## Quick start

Requirements: Python 3.11+.

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
edumotion init-demo
edumotion validate projects/MATH-G4-001
edumotion status projects/MATH-G4-001
pytest
```

The demo creates a project workspace with sample curriculum research, script, storyboard, and schemas. Provider calls are disabled unless explicitly configured.

## Architecture

- `src/edumotion/`: workflow engine, artifact contracts, validators, provider interfaces, CLI.
- `.workbuddy/skills/`: orchestrator and focused production skills.
- `curriculum/grade4/`: chapter map and editable knowledge-point catalog. Verify against the child's actual textbook edition before teaching.
- `schemas/`: JSON Schema contracts.
- `styles/`: visual identity and design tokens.
- `components/`: reusable math-animation component specifications.
- `templates/`: human-readable artifact templates.
- `projects/`: generated project workspaces (demo included).
- `tests/`: unit, integration, contract, and end-to-end tests.

## Production stages

`task → research → questions → script → review → final_script → storyboard → voice → alignment → timeline → animation → render → inspection → delivery`

Stages declare inputs, outputs, dependencies, validators, and approval requirements in `config/pipeline.yaml`. A stage is never marked complete just because a file exists: its contract and validators must pass.

## Provider configuration

Copy `.env.example` to `.env`. Never commit API keys.

- ElevenLabs: optional TTS provider. The core pipeline accepts an externally generated audio file and alignment JSON; provider integration is opt-in.
- HyperFrames: renderer adapter invokes a configured command/project. The core does not assume a specific CLI until the installed version is verified.
- Lemo-Opuscar: treated as a creative-direction provider. Exported style guidance is normalized into `styles/<style-id>/`.
- WorkBuddy: skills in `.workbuddy/skills/` define orchestration instructions and tool contracts.

See `docs/PROVIDERS.md`.

## Quality gates

1. Research gate: source provenance and unresolved P0 questions.
2. Script gate: learning objective coverage, grade suitability, and math checks.
3. Storyboard gate: every scene maps to a learning objective and narration segment.
4. Voice/timeline gate: real audio duration and alignment are authoritative.
5. Render gate: video stream, dimensions, frame rate, duration, audio, and black-frame checks.
6. Human approval: educational accuracy and final video review.

Automated checks support—not replace—human review of pedagogy and rendered visuals.

## Safety and accuracy

- Do not invent textbook edition, page numbers, curriculum standards, citations, or provider capabilities.
- Store source URL/title/access date and the exact claim supported.
- Use Decimal or integer arithmetic for checks; never use binary floating-point for money or exact decimal curriculum examples.
- A child-facing video must distinguish exact facts, estimates, and illustrative assumptions.
- No student personal data is required.

## Development

```bash
ruff check .
mypy src
pytest -q
```

See `docs/ARCHITECTURE.md`, `docs/WORKFLOW.md`, `docs/TESTING.md`, and `CONTRIBUTING.md`.
