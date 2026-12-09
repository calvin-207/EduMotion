# 四年级数学探索 · 41节离线微课

覆盖课程选题池的全部41节跨版本候审课题，175幕分镜，123道带解析的练习。教材映射和人工教学审核未完成。

```bash
pip install -e ".[dev]"
python scripts/build_course_previews.py
```

打开 build/learning-previews/index.html，选择课程，逐幕学习、做题并查看反馈。GitHub Actions 会生成 ZIP 工件 learning-previews 以及 Chromium 截图。每节课使用同一套生产组件；网页预览无配音，不代表已完成 HyperFrames 视频渲染。

## 真实渲染冒烟测试

`python scripts/real_render_smoke.py` 使用 FFmpeg 合成无声测试音频、HyperFrames 生成短测试视频并用 ffprobe 检查媒体参数。不使用真实教学旁白或付费 API，不改变任何人工审核状态。实际结果以 `Real render smoke` CI 日志和工件为准。

## 课程级端到端技术冒烟

`python scripts/lesson_render_smoke.py` 把一节课的真实分镜（默认 `examples/MATH-G4-001`）装进 `build/lesson-render-smoke/project/` 这个临时目录，用真实的 `edumotion` 命令体依次执行语音合并、对齐、时间轴、HyperFrames 合成、lint/check、渲染、质检和交付，并给每幕抽一帧到 `build/lesson-render-smoke/frames/`。旁白是合成静音、时间戳是合成的，不运行状态机、不写 manifest，所以它只证明技术链路，不是教学视频，也不代表任何人工批准。三幕技术测试看不到真实课程的问题（例如曾让样板课渲染受阻的文字溢出、让成片被写到错位目录的相对路径），两个冒烟都要跑。
