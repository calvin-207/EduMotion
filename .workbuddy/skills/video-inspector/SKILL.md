---
name: video-inspector
description: Run technical media checks and prepare the human visual quality gate.
---
# Video Inspector

Run FFprobe on 11_预览.mp4 and verify video/audio streams, dimensions, fps, duration and A/V drift against 01_任务.json and 09_时间轴.json. Extract 11_封面.png. Write 11_质检.json with status needs_human_review only when every technical check passes; otherwise status failed. The pipeline refuses to complete inspection when the status is failed.

Technical checks cannot certify teaching correctness, visual quality, CJK font coverage, formula legibility or subtitle pacing. Inspect HyperFrames review snapshots and record remaining concerns for a human reviewer. Never label a mock render as a real production pass.
