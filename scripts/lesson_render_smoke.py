"""Lesson-level technical smoke: a real storyboard through the real CLI and renderer.

Drives the real ``edumotion`` command bodies (voice merge, align, timeline, compose, render,
inspect, deliver) on a scratch copy of a real lesson, then extracts one review frame per scene.

It is NOT a lesson approval and NOT a pipeline state-machine run:
- narration is synthetic silence with synthetic timing (never ElevenLabs, never paid);
- the paid provider class is replaced for the whole process, so it cannot be reached;
- the state machine is never run and no manifest is written;
- every output stays under ``build/`` and is labelled as a technical test.

Why it exists: unit tests mock the renderer and the three-scene smoke uses a toy storyboard.
Both missed defects of the real sample lesson (a text overflow that blocked rendering, and a
relative output path that buried the rendered MP4), which only showed up end to end.

Usage (from the repository root)::

    python scripts/lesson_render_smoke.py                   # full run at the task resolution
    python scripts/lesson_render_smoke.py --skip-render     # compose + lint/check only
    python scripts/lesson_render_smoke.py --lesson projects/MATH-G4-001
    python scripts/lesson_render_smoke.py --resolution 1280x720 --out build/lesson-render-smoke-720p
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from contextlib import contextmanager
from pathlib import Path
import shutil
import subprocess
import time

from dotenv import load_dotenv
from edumotion.media import extract_cover
from edumotion.providers.elevenlabs import ElevenLabsTTS
from edumotion.providers.hyperframes import HyperFramesError

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LESSON = ROOT / "examples/MATH-G4-001"
SYNTHETIC_PROVIDER = "synthetic-lesson-smoke"
SENTENCE_END = set("。！？!?.")
CLAUSE_END = set("，、；：,:;")
# Same local settings as the CLI (e.g. EDUMOTION_CJK_FONT on Windows); CI has no .env file.
load_dotenv(ROOT / ".env", override=False)


def _load_font_lookup():
    """Reuse the CJK font lookup of the sibling script CI runs (not an importable package)."""
    spec = importlib.util.spec_from_file_location(
        "edumotion_real_render_smoke", Path(__file__).with_name("real_render_smoke.py")
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module._resolve_cjk_font_source


def _synthetic_timing(text: str) -> tuple[list[float], list[float]]:
    """Deterministic, obviously-synthetic per-character timing for a technical test."""
    starts: list[float] = []
    ends: list[float] = []
    clock = 0.05
    for index, character in enumerate(text):
        duration = 0.2 if character.isdigit() else 0.12
        starts.append(round(clock, 4))
        ends.append(round(clock + duration, 4))
        clock += duration
        inside_number = (
            0 < index < len(text) - 1 and text[index - 1].isdigit() and text[index + 1].isdigit()
        )
        if character in SENTENCE_END and not inside_number:  # the "." of "27.4" ends nothing
            clock += 0.35
        elif character in CLAUSE_END and not inside_number:
            clock += 0.2
    return starts, ends


class _SilentSyntheticTTS(ElevenLabsTTS):
    """Stands in for the paid provider: silent MP3 plus synthetic alignment, no network."""

    def __init__(self, *args, **kwargs) -> None:
        # Dummy credentials whatever the environment holds: this process must never
        # carry or use a real key.
        kwargs.update(api_key="synthetic-test-key", voice_id="synthetic-test-voice")
        super().__init__(*args, **kwargs)

    def synthesize(self, text, audio_path, alignment_path, output_format="mp3_44100_128", overwrite=False):
        audio_path, alignment_path = Path(audio_path), Path(alignment_path)
        if audio_path.exists() or alignment_path.exists():
            raise RuntimeError("synthetic smoke refuses to overwrite an existing segment")
        audio_path.parent.mkdir(parents=True, exist_ok=True)
        starts, ends = _synthetic_timing(text)
        duration = ends[-1] + 0.25
        subprocess.run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
            "-i", "anullsrc=r=44100:cl=stereo", "-t", f"{duration:.3f}", "-c:a", "libmp3lame", str(audio_path),
        ], check=True)
        audio_bytes = audio_path.read_bytes()
        metadata = {
            "schema_version": 1, "provider": SYNTHETIC_PROVIDER, "voice_id": "synthetic-silent",
            "model_id": "synthetic-silent", "text": text,
            "alignment": {
                "characters": list(text),
                "character_start_times_seconds": starts,
                "character_end_times_seconds": ends,
            },
            "audio_sha256": hashlib.sha256(audio_bytes).hexdigest(),
        }
        alignment_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"audio_path": str(audio_path), "alignment_path": str(alignment_path)}

    def synthesize_segments(self, scenes, audio_path, alignment_path, *args, **kwargs):
        result = super().synthesize_segments(scenes, audio_path, alignment_path, *args, **kwargs)
        # The real merge labels the combined track "elevenlabs". This smoke must never
        # leave a file that claims the paid provider produced synthetic silence.
        merged_path = Path(alignment_path)
        merged = json.loads(merged_path.read_text(encoding="utf-8"))
        merged["provider"] = SYNTHETIC_PROVIDER
        merged_path.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return result


def _subset_cjk_font(source: Path, texts: list[str], target: Path) -> Path:
    from fontTools import subset as fonttools_subset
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
    options = fonttools_subset.Options()
    options.flavor = "woff2"
    subsetter = fonttools_subset.Subsetter(options=options)
    codepoints = {ord(char) for text in texts for char in text}
    codepoints.update(range(32, 127))
    subsetter.populate(unicodes=codepoints)
    subsetter.subset(font)
    font.flavor = "woff2"
    target.parent.mkdir(parents=True, exist_ok=True)
    font.save(target)
    return target


def _parse_resolution(value: str | None) -> dict[str, int] | None:
    if not value:
        return None
    try:
        width, height = (int(part) for part in value.lower().split("x", 1))
    except ValueError as exc:
        raise SystemExit("--resolution must look like 1280x720") from exc
    return {"width": width, "height": height}


def _section_summary(section: dict) -> dict:
    """Gate exactly like real_render_smoke (check.ok + warning-free lint); summarise the rest."""
    by_code: dict[str, int] = {}
    for finding in section.get("findings", []):
        key = f"{finding.get('severity', '?')}:{finding.get('code', '?')}"
        by_code[key] = by_code.get(key, 0) + 1
    return {
        "ok": section.get("ok"),
        "errorCount": section.get("errorCount", 0),
        "warningCount": section.get("warningCount", 0),
        "by_code": dict(sorted(by_code.items())),
    }


@contextmanager
def _single_run_lock(out: Path, stale_after_seconds: int = 3600):
    """One smoke run per output directory: two runs would delete each other's scratch files."""
    lock = out / ".smoke.lock"
    try:
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        age = time.time() - lock.stat().st_mtime
        if age < stale_after_seconds:
            raise SystemExit(
                f"another lesson smoke run holds {lock} (created {int(age)} s ago). "
                "Wait for it or pass a different --out."
            ) from exc
        lock.unlink()  # expired: the run that created it is gone
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        os.write(descriptor, f"pid={os.getpid()}\n".encode("ascii"))
        os.close(descriptor)
        yield
    finally:
        lock.unlink(missing_ok=True)


GENERATED_ARTIFACTS = (
    "08_旁白分段", "08_旁白.mp3", "08_旁白原始对齐.json", "08_旁白对齐.json",
    "09_时间轴.json", "09_字幕.srt",
    "11_预览.mp4", "11_封面.png", "11_质检.json",
    "output",
)
GENERATED_COMPOSITION_FILES = (
    "index.html", "compositions", "assets", "package.json", "EDUMOTION_RENDER_NOTES.md",
)


def _reset_scratch_project(out: Path, lesson: Path, task_overrides: dict) -> tuple[Path, Path]:
    """A scratch copy holding only the lesson sources. Returns (absolute path, path relative to cwd).

    The relative path is deliberate: the README documents relative PROJECT paths and the
    renderer rebases a relative --output, so this is the path shape real runs use.

    Generated files are removed in place and ``10_hyperframes/`` itself stays: after a
    non-interactive ``check`` HyperFrames keeps a warm-check process alive for a few minutes
    with the composition directory as its working directory, so that directory (and the
    pinned npm install inside it) must not be moved or deleted.
    """
    project = out / "project"
    project.mkdir(parents=True, exist_ok=True)
    leftovers = []
    relatives = [*GENERATED_ARTIFACTS, *(f"10_hyperframes/{name}" for name in GENERATED_COMPOSITION_FILES)]
    for relative in relatives:
        target = project / relative
        try:
            if target.is_dir():
                shutil.rmtree(target)
            else:
                target.unlink(missing_ok=True)
        except OSError:
            leftovers.append(relative)
    # Best effort only: HyperFrames appends its check reports there and the run reads
    # the newest one by modification time.
    shutil.rmtree(project / "10_hyperframes" / ".hyperframes", ignore_errors=True)
    if leftovers:
        raise SystemExit(
            f"cannot clear generated files in {project}: {', '.join(leftovers)}. "
            "A HyperFrames warm-check process may still hold them; retry in a few minutes."
        )
    for name in ("01_任务.json", "07_分镜.json"):
        shutil.copy2(lesson / name, project / name)
    if task_overrides:
        task = json.loads((project / "01_任务.json").read_text(encoding="utf-8"))
        task.update(task_overrides)
        (project / "01_任务.json").write_text(
            json.dumps(task, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    (project / "TECHNICAL_SMOKE_NOT_A_LESSON.txt").write_text(
        "Technical smoke output: synthetic silent narration, no pipeline state machine, "
        "no manifest, not a lesson, not approved, not ElevenLabs.\n", encoding="utf-8"
    )
    return project, Path(os.path.relpath(project, Path.cwd()))


def _assert_check(check: dict, expected_duration: float) -> dict:
    check_duration = float(check.get("layout", {}).get("duration") or 0)
    if abs(check_duration - expected_duration) > 0.25:
        raise RuntimeError(
            f"HyperFrames check duration mismatch: expected {expected_duration:.3f}s, "
            f"got {check_duration:.3f}s"
        )
    lint = check.get("lint", {})
    if lint.get("errorCount", 0) or lint.get("warningCount", 0):
        raise RuntimeError(
            "HyperFrames lint must be warning-free; "
            f"errors={lint.get('errorCount')}, warnings={lint.get('warningCount')}: "
            f"{json.dumps(lint.get('findings', []), ensure_ascii=False)[:2000]}"
        )
    return {
        name: _section_summary(check[name])
        for name in ("lint", "runtime", "layout", "motion", "contrast", "craft", "audio")
        if isinstance(check.get(name), dict)
    }


def _check_report_written_since(composition_dir: Path, since: float) -> dict | None:
    reports = [
        path for path in (composition_dir / ".hyperframes" / "artifacts" / "checks").glob("*.json")
        if path.stat().st_mtime >= since - 1
    ]
    if not reports:
        return None
    newest = max(reports, key=lambda path: path.stat().st_mtime)
    return json.loads(newest.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--lesson", default=str(DEFAULT_LESSON), help="Lesson directory holding 01_任务.json and 07_分镜.json.")
    parser.add_argument("--style-id", default=None, help="Visual style; defaults to the task style_id like edumotion compose.")
    parser.add_argument("--resolution", default=None, help="Override WxH, e.g. 1280x720, for faster iterations.")
    parser.add_argument("--quality", default="draft", choices=["draft", "looks", "standard", "high", "delivery"])
    parser.add_argument("--skip-render", action="store_true", help="Stop after composition lint/check.")
    parser.add_argument("--out", default=str(ROOT / "build/lesson-render-smoke"))
    args = parser.parse_args()
    # Absolute: everything below is derived from it and must not depend on the cwd.
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    with _single_run_lock(out):
        return _run(args, out)


def _run(args, out: Path) -> int:
    from edumotion import cli
    from edumotion.providers.hyperframes import HyperFramesRunner

    lesson = Path(args.lesson)
    source_task = json.loads((lesson / "01_任务.json").read_text(encoding="utf-8"))
    resolution = _parse_resolution(args.resolution) or source_task.get("resolution") or {}
    width, height = int(resolution.get("width", 1920)), int(resolution.get("height", 1080))
    fps = int(resolution.get("fps", 30))
    style_id = args.style_id or source_task.get("style_id") or "math-lab-v1"
    project, relative_project = _reset_scratch_project(out, lesson, {"resolution": resolution})

    # The two seams of the real CLI: the stage gate (this is not a state-machine run) and the
    # provider (replaced for the whole process, so the paid API is unreachable).
    cli._require_running = lambda _project, _stage: None
    cli.ElevenLabsTTS = _SilentSyntheticTTS
    commands = []

    cli.voice(relative_project, overwrite=False)
    commands.append("voice")
    cli.align_audio(relative_project)
    commands.append("align")
    cli.create_timeline(relative_project, fps=fps)
    commands.append("timeline")
    raw = json.loads((project / "08_旁白原始对齐.json").read_text(encoding="utf-8"))
    if raw.get("provider") != SYNTHETIC_PROVIDER:
        raise RuntimeError("the smoke narration must come from the synthetic provider")
    timeline = json.loads((project / "09_时间轴.json").read_text(encoding="utf-8"))

    font_file = None
    font_note = "no CJK font source; the composition relies on a host fallback font"
    try:
        font_source = _load_font_lookup()()
    except RuntimeError as exc:
        font_source = None
        font_note = str(exc)
    saved_font_env = os.environ.pop("EDUMOTION_CJK_FONT", None)
    try:
        cli.compose(relative_project, font_file=None, style_id=None)  # unfonted: collects the glyphs the film needs
    finally:
        if saved_font_env is not None:
            os.environ["EDUMOTION_CJK_FONT"] = saved_font_env
    if font_source is not None:
        composition_dir = project / "10_hyperframes"
        texts = [(composition_dir / "index.html").read_text(encoding="utf-8")]
        texts += [path.read_text(encoding="utf-8") for path in sorted((composition_dir / "compositions").glob("*.html"))]
        font_file = _subset_cjk_font(font_source, texts, out / "EduMotionCJK.woff2")
        font_note = f"subset {font_source.name} -> {font_file.name} ({font_file.stat().st_size} bytes)"
    cli.compose(relative_project, font_file=font_file, style_id=None)
    commands.append("compose")
    composition_dir = project / "10_hyperframes"

    expected_duration = float(timeline["total_duration_seconds"])
    if args.skip_render:
        checked = HyperFramesRunner().lint_and_check(composition_dir)
        sections = _assert_check(checked["check"], expected_duration)
    else:
        started = time.time()
        try:
            cli.render(relative_project, quality=args.quality)  # lint + check + render, as the README loop runs it
        except HyperFramesError:
            report = _check_report_written_since(composition_dir, started)
            if report is not None:
                (out / "hyperframes-check-failure.json").write_text(
                    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
                )
                print(json.dumps(report.get("layout", {}), ensure_ascii=False)[:4000])
            raise
        report = _check_report_written_since(composition_dir, started)
        if report is None:
            raise RuntimeError("HyperFrames wrote no check report")
        sections = _assert_check(report, expected_duration)
        commands.append("render")

    inspection = None
    if args.skip_render:
        render_result = "skipped"
    else:
        cli.inspect(relative_project)
        commands.append("inspect")
        cli.deliver(relative_project)
        commands.append("deliver")
        inspection = json.loads((project / "11_质检.json").read_text(encoding="utf-8"))
        if inspection["status"] != "needs_human_review":
            raise RuntimeError(f"render failed media acceptance: {inspection['checks']}")
        video = project / "output" / "成片.mp4"
        frames = out / "frames"
        shutil.rmtree(frames, ignore_errors=True)
        for number, scene in enumerate(timeline["scenes"], start=1):
            middle = (scene["start_seconds"] + scene["end_seconds"]) / 2
            extract_cover(video, frames / f"scene-{number:02d}-mid.png", at_seconds=middle)
        # Mid-motion frame of every animation event: a static mid-scene frame cannot show
        # whether a planned highlight/reveal/pulse really happened.
        for number, event in enumerate(timeline.get("animation_events", []), start=1):
            moment = float(event["start_seconds"]) + float(event["duration_seconds"]) * 0.5
            extract_cover(
                video,
                frames / f"event-{number:02d}-{event['scene_id']}-{event['action']}-{moment:.2f}s.png",
                at_seconds=moment,
            )
        extract_cover(video, frames / "frame-000.png", at_seconds=0)
        shutil.copy2(project / "output" / "封面.png", out / "cover.png")
        render_result = {
            "video_bytes": video.stat().st_size, "quality": args.quality, "inspection": inspection,
            "frames": f"{len(list(frames.iterdir()))} in frames/ "
                      f"({len(timeline['scenes'])} scene mid-frames, {len(timeline.get('animation_events', []))} animation events, first frame)",
        }

    summary = {
        "fixture": (
            "synthetic silent narration with synthetic timing driven through the real CLI command bodies; "
            "technical test only, not a lesson approval, no pipeline state"
        ),
        "lesson": str(lesson),
        "cli_commands": commands,
        "style_id": style_id,
        "resolution": {"width": width, "height": height, "fps": fps},
        "font": font_note,
        "voice": {
            "provider": raw["provider"],
            "audio_duration_seconds": raw.get("audio_duration_seconds"),
            "pause_after_seconds_by_scene": [seg.get("pause_after_seconds") for seg in raw.get("segments", [])],
        },
        "timeline": {
            "total_duration_seconds": timeline["total_duration_seconds"],
            "scenes": [
                {"scene_id": scene["scene_id"], "start_seconds": scene["start_seconds"], "end_seconds": scene["end_seconds"]}
                for scene in timeline["scenes"]
            ],
            "caption_count": len(timeline["captions"]),
            "animation_events": [
                {
                    "event_id": event.get("event_id"), "scene_id": event.get("scene_id"),
                    "action": event.get("action"), "target": event.get("target"),
                    "start_seconds": event.get("start_seconds"), "duration_seconds": event.get("duration_seconds"),
                    "trigger_text": event.get("trigger_text"),
                }
                for event in timeline.get("animation_events", [])
            ],
        },
        "hyperframes": {"sections": sections},
        "render": render_result,
    }
    (out / "report.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({key: summary[key] for key in ("cli_commands", "style_id", "resolution")}, ensure_ascii=False))
    print(json.dumps(summary["timeline"], ensure_ascii=False))
    print(f"Lesson technical smoke passed; render={summary['render'] if args.skip_render else 'ok'}; outputs in {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
