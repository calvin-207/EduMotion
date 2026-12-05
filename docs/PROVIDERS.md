# Provider contracts

- WorkBuddy orchestrates one stage at a time.
- Lemo-Opuscar provides creative direction and normalized style assets; it is not the canonical renderer.
- ElevenLabs creates narration and timestamp alignment; persist audio and alignment separately; re-align after edits.
- HyperFrames is the canonical HTML/CSS/JS renderer. Pin and verify its version/CLI; never invent flags.
- FFmpeg probes, muxes and normalizes media. Capture exit codes and stderr.

Mocked tests do not prove real provider connectivity. Keep secrets in environment variables.


## 分段旁白生产

`edumotion voice PROJECT` 按分镜逐幕调用 ElevenLabs `with-timestamps`，将每幕 MP3 与字符级时间戳缓存在 `08_旁白分段/`。仅文本、音色、模型和音频哈希均匹配时才复用缓存；单幕修改不会强制重做其他幕。合并时插入短停顿、生成 `08_旁白.mp3` 与 `08_旁白原始对齐.json`，并将每幕字符时间戳平移到最终音轨。`--overwrite` 可重建失效分段；单幕超过 4500 字时要求先拆镜头。真实 API 配音仍需用户配置 ElevenLabs 凭据并承担服务费用。
