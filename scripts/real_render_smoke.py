"""Real renderer integration test with synthetic silence; NOT an approved lesson."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

from edumotion.composition import HyperFramesCompositionBuilder
from edumotion.providers.hyperframes import HyperFramesRunner
from edumotion.providers.elevenlabs import ElevenLabsTTS
from edumotion.media import inspect_video, extract_cover
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build/render-smoke"
# Same local settings as the CLI (e.g. EDUMOTION_CJK_FONT on Windows); CI has no .env file.
load_dotenv(ROOT / ".env", override=False)


def _resolve_cjk_font_source() -> Path:
    """Prefer fontconfig Noto (CI/Linux); fall back to EDUMOTION_CJK_FONT (e.g. Windows)."""
    if shutil.which("fc-match"):
        source = subprocess.run(
            ["fc-match", "-f", "%{file}", "Noto Sans CJK SC"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        if source and Path(source).is_file():
            return Path(source)
    fallback = os.getenv("EDUMOTION_CJK_FONT")
    if fallback and Path(fallback).is_file():
        return Path(fallback)
    raise RuntimeError(
        "no CJK font source: install fontconfig with Noto Sans CJK SC, "
        "or set EDUMOTION_CJK_FONT to a local TTF/OTF/TTC file"
    )


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    audio = OUT / "synthetic-test-audio.mp3"
    voice_fixture = OUT / "synthetic-voice-segment.mp3"
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
        "-i", "anullsrc=r=44100:cl=stereo", "-t", "12", "-c:a", "libmp3lame", str(audio)
    ], check=True)
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
        "-i", "anullsrc=r=44100:cl=stereo", "-t", "1", "-c:a", "libmp3lame", str(voice_fixture)
    ], check=True)

    class FakeTTS(ElevenLabsTTS):
        def synthesize(self, text, audio_path, alignment_path, output_format="mp3_44100_128", overwrite=False):
            audio_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(voice_fixture, audio_path)
            audio_bytes = audio_path.read_bytes()
            alignment = {
                "characters": list(text),
                "character_start_times_seconds": [0.1 + index * 0.12 for index in range(len(text))],
                "character_end_times_seconds": [0.2 + index * 0.12 for index in range(len(text))],
            }
            metadata = {
                "schema_version": 1, "provider": "elevenlabs", "voice_id": self.voice_id,
                "model_id": self.model_id, "text": text, "alignment": alignment,
                "audio_sha256": hashlib.sha256(audio_bytes).hexdigest(),
            }
            alignment_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
            return {"audio_path": str(audio_path), "alignment_path": str(alignment_path)}

    fake_tts = FakeTTS(api_key="synthetic-test-key", voice_id="synthetic-test-voice")
    # A leftover merge from an older code version (other pause plan/format) is stale by
    # design; rebuild it from scratch so a local re-run never fails on old build output.
    for stale in (OUT / "voice-segment-smoke.mp3", OUT / "voice-segment-smoke.json"):
        stale.unlink(missing_ok=True)
    voice_result = fake_tts.synthesize_segments(
        [
            {"scene_id": "S001", "narration": {"spoken_text": "你好"}},
            {"scene_id": "S002", "narration": {"spoken_text": "数学"}},
        ],
        OUT / "voice-segment-smoke.mp3",
        OUT / "voice-segment-smoke.json",
        ffmpeg_bin="ffmpeg",
        ffprobe_bin="ffprobe",
    )
    if voice_result["characters_aligned"] != len("你好\n数学") or voice_result["duration_seconds"] <= 0:
        raise RuntimeError("synthetic per-scene voice merge failed")
    if not fake_tts.synthesize_segments(
        [
            {"scene_id": "S001", "narration": {"spoken_text": "你好"}},
            {"scene_id": "S002", "narration": {"spoken_text": "数学"}},
        ],
        OUT / "voice-segment-smoke.mp3",
        OUT / "voice-segment-smoke.json",
        ffmpeg_bin="ffmpeg",
        ffprobe_bin="ffprobe",
    )["cached"]:
        raise RuntimeError("synthetic per-scene voice cache did not hit")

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
    source = _resolve_cjk_font_source()
    from fontTools.subset import Options, Subsetter
    from fontTools.ttLib import TTCollection, TTFont

    if source.suffix.lower() == ".ttc":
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
    else:
        font = TTFont(source)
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
        check_duration = float(result["check"].get("layout", {}).get("duration") or 0)
        if abs(check_duration - 12.0) > 0.25:
            raise RuntimeError(
                f"HyperFrames check duration mismatch: expected 12s, got {check_duration:.3f}s"
            )
        duration_warnings = [
            finding for finding in result["check"].get("lint", {}).get("findings", [])
            if finding.get("code") == "clip_ends_past_root_duration"
        ]
        if duration_warnings:
            raise RuntimeError(f"HyperFrames root timeline clips scenes: {duration_warnings}")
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
    lint_summary = result.get("check", {}).get("lint", {})
    if lint_summary.get("errorCount", 0) or lint_summary.get("warningCount", 0):
        raise RuntimeError(
            "HyperFrames lint must be warning-free; "
            f"errors={lint_summary.get('errorCount')}, warnings={lint_summary.get('warningCount')}"
        )
    video = OUT / "technical-test-not-a-lesson.mp4"
    runner.render(project, video, fps=30, quality="draft")
    report = inspect_video(video, expected_width=1280, expected_height=720, expected_fps=30, expected_duration=12)
    report["fixture"] = "synthetic silent audio; marker-sketch style; includes geometry and split/merge motion; not a teaching lesson; not ElevenLabs"
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if report["status"] != "needs_human_review":
        raise RuntimeError(f"real render failed media acceptance: {report}")
    extract_cover(video, OUT / "frame.png", at_seconds=2)
    print("Real HyperFrames media checks passed; this is a synthetic test only.")


if __name__ == "__main__":
    main()
