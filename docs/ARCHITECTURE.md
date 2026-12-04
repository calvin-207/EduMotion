# Architecture

EduMotion is a local-first, human-in-the-loop educational video production system. WorkBuddy orchestrates; Python owns workflow state, schemas, hashes, arithmetic checks, timeline mapping and media inspection; external providers are replaceable adapters; HyperFrames is the only canonical renderer.

## Layers

1. **Orchestration:** WorkBuddy master Skill and specialist Skills. It may not bypass CLI state transitions.
2. **Domain artifacts:** task, research, question log, draft, review, approved script, storyboard, voice, alignment, timeline, composition, render, inspection and delivery.
3. **Deterministic engine:** dependency graph, state machine, approval gates, SHA-256 input/output fingerprints, path safety, atomic manifest writes and schema/business-condition validation.
4. **Providers:** ElevenLabs timestamped TTS; HyperFrames pinned CLI; FFmpeg/FFprobe media tooling; Lemo-Opuscar style guidance.
5. **Workspace:** human-readable source artifacts plus machine-readable contracts and generated outputs.

## State and safety

A stage must be started before it can complete. Dependencies must be completed; approval-gated dependencies must be approved. Completion validates required outputs, JSON Schemas, output conditions and upstream input fingerprints. Approval rechecks both the current stage output and upstream input fingerprints. A changed artifact invalidates the stage and all transitive descendants.

Project paths must be relative and cannot traverse outside the workspace. Symlink artifacts are rejected. Manifest writes are atomic and project transitions use an exclusive lock. A stale lock must only be removed after verifying that no EduMotion process is active.

## Media pipeline

ElevenLabs returns audio plus original-character alignment. EduMotion verifies the returned characters match the submitted narration, probes actual audio duration, and maps each storyboard scene to its exact text span. It fails closed if scene text cannot be found. Captions are generated from actual character timestamps, never estimated from character count.

The composition builder emits a local HyperFrames project with seekable GSAP timelines, timed clips, local audio and pinned npm dependencies. A human approves the preview before rendering. FFprobe verifies the resulting MP4; automated checks still require visual/pedagogical review.

## Provider boundaries

Lemo-Opuscar contributes creative direction and style-guide input. Its independent renderer is not used in the production path. This prevents competing timeline/render engines and keeps output reproducible.
