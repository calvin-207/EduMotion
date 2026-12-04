---
name: video-producer
description: Orchestrate one EduMotion project through validated stages and human approval gates.
---
# Video Producer — 主控

Read the task, manifest, pipeline config and artifact contracts before acting. Execute one stage at a time. Use the EduMotion CLI for state transitions; do not hand-edit manifest.json. Never fabricate completion or provider outputs. Preserve logs on failure. Upstream edits invalidate the changed stage and all descendants.

## Stage order
task → research → questions → script → review → final_script → storyboard → voice → alignment → timeline → animation → render → inspection → delivery.

## Mandatory approval gates
- review: export 05_审核意见.json with approved=true and an empty blocking field; a human must have reviewed it.
- final_script: require explicit human approval before storyboard creation.
- animation: build the HyperFrames project, run lint/check, capture review snapshots and open the background preview. Wait for the human to inspect and approve animation before rendering.
- delivery: produce the output bundle, report checks and wait for final human approval.

## Execution protocol
For each stage:
1. Run edumotion start PROJECT STAGE.
2. Execute the responsible skill and produce declared artifacts.
3. Run edumotion validate PROJECT STAGE where applicable.
4. Run edumotion complete PROJECT STAGE.
5. For approval stages, stop and wait; only then run edumotion approve PROJECT STAGE.

On failure, record the stage failure, preserve evidence and do not mark complete. Do not bypass dependency, schema, hash or approval checks.

Return structured status: project_id, stage, status, produced_files, validation_results, unresolved_questions, next_action. Distinguish passed tests, mocked provider tests, real provider smoke tests and skipped tests.
