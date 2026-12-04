---
name: video-producer
description: Orchestrate one EduMotion project through validated stages and human approval gates.
---
# Video Producer — 主控

Read the task, manifest, pipeline config and artifact contracts before acting. Execute one stage at a time. Use the EduMotion CLI for state transitions; do not hand-edit manifest.json. Never fabricate completion or provider outputs. Preserve logs on failure. Upstream edits invalidate the changed stage and all descendants.

## Stage order
task → research → questions → script → review → final_script → storyboard preview/review → voice → alignment → timeline → animation → render → inspection → delivery.

## Mandatory approval gates
- review: 05_审核意见.json must have approved=true and an empty blocking field; a human must have reviewed it.
- final_script: require explicit human approval before storyboard production.
- storyboard: run `edumotion storyboard-preview PROJECT` to create 07_分镜预览.html and 07_分镜审核.json. A human must inspect every scene's math diagram, on-screen text and narration. Only proceed when approved=true and blocking is empty. This gate deliberately precedes ElevenLabs to avoid paying for narration before visuals are accepted.
- animation: build the HyperFrames project, run lint/check, capture review snapshots and open the background preview. Wait for human approval before rendering.
- delivery: produce the output bundle, report checks and wait for final human approval.

## Execution protocol
For each stage: run `edumotion start`, produce declared artifacts, run `edumotion validate`, then `edumotion complete`. For approval stages, stop and wait; only then run `edumotion approve`.

On failure, record the stage failure, preserve evidence and do not mark complete. Do not bypass dependency, schema, hash or approval checks. Return structured status: project_id, stage, status, produced_files, validation_results, unresolved_questions, next_action. Distinguish passed tests, mocked provider tests, real provider smoke tests and skipped tests.
