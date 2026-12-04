# Operations runbook

## Create a project
Copy a project brief into 01_任务.json, validate it against schemas/task.schema.json, then create the project workspace. Never infer the textbook edition from grade/location.

## Run a stage
1. Check stage prerequisites and current manifest.
2. Confirm all required inputs exist and upstream states are approved/completed.
3. Run the responsible WorkBuddy skill.
4. Validate every output against its schema/checklist.
5. Record stage state and artifact hash.
6. Stop at human approval gates.

## Recover
- Preserve failed output and logs under the stage's logs directory.
- Mark failed stage as failed with error summary.
- Correct the cause, invalidate affected downstream stages, and rerun.
- Never delete or overwrite the last approved artifact; write revisions with explicit versioning.

## Provider outage
Keep provider-dependent stages blocked; do not create fake MP3/MP4 placeholders. Continue only with independent research/script work where dependencies permit.
