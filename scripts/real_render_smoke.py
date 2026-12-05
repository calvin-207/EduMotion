"""Real renderer integration test with synthetic silence; NOT an approved lesson."""
import json
from pathlib import Path
import subprocess

from edumotion.composition import HyperFramesCompositionBuilder
from edumotion.providers.hyperframes import HyperFramesRunner
from edumotion.media import inspect_video, extract_cover

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build/render-smoke"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    audio = OUT / "synthetic-test-audio.mp3"
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
        "-i", "anullsrc=r=44100:cl=stereo", "-t", "12", "-c:a", "libmp3lame", str(audio)
    ], check=True)
    scene = {
        "scene_id": "S001",
        "title": "技术测试 · 非正式课",
        "learning_objective": "验证数学图形、中文字体和真实渲染",
        "narration": {"spoken_text": "测试", "display_text": "一亿 = 100000000"},
        "visual": {"component": "PlaceValue", "props": {"focus": "100000000"}}
    }
    scene2 = {
        "scene_id": "S002",
        "title": "技术测试 · 三角形",
        "learning_objective": "验证 SVG 数学图形",
        "narration": {"spoken_text": "测试", "display_text": "内角和 180°"},
        "visual": {"component": "TriangleAngleSum", "props": {"angles": [50, 60, 70]}}
    }
    scene3 = {
        "scene_id": "S003",
        "title": "技术测试 · 拆分与合并",
        "learning_objective": "验证图形拆分与合并动画",
        "narration": {"spoken_text": "先拆开，再合并。", "display_text": "6×5=(4+2)×5"},
        "visual": {"component": "AreaModel", "props": {"length": 6, "width": 5, "split_at": 4}}
    }
    timeline = {
        "total_duration_seconds": 12, "fps": 30,
        "scenes": [
            {"scene_id": "S001", "start_seconds": 0, "end_seconds": 4},
            {"scene_id": "S002", "start_seconds": 4, "end_seconds": 8},
            {"scene_id": "S003", "start_seconds": 8, "end_seconds": 12},
        ],
        "animation_events": [
            {"scene_id": "S003", "action": "split", "target": "area-parts", "start_seconds": 9.0,
             "duration_seconds": 0.7, "easing": "power2.out", "params": {"distance": 36}},
            {"scene_id": "S003", "action": "merge", "target": "area-parts", "start_seconds": 10.5,
             "duration_seconds": 0.5, "easing": "power2.out", "params": {"distance": 36}},
        ],
        "captions": [],
    }
    style_tokens = json.loads((ROOT / "styles/marker-sketch-v1/tokens.json").read_text(encoding="utf-8"))
    project = OUT / "hyperframes"
    storyboard = {"project_id": "SMOKE-ONLY", "scenes": [scene, scene2, scene3]}
    builder = HyperFramesCompositionBuilder()
    index = builder.build(
        project, storyboard, timeline, audio, style_tokens=style_tokens,
        resolution={"width": 1280, "height": 720, "fps": 30})
    source = subprocess.run(
        ["fc-match", "-f", "%{file}", "Noto Sans CJK SC"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    if not source or not Path(source).is_file():
        raise RuntimeError("Noto Sans CJK SC font was not found by fontconfig")
    from fontTools.subset import Options, Subsetter
    from fontTools.ttLib import TTCollection

    collection = TTCollection(source)
    font = collection.fonts[0]
    for candidate in collection.fonts:
        names = []
        for record in candidate["name"].names:
            if record.nameID in {1, 4, 16}:
                try:
                    names.append(record.toUnicode())
                except UnicodeDecodeError:
                    pass
        if any("SC" in name or "Simplified" in name for name in names):
            font = candidate
            break
    html_text = index.read_text(encoding="utf-8")
    options = Options()
    options.flavor = "woff2"
    subsetter = Subsetter(options=options)
    codepoints = {ord(char) for char in html_text}
    codepoints.update(range(32, 127))
    subsetter.populate(unicodes=codepoints)
    subsetter.subset(font)
    font.flavor = "woff2"
    font_path = OUT / "EduMotionCJK.woff2"
    font.save(font_path)
    builder.build(
        project, storyboard, timeline, audio, style_tokens=style_tokens, font_file=font_path,
        resolution={"width": 1280, "height": 720, "fps": 30})
    runner = HyperFramesRunner(timeout_seconds=300)
    try:
        result = runner.lint_and_check(project)
    except Exception:
        reports = sorted((project / ".hyperframes" / "artifacts" / "checks").glob("*.json"))
        if reports:
            report_text = reports[-1].read_text(encoding="utf-8")
            (OUT / "hyperframes-check-failure.json").write_text(report_text, encoding="utf-8")
            print("HYPERFRAMES_CHECK_REPORT_BEGIN")
            print(report_text)
            print("HYPERFRAMES_CHECK_REPORT_END")
        raise
    (OUT / "lint-check.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    video = OUT / "technical-test-not-a-lesson.mp4"
    runner.render(project, video, fps=30, quality="draft")
    report = inspect_video(video, expected_width=1280, expected_height=720, expected_fps=30, expected_duration=12)
    report["fixture"] = "synthetic silent audio; marker-sketch style; includes geometry and split/merge motion; not a teaching lesson; not ElevenLabs"
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    extract_cover(video, OUT / "frame.png", at_seconds=2)
    assert report["status"] == "needs_human_review", report
    print("Real HyperFrames media checks passed; this is a synthetic test only.")


if __name__ == "__main__":
    main()
