# Operations runbook

## First-time setup
1. Install Python 3.11+, Node.js 22.19+, npm, FFmpeg and FFprobe.
2. Install EduMotion with `pip install -e ".[dev]"`.
3. Copy `.env.example` to `.env`; set ElevenLabs API key and voice ID locally.
4. Confirm `HYPERFRAMES_CLI_VERSION=0.10.13`; do not float to latest in a reproducible pipeline.
5. Provide a licensed CJK WOFF2 with `edumotion compose PROJECT --font-file <font.woff2>`; the font is copied into the generated composition. Do not assume a system fallback exists in cloud rendering.
6. Check the task `style_id`; the Grade 4 lesson set uses `marker-sketch-v1`. You can override with `--style-id` without changing lesson content.

## Stage execution
- Start a stage before running its work.
- Verify prerequisites and approval states.
- Execute the responsible WorkBuddy Skill.
- Validate outputs and complete the stage.
- Stop at approval gates. Never approve on behalf of a human.
- Use `edumotion status <project>` after every transition.

## Recovery
- Preserve failed output and logs.
- Use `edumotion fail <project> <stage> "<reason>"` for a running failed stage.
- Correct the cause, then `edumotion invalidate <project> <stage>` and rerun.
- If a process crashed and left `.edumotion.lock`, verify no EduMotion process is running before removing the stale lock file.
- Never overwrite the last approved artifact. TTS refuses overwrite unless the explicit overwrite flag is supplied.
- After `edumotion render` / `snapshot` / `preview`, HyperFrames keeps a warm-check process (Node plus a headless Chrome) alive for about five minutes with `10_hyperframes/` as its working directory. While it lives, that directory cannot be moved or deleted. It exits on its own; CI disables it automatically. Do not kill unrelated processes to free the directory.

## Provider outage
Keep provider-dependent stages blocked; do not create fake MP3/MP4 placeholders. Continue only with independent research/script work where dependencies permit.

## Render acceptance
Run HyperFrames lint, check and review snapshots before render. After rendering, FFprobe must confirm video/audio streams, expected dimensions, frame rate, duration and A/V drift. Human review must still check pedagogy, formula correctness, CJK font rendering, clipping, pacing and subtitle readability.
