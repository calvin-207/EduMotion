from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path
from typing import Any


class MediaError(RuntimeError):
    """Raised when media probing, validation or extraction fails."""


def _run(args: list[str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    try:
        result = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, check=False)
    except FileNotFoundError as exc:
        raise MediaError(f"required media executable not found: {args[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise MediaError(f"media command timed out: {args[0]}") from exc
    if result.returncode != 0:
        raise MediaError((result.stderr or result.stdout or "media command failed")[-3000:])
    return result


def probe_media(path: Path, ffprobe_bin: str = "ffprobe") -> dict[str, Any]:
    path = Path(path)
    if not path.is_file() or path.stat().st_size == 0:
        raise MediaError(f"media file does not exist or is empty: {path}")
    result = _run([
        ffprobe_bin, "-v", "error", "-show_streams", "-show_format",
        "-of", "json", str(path),
    ])
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise MediaError("ffprobe returned invalid JSON") from exc


def _fraction(value: str | None) -> float:
    if not value or value == "0/0":
        return 0.0
    if "/" in value:
        numerator, denominator = value.split("/", 1)
        return float(numerator) / float(denominator) if float(denominator) else 0.0
    return float(value)


def inspect_video(
    path: Path,
    expected_width: int | None = 1920,
    expected_height: int | None = 1080,
    expected_fps: int | None = 30,
    expected_duration: float | None = None,
    ffprobe_bin: str = "ffprobe",
) -> dict[str, Any]:
    probe = probe_media(path, ffprobe_bin=ffprobe_bin)
    streams = probe.get("streams", [])
    video = next((stream for stream in streams if stream.get("codec_type") == "video"), None)
    audio = next((stream for stream in streams if stream.get("codec_type") == "audio"), None)
    if video is None:
        raise MediaError("rendered file has no video stream")
    if audio is None:
        raise MediaError("rendered file has no narration/audio stream")
    format_duration = float(probe.get("format", {}).get("duration") or 0)
    video_duration = float(video.get("duration") or format_duration)
    audio_duration = float(audio.get("duration") or format_duration)
    fps = _fraction(video.get("avg_frame_rate") or video.get("r_frame_rate"))
    width, height = int(video.get("width", 0)), int(video.get("height", 0))
    checks = []

    def add_check(name: str, passed: bool, details: str) -> None:
        checks.append({"name": name, "status": "passed" if passed else "failed", "details": details})

    add_check("video_stream", True, f"codec={video.get('codec_name')}")
    add_check("audio_stream", True, f"codec={audio.get('codec_name')}")
    add_check("resolution", expected_width is None or (width == expected_width and height == expected_height),
              f"actual={width}x{height}; expected={expected_width}x{expected_height}")
    add_check("frame_rate", expected_fps is None or abs(fps - expected_fps) <= 0.15,
              f"actual={fps:.3f}; expected={expected_fps}")
    add_check("audio_video_duration", abs(video_duration - audio_duration) <= 0.5,
              f"video={video_duration:.3f}s; audio={audio_duration:.3f}s")
    if expected_duration is not None:
        add_check("timeline_duration", abs(video_duration - expected_duration) <= 0.75,
                  f"video={video_duration:.3f}s; timeline={expected_duration:.3f}s")

    return {
        "schema_version": 1,
        "status": "needs_human_review" if all(item["status"] == "passed" for item in checks) else "failed",
        "checks": checks,
        "video": {
            "duration_seconds": video_duration,
            "width": width,
            "height": height,
            "fps": fps,
            "has_audio": True,
            "has_video": True,
            "video_codec": video.get("codec_name"),
            "audio_codec": audio.get("codec_name"),
            "audio_duration_seconds": audio_duration,
        },
        "notes": [
            "自动化检查不能判断教学准确性、画面美感和字幕可读性；需要人工逐镜检查。"
        ],
    }


def extract_cover(
    video_path: Path,
    output_path: Path,
    at_seconds: float = 1.0,
    ffmpeg_bin: str = "ffmpeg",
    ffprobe_bin: str = "ffprobe",
) -> Path:
    if not math.isfinite(at_seconds) or at_seconds < 0:
        raise MediaError("cover timestamp must be a finite, non-negative number")
    video_path = Path(video_path)
    output_path = Path(output_path)
    probe = probe_media(video_path, ffprobe_bin=ffprobe_bin)
    try:
        duration = float(probe.get("format", {}).get("duration") or 0)
    except (TypeError, ValueError) as exc:
        raise MediaError("video has an invalid duration; cannot extract a cover") from exc
    if not math.isfinite(duration) or duration <= 0:
        raise MediaError("video duration must be positive to extract a cover")
    video_stream = next(
        (stream for stream in probe.get("streams", []) if stream.get("codec_type") == "video"),
        {},
    )
    fps = _fraction(video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate")) or 30.0
    # Leave at least two frames before EOF so the last seek never lands outside
    # the decodable presentation interval of short clips.
    margin = min(duration / 2, max(0.05, 2.0 / fps))
    safe_timestamp = min(at_seconds, max(0.0, duration - margin))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.unlink(missing_ok=True)
    _run([
        ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(video_path), "-ss", f"{safe_timestamp:.3f}",
        "-frames:v", "1", "-q:v", "2", str(output_path),
    ])
    if not output_path.is_file() or output_path.stat().st_size == 0:
        # Some unusual containers have sparse keyframes/timestamps. A first-frame
        # fallback is still a valid cover and is preferable to a false success.
        output_path.unlink(missing_ok=True)
        _run([
            ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(video_path), "-frames:v", "1", "-q:v", "2", str(output_path),
        ])
    if not output_path.is_file() or output_path.stat().st_size == 0:
        raise MediaError("FFmpeg did not create a valid cover image")
    return output_path


def copy_delivery_bundle(
    preview_video: Path,
    subtitles: Path,
    cover: Path,
    output_dir: Path,
) -> dict[str, str]:
    sources = [Path(preview_video), Path(subtitles), Path(cover)]
    if any(not item.is_file() or item.stat().st_size == 0 for item in sources):
        raise MediaError("delivery bundle is incomplete; video, subtitles and cover must all exist")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    destinations = [
        output_dir / "成片.mp4",
        output_dir / "字幕.srt",
        output_dir / "封面.png",
    ]
    for source, destination in zip(sources, destinations, strict=True):
        shutil.copy2(source, destination)
    return {destination.name: str(destination) for destination in destinations}
