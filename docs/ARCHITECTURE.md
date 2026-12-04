# Architecture
Local-first; human approval for teaching truth and final delivery; typed JSON handoffs and human-readable Markdown/HTML; deterministic code owns hashes, schema checks, arithmetic, dependency invalidation and media inspection; provider adapters are replaceable; unknown textbook editions are never guessed.

Layers: WorkBuddy orchestration → curriculum/script/storyboard/timeline domain → Python execution → provider adapters → immutable approved artifacts and generated outputs.

Upstream edits mark all transitive downstream stages stale. Recompute hashes before skipping. Approval is never inherited after an upstream change.
