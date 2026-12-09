# Workflow contracts

| Stage | Main output | Gate |
|---|---|---|
| task | 01_任务.json | task schema |
| research | 02_资源.md | source provenance and edition identity |
| questions | 03_疑问.md | no unresolved P0 |
| script | 04_初稿.md | learning objective coverage |
| review | 05_改稿.html, 05_审核意见.json | human approval; approved=true; blocking empty |
| final_script | 06_定稿.md | explicit human approval |
| storyboard | 07_分镜.json, 07_分镜预览.html, 07_分镜审核.json | schema validation and human approval before TTS |
| voice | 08_旁白.mp3, 08_旁白原始对齐.json, 08_旁白分段/*.mp3, 08_旁白分段/*.json | per-scene cache, scene-level pauses validated before any paid call, provider output, exact original-text alignment |
| alignment | 08_旁白对齐.json | measured audio duration and monotonic timestamps |
| timeline | 09_时间轴.json, 09_字幕.srt | timeline schema; pictures contiguous from 0.0 to the audio end; scenes mapped to exact narration text; animation events anchored to character timestamps |
| animation | 10_hyperframes/index.html, compositions/*.html, package.json, assets/voiceover.mp3, assets/fonts/* | HyperFrames root timeline plus one seekable subcomposition per shot; human preview approval |
| render | 11_预览.mp4 | HyperFrames lint/check and render success |
| inspection | 11_质检.json | ffprobe checks pass; status needs_human_review |
| delivery | output/成片.mp4, 字幕.srt, 封面.png | explicit human approval |

## State machine

A stage must be started before completion. Every dependency must be completed; if the dependency has an approval gate, it must be approved. Completion requires every declared artifact and all configured JSON Schemas/conditions to pass. Approval rechecks both the stage output hash and all upstream input hashes.

The storyboard approval gate intentionally precedes voice generation. Reviewers inspect a no-audio HTML preview before any ElevenLabs usage or cost.

A changed artifact must invalidate its stage and every downstream stage. Do not edit an approved artifact in place; create a new revision, invalidate the stage and rerun.

## Timeline truth

Provider-returned character timestamps are authoritative. Do not estimate word timing from character count or storyboard estimates. EduMotion maps each scene's exact spoken text into the original-text alignment and fails closed if the text cannot be found. Captions are derived from those timestamps.

Captions are cut by clause packing, not at every punctuation mark. Sentence punctuation (。！？!?； and a `.` outside a number) and the separators between scenes always end a caption. Clause punctuation (，、： and `,` `;` `:` outside a number) is only a mergeable boundary: clauses are packed greedily onto one line while the line stays within 18 characters and 4.5 s. A run without punctuation is cut at those same limits, and a `.` or `,` inside a number (`3.17`, `1,000`) never breaks a line. Each caption starts at the provider start of its first character and ends at the provider end of its last one; no timestamp is shifted or estimated.

Scene pictures never leave a blank frame. Only picture boundaries are derived; the timestamps underneath keep the provider's values:

- The first picture starts at 0.0 even when the first spoken character starts later.
- Every other picture starts at its own first spoken character and holds until the next picture starts, so the picture that precedes a scene covers any silence after its speech: an explicit `pause_after_seconds` or provider leading/trailing silence.
- Only the last picture is trimmed: it holds `hold_seconds` (default 0.6) after its speech ends and stops at the measured audio duration.

A scene may declare `pause_after_seconds` (0 to 8) in the storyboard: silence merged into the narration after that scene instead of the default 0.12 s inter-scene gap. Nothing is inserted after the final scene. See the voice stage in the provider contracts.

## Animation event timing

A scene's optional `animation_plan` may bind an event to an exact `trigger_text`. The timeline builder finds that phrase in the scene's spoken text and resolves its start time from the provider's character alignment. Scene-relative offsets are available for nonverbal cues. Only whitelisted actions, targets, easing and numeric parameters are accepted. Never estimate word timing from character counts.

## Visual style

Each task selects a versioned `style_id`; the default Grade 4 course uses `marker-sketch-v1`. Override at composition time with `edumotion compose PROJECT --style-id math-visualization-v1`. A licensed CJK WOFF2 can be embedded using `--font-file`.
