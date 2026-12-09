# Provider contracts

- WorkBuddy orchestrates one stage at a time.
- Lemo-Opuscar provides creative direction and normalized style assets; it is not the canonical renderer.
- ElevenLabs creates narration and timestamp alignment; persist audio and alignment separately; re-align after edits.
- HyperFrames is the canonical HTML/CSS/JS renderer. Pin and verify its version/CLI; never invent flags.
- FFmpeg probes, muxes and normalizes media. Capture exit codes and stderr.

Mocked tests do not prove real provider connectivity. Keep secrets in environment variables.


## 分段旁白生产

`edumotion voice PROJECT` 按分镜逐幕调用 ElevenLabs `with-timestamps`，将每幕 MP3 与字符级时间戳缓存在 `08_旁白分段/`。仅文本、音色、模型和音频哈希均匹配时才复用单幕缓存；单幕修改不会强制重做其他幕，调整停顿也不会触发任何一幕重新合成。

场景可带可选字段 `pause_after_seconds`（数值，0 ≤ x ≤ 8）：该幕旁白之后在合并音轨里插入的静音秒数，取代默认幕间间隔 0.12 秒；末幕之后不插入。布尔、NaN、无穷、非数值或越界值在任何付费调用之前即报错，并指明场景。

合并时生成 `08_旁白.mp3` 与 `08_旁白原始对齐.json`，并将每幕字符时间戳平移到最终音轨（幕间以零长度的 `\n` 分隔符相接，位于停顿末尾；时间戳保持单调）。合并元数据记录每幕实际采用的停顿（`segments[].pause_after_seconds`）以及输出格式及其采样率/码率。合并旁白只有在文本、音色、模型、音频哈希、停顿方案和输出格式全部一致时才复用；否则必须 `--overwrite` 重建——重建只重新合并并复用已缓存的分段，不产生新的 ElevenLabs 调用。`--overwrite` 也可重建失效分段；单幕超过 4500 字时要求先拆镜头。真实 API 配音仍需用户配置 ElevenLabs 凭据并承担服务费用。

时间轴规则见 WORKFLOW.md「Timeline truth」：首幕画面从 0.0 开始，每个非末幕持续到下一幕开始，末幕在语音结束后保持 `hold_seconds` 且不超过音频总长；字符与字幕时间戳原样保留供应商值。
