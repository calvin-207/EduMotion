from __future__ import annotations

import json
import os
import re
from importlib.resources import files
from pathlib import Path
import shutil
import typer
from dotenv import load_dotenv
from rich import print
from rich.table import Table

from .composition import HyperFramesCompositionBuilder, build_storyboard_preview
from .fonts import FontDownloadError, ensure_marker_fonts
from .diagnostics import environment_report
from .media import MediaError, copy_delivery_bundle, extract_cover, inspect_video, probe_media
from .pipeline import Pipeline, PipelineError
from .providers.elevenlabs import ElevenLabsTTS, ProviderError
from .providers.hyperframes import HyperFramesRunner, HyperFramesError
from .timeline import build_timeline, load_alignment, normalize_alignment, write_timeline

app = typer.Typer(no_args_is_help=True, help="EduMotion educational animation production CLI.")
ROOT = Path(__file__).resolve().parents[2]


def _config_path() -> Path:
    source_config = ROOT / "config" / "pipeline.yaml"
    if source_config.is_file():
        return source_config
    return Path(str(files("edumotion").joinpath("data/config/pipeline.yaml")))


def _demo_path() -> Path:
    source_demo = ROOT / "examples" / "MATH-G4-001"
    if source_demo.is_dir():
        return source_demo
    return Path(str(files("edumotion").joinpath("data/demo")))


def _style_tokens_path(style_id: str = "math-lab-v1") -> Path:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,48}", style_id):
        raise typer.BadParameter("style_id must contain lowercase letters, digits, and hyphens")
    source_tokens = ROOT / "styles" / style_id / "tokens.json"
    if source_tokens.is_file():
        return source_tokens
    packaged = Path(str(files("edumotion").joinpath(f"data/styles/{style_id}/tokens.json")))
    if packaged.is_file():
        return packaged
    raise typer.BadParameter(f"unknown visual style: {style_id}")


def get_pipeline() -> Pipeline:
    load_dotenv(Path.cwd() / ".env", override=False)
    load_dotenv(ROOT / ".env", override=False)
    return Pipeline(_config_path())


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise typer.BadParameter(f"cannot read {path}: {exc}") from exc


def _write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _require_running(project: Path, stage: str) -> None:
    state = get_pipeline().status(project).get(stage)
    if state != "running":
        raise typer.BadParameter(f"{stage} must be started before executing its production command; current state is {state}")


@app.command("init-demo")
def init_demo(project: Path | None = typer.Option(None, help="Destination project directory.")):
    source = _demo_path()
    target = project or (Path.cwd() / "projects" / "MATH-G4-001")
    if not source.is_dir():
        raise typer.BadParameter("demo assets are not available in this installation; use a source checkout")
    target.mkdir(parents=True, exist_ok=True)
    for item in source.iterdir():
        destination = target / item.name
        if item.is_file() and not destination.exists():
            shutil.copy2(item, destination)
    pipeline = get_pipeline()
    pipeline.save(target, pipeline.load(target))
    print(f"[green]Demo initialized:[/green] {target}")


@app.command()
def doctor():
    report = environment_report()
    table = Table(title="EduMotion · Environment Doctor")
    table.add_column("Check")
    table.add_column("Status")
    table.add_column("Details")
    for item in report["checks"]:
        color = "green" if item["status"] == "passed" else "yellow" if item["status"] == "warning" else "red"
        table.add_row(item["name"], f"[{color}]{item['status']}[/{color}]", item["details"])
    print(table)
    print({"ready": report["ready"], "blocking": report["blocking_count"], "warnings": report["warning_count"]})
    if not report["ready"]:
        raise typer.Exit(code=1)


@app.command()
def status(project: Path):
    table = Table(title=f"EduMotion · {project}")
    table.add_column("Stage")
    table.add_column("Status")
    for stage, state in get_pipeline().status(project).items():
        table.add_row(stage, state)
    print(table)


@app.command()
def start(project: Path, stage: str):
    try:
        result = get_pipeline().start(project, stage)
    except PipelineError as exc:
        raise typer.BadParameter(str(exc)) from exc
    print({"stage": stage, "status": result["status"], "attempt": result["attempts"]})


@app.command()
def complete(project: Path, stage: str):
    try:
        result = get_pipeline().complete(project, stage)
    except PipelineError as exc:
        raise typer.BadParameter(str(exc)) from exc
    print({"stage": stage, "status": result["status"], "output_hash": result["output_hash"]})


@app.command()
def approve(
    project: Path,
    stage: str,
    reviewer: str = typer.Option("human", help="Reviewer identity recorded in the manifest."),
):
    try:
        result = get_pipeline().approve(project, stage, reviewer=reviewer)
    except PipelineError as exc:
        raise typer.BadParameter(str(exc)) from exc
    print({"stage": stage, "status": result["status"], "approved_by": result["approved_by"]})


@app.command()
def fail(project: Path, stage: str, reason: str):
    try:
        result = get_pipeline().fail(project, stage, reason)
    except PipelineError as exc:
        raise typer.BadParameter(str(exc)) from exc
    print({"stage": stage, "status": result["status"], "error": result["error"]})


@app.command()
def invalidate(project: Path, stage: str):
    try:
        invalidated = get_pipeline().invalidate(project, stage)
    except PipelineError as exc:
        raise typer.BadParameter(str(exc)) from exc
    print({"invalidated": invalidated})


@app.command()
def validate(project: Path, stage: str):
    pipeline = get_pipeline()
    try:
        missing = pipeline.validate(project, stage)
        if missing:
            raise PipelineError("missing required artifacts: " + ", ".join(missing))
        pipeline._validate_contracts(project, stage)
    except PipelineError as exc:
        raise typer.BadParameter(str(exc)) from exc
    print(f"[green]Artifacts and contracts valid:[/green] {stage}")


@app.command()
def voice(project: Path, overwrite: bool = typer.Option(False, help="Replace existing narration artifacts.")):
    _require_running(project, "voice")
    storyboard = _read_json(project / "07_分镜.json")
    provider = ElevenLabsTTS()
    try:
        result = provider.synthesize_segments(
            storyboard["scenes"],
            project / "08_旁白.mp3",
            project / "08_旁白原始对齐.json",
            output_format=os.getenv("ELEVENLABS_OUTPUT_FORMAT", "mp3_44100_128"),
            overwrite=overwrite,
            ffmpeg_bin=os.getenv("FFMPEG_COMMAND", "ffmpeg"),
            ffprobe_bin=os.getenv("FFPROBE_COMMAND", "ffprobe"),
        )
        probe = probe_media(project / "08_旁白.mp3", ffprobe_bin=os.getenv("FFPROBE_COMMAND", "ffprobe"))
        duration = float(probe.get("format", {}).get("duration") or 0)
        if duration <= 0:
            raise ProviderError("ffprobe could not determine narration duration")
        raw_path = project / "08_旁白原始对齐.json"
        raw = _read_json(raw_path)
        raw["audio_duration_seconds"] = duration
        _write_json(raw_path, raw)
    except (ProviderError, PipelineError, MediaError) as exc:
        raise typer.BadParameter(str(exc)) from exc
    print({"audio": result["audio_path"], "duration_seconds": duration, "aligned_characters": result["characters_aligned"]})


@app.command("align")
def align_audio(project: Path):
    _require_running(project, "alignment")
    audio_path = project / "08_旁白.mp3"
    raw_path = project / "08_旁白原始对齐.json"
    output_path = project / "08_旁白对齐.json"
    probe = probe_media(audio_path, ffprobe_bin=os.getenv("FFPROBE_COMMAND", "ffprobe"))
    duration = float(probe.get("format", {}).get("duration") or 0)
    if duration <= 0:
        raise typer.BadParameter("ffprobe could not determine narration duration")
    try:
        result = normalize_alignment(raw_path, output_path, duration)
    except (PipelineError, MediaError) as exc:
        raise typer.BadParameter(str(exc)) from exc
    print({"alignment": str(output_path), "audio_duration_seconds": result["audio_duration_seconds"]})


@app.command("timeline")
def create_timeline(project: Path, fps: int = typer.Option(30, min=1, max=120)):
    _require_running(project, "timeline")
    storyboard = _read_json(project / "07_分镜.json")
    alignment = load_alignment(project / "08_旁白对齐.json")
    try:
        timeline, srt = build_timeline(storyboard, alignment, fps=fps)
        write_timeline(timeline, srt, project / "09_时间轴.json", project / "09_字幕.srt")
    except PipelineError as exc:
        raise typer.BadParameter(str(exc)) from exc
    print({"timeline": str(project / "09_时间轴.json"), "captions": len(timeline["captions"]), "duration": timeline["total_duration_seconds"]})


@app.command("storyboard-preview")
def storyboard_preview(project: Path):
    _require_running(project, "storyboard")
    storyboard = _read_json(project / "07_分镜.json")
    tokens = _read_json(_style_tokens_path())
    preview_path = build_storyboard_preview(
        storyboard, project / "07_分镜预览.html", style_tokens=tokens
    )
    review_path = project / "07_分镜审核.json"
    review_payload = {
        "approved": False,
        "blocking": "分镜预览已生成或更新，请重新审核本次版本。",
        "suggestions": "",
        "reviewer": "",
        "reviewed_at": "",
    }
    if review_path.exists():
        previous_review = _read_json(review_path)
        review_payload["suggestions"] = previous_review.get("suggestions", "")
    _write_json(review_path, review_payload)
    print({"preview": str(preview_path), "review": str(review_path), "approved": False})


@app.command()
def compose(
    project: Path,
    font_file: Path | None = typer.Option(None, help="CJK font file; Marker on Paper downloads its OFL default."),
    style_id: str | None = typer.Option(None, help="Visual style profile; defaults to 01_任务.json style_id."),
    latin_font_file: Path | None = typer.Option(None, help="Optional Latin handwriting font file."),
    latin_bold_font_file: Path | None = typer.Option(None, help="Optional bold Latin handwriting font file."),
):
    _require_running(project, "animation")
    task = _read_json(project / "01_任务.json")
    storyboard = _read_json(project / "07_分镜.json")
    timeline = _read_json(project / "09_时间轴.json")
    tokens = _read_json(_style_tokens_path(style_id or task.get("style_id", "math-lab-v1")))
    if font_file is None and os.getenv("EDUMOTION_CJK_FONT"):
        font_file = Path(os.environ["EDUMOTION_CJK_FONT"])
    if tokens.get("style_id") == "marker-sketch-v1":
        try:
            marker_fonts = ensure_marker_fonts(ROOT / "fonts")
        except FontDownloadError as exc:
            raise typer.BadParameter(
                f"Marker on Paper fonts are required; run 'python scripts/download_fonts.py' or provide font options: {exc}"
            ) from exc
        font_file = font_file or marker_fonts["cjk"]
        latin_font_file = latin_font_file or marker_fonts["latin_regular"]
        latin_bold_font_file = latin_bold_font_file or marker_fonts["latin_bold"]
    try:
        index_file = HyperFramesCompositionBuilder().build(
            project / "10_hyperframes",
            storyboard,
            timeline,
            project / "08_旁白.mp3",
            style_tokens=tokens,
            font_file=font_file,
            resolution=task.get("resolution"),
            latin_font_file=latin_font_file,
            latin_bold_font_file=latin_bold_font_file,
        )
    except (OSError, ValueError) as exc:
        raise typer.BadParameter(str(exc)) from exc
    print({"composition": str(index_file)})



@app.command()
def preview(project: Path):
    pipeline = get_pipeline()
    if pipeline.status(project)["animation"] not in {"completed", "approved"}:
        raise typer.BadParameter("complete the animation stage before opening the preview")
    runner = HyperFramesRunner()
    try:
        runner.install_dependencies(project / "10_hyperframes")
        result = runner.run(project / "10_hyperframes", "preview", "--background")
    except HyperFramesError as exc:
        raise typer.BadParameter(str(exc)) from exc
    print(result.stdout[-4000:])


@app.command()
def snapshot(project: Path):
    pipeline = get_pipeline()
    if pipeline.status(project)["animation"] not in {"completed", "approved"}:
        raise typer.BadParameter("complete the animation stage before capturing review frames")
    runner = HyperFramesRunner()
    try:
        runner.install_dependencies(project / "10_hyperframes")
        result = runner.run(project / "10_hyperframes", "snapshot", "--review")
    except HyperFramesError as exc:
        raise typer.BadParameter(str(exc)) from exc
    print(result.stdout[-4000:])


@app.command()
def render(
    project: Path,
    quality: str = typer.Option("delivery", help="HyperFrames quality: draft, looks, standard, high, delivery."),
):
    _require_running(project, "render")
    timeline = _read_json(project / "09_时间轴.json")
    runner = HyperFramesRunner()
    try:
        checks = runner.lint_and_check(project / "10_hyperframes")
        result = runner.render(
            project / "10_hyperframes",
            project / "11_预览.mp4",
            fps=int(timeline.get("fps", 30)),
            quality=quality,
        )
    except HyperFramesError as exc:
        raise typer.BadParameter(str(exc)) from exc
    print({"checks": checks, "render": result})


@app.command()
def inspect(project: Path):
    _require_running(project, "inspection")
    task = _read_json(project / "01_任务.json")
    timeline = _read_json(project / "09_时间轴.json")
    resolution = task.get("resolution", {})
    try:
        report = inspect_video(
            project / "11_预览.mp4",
            expected_width=int(resolution.get("width", 1920)),
            expected_height=int(resolution.get("height", 1080)),
            expected_fps=int(resolution.get("fps", 30)),
            expected_duration=float(timeline["total_duration_seconds"]),
            ffprobe_bin=os.getenv("FFPROBE_COMMAND", "ffprobe"),
        )
        cover = extract_cover(
            project / "11_预览.mp4",
            project / "11_封面.png",
            at_seconds=1.0,
            ffmpeg_bin=os.getenv("FFMPEG_COMMAND", "ffmpeg"),
        )
    except (OSError, ValueError, MediaError) as exc:
        raise typer.BadParameter(str(exc)) from exc
    report["cover_path"] = str(cover)
    _write_json(project / "11_质检.json", report)
    print(report)


@app.command()
def deliver(project: Path):
    _require_running(project, "delivery")
    try:
        result = copy_delivery_bundle(
            project / "11_预览.mp4",
            project / "09_字幕.srt",
            project / "11_封面.png",
            project / "output",
        )
    except (OSError, ValueError, MediaError) as exc:
        raise typer.BadParameter(str(exc)) from exc
    print({"delivery_bundle": result})


if __name__ == "__main__":
    app()
