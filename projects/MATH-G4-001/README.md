# MATH-G4-001：一亿有多大？（生产项目）

面向小学四年级的独立拓展微课，不绑定出版社或教材页码。本目录由 `edumotion init-demo` 从 `examples/MATH-G4-001`（保持原样的未批准样板）复制而来，是走生产管线的正式工作目录。

## 当前状态（2026-12-09）

| 阶段 | 状态 | 说明 |
|---|---|---|
| task / research / questions / script | completed | script 于 2026-12-09 按项目所有者指示修订 S002 旁白后重走 |
| review | **approved** | 2026-12-08 确认“通过”；2026-12-09 所有者指定把 S002 的展示记法改为可朗读说法后重新批准，见 `05_审核意见.json` |
| final_script | **approved** | 定稿旁白与审核稿、分镜三处逐字一致 |
| storyboard | **approved** | 2026-12-09 所有者确认“分镜通过”（分镜 v7），见 `07_分镜审核.json` |
| voice 及之后 | 未开始 | 下一步是付费配音，需先在 `.env` 配好 `ELEVENLABS_API_KEY` / `ELEVENLABS_VOICE_ID` |

以 `edumotion status projects/MATH-G4-001` 为准。

## 本版相对样板的变化

- **S002 旁白**：把展示记法“一亿可以写成1 | 0000 | 0000。”改为“一亿可以分成三级来写：亿级是一，万级是四个零，个级也是四个零。”（语音合成无法朗读竖线，字幕也会在数字中间断开）。其余七幕旁白未改。
- 屏幕文字去重：S001“先猜一猜，再看答案”；S004“100组，每组100万，合起来是1亿”；S006“27年 ≈ 9,855天，还差145天”
- 按定稿配音提示新增停顿：S001 后 1 秒、S007 后 3 秒（`pause_after_seconds`）
- 动画计划：S002 数位分组在旁白说到“亿级是一”时依次高亮；S004 100 个大格逐个点亮后高亮总量算式；S005 / S006 结论随旁白高亮

## 继续生产

```bash
# 配音（付费）。第一幕的真实配音同时是对齐探测：若中文对齐与提交文本不一致，
# 只有这一幕会产生费用，且不会留下任何旁白产物。
edumotion start projects/MATH-G4-001 voice
edumotion voice projects/MATH-G4-001
edumotion complete projects/MATH-G4-001 voice

# 之后按 README 的 CLI production loop：
# alignment → timeline → animation（人工预览批准）→ render → inspection → delivery（人工批准）
```

若要修改分镜或旁白：它们都已批准，须先失效对应阶段（`edumotion invalidate projects/MATH-G4-001 storyboard` 或 `script`）再重新走人工审核。

## 不花钱的技术验证

`python scripts/lesson_render_smoke.py --lesson projects/MATH-G4-001` 用合成静音把这份分镜装进 `build/lesson-render-smoke/project/`，驱动真实的 `edumotion` 命令体一路跑到 `output/成片.mp4`，并把逐幕画面与每个动画进行中的帧抽到 `build/lesson-render-smoke/frames/`。它是技术测试，不是配音（时间戳是合成的，不能判断语速），也不改变上面任何阶段的状态。

素材顺序：01任务 → 02资源 → 03疑问 → 04初稿 → 05改稿/审核意见 → 06定稿 → 07分镜/预览/审核意见 → 08旁白与对齐 → 09时间轴 → 10动画工程 → 11质检与交付。
