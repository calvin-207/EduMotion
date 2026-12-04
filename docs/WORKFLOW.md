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
| voice | 08_旁白.mp3, 08_旁白原始对齐.json | provider output and alignment schema |
| alignment | 08_旁白对齐.json | measured audio duration and monotonic timestamps |
| timeline | 09_时间轴.json, 09_字幕.srt | timeline schema; scenes mapped to exact narration text |
| animation | 10_hyperframes/index.html, package.json, assets/voiceover.mp3 | HyperFrames contract; human preview approval |
| render | 11_预览.mp4 | HyperFrames lint/check and render success |
| inspection | 11_质检.json | ffprobe checks pass; status needs_human_review |
| delivery | output/成片.mp4, 字幕.srt, 封面.png | explicit human approval |

## State machine

A stage must be started before completion. Every dependency must be completed; if the dependency has an approval gate, it must be approved. Completion requires every declared artifact and all configured JSON Schemas/conditions to pass. Approval rechecks both the stage output hash and all upstream input hashes.

The storyboard approval gate intentionally precedes voice generation. Reviewers inspect a no-audio HTML preview before any ElevenLabs usage or cost.

A changed artifact must invalidate its stage and every downstream stage. Do not edit an approved artifact in place; create a new revision, invalidate the stage and rerun.

## Timeline truth

Provider-returned character timestamps are authoritative. Do not estimate word timing from character count or storyboard estimates. EduMotion maps each scene's exact spoken text into the original-text alignment and fails closed if the text cannot be found. Captions are derived from those timestamps.
