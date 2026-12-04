# 大数系列离线学习预览

八套候审教学课题、43幕分镜、24道练习。预览复用生产动画的确定性数学图形，不需要联网、语音配额或视频渲染。

运行：
```bash
pip install -e ".[dev]"
python scripts/build_course_previews.py
```
打开 build/learning-previews/index.html，选择课题，逐幕学习、做题并查看反馈。GitHub Actions 上传可直接解压打开的 learning-previews 工件。

预览不等于 HyperFrames 有声视频；动画时间轴、语音、视觉验收仍按正式工作流执行。真实教材映射和人工教研审核尚未完成。
