from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .pipeline import PipelineError
from .validators import validate_alignment_payload


PUNCTUATION = set("，。！？；：,.!?;:")
SRT_MAX_CHARS = 18
SRT_MAX_SECONDS = 4.5


def load_alignment(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PipelineError(f"cannot read alignment JSON: {exc}") from exc
    errors = validate_alignment_payload(payload)
    if errors:
        raise PipelineError("invalid alignment: " + "; ".join(errors))
    return payload


def normalize_alignment(raw_path: Path, output_path: Path, audio_duration_seconds: float) -> dict[str, Any]:
    payload = load_alignment(raw_path)
    payload["audio_duration_seconds"] = float(audio_duration_seconds)
    errors = validate_alignment_payload(payload)
    if errors:
        raise PipelineError("alignment/audio duration mismatch: " + "; ".join(errors))
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    return payload


def _caption_cues(alignment: dict[str, Any]) -> list[dict[str, Any]]:
    data = alignment["alignment"]
    chars = data["characters"]
    starts = data["character_start_times_seconds"]
    ends = data["character_end_times_seconds"]
    cues: list[dict[str, Any]] = []
    text_parts: list[str] = []
    cue_start: float | None = None
    cue_end = 0.0

    def flush() -> None:
        nonlocal text_parts, cue_start, cue_end
        text = "".join(text_parts).strip()
        if text and cue_start is not None and cue_end > cue_start:
            cues.append({"start_seconds": cue_start, "end_seconds": cue_end, "text": text})
        text_parts = []
        cue_start = None
        cue_end = 0.0

    for character, start, end in zip(chars, starts, ends, strict=True):
        if character in {"\\n", "\\r"}:
            flush()
            continue
        if cue_start is None:
            cue_start = float(start)
        text_parts.append(character)
        cue_end = float(end)
        current_text = "".join(text_parts)
        if (
            character in PUNCTUATION
            or len(current_text) >= SRT_MAX_CHARS
            or cue_end - cue_start >= SRT_MAX_SECONDS
        ):
            flush()
    flush()
    return cues


def _srt_time(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, millis = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02},{millis:03}"


def render_srt(cues: list[dict[str, Any]]) -> str:
    blocks = []
    for index, cue in enumerate(cues, start=1):
        start = float(cue["start_seconds"])
        end = max(float(cue["end_seconds"]), start + 0.1)
        blocks.append(
            f"{index}\\n{_srt_time(start)} --> {_srt_time(end)}\\n{cue['text']}"
        )
    return "\\n\\n".join(blocks) + ("\\n" if blocks else "")


def build_timeline(
    storyboard: dict[str, Any],
    alignment: dict[str, Any],
    fps: int = 30,
    hold_seconds: float = 0.6,
) -> tuple[dict[str, Any], str]:
    errors = validate_alignment_payload(alignment)
    if errors:
        raise PipelineError("cannot build timeline from invalid alignment: " + "; ".join(errors))
    if fps < 1 or fps > 120:
        raise PipelineError("fps must be between 1 and 120")
    if hold_seconds < 0 or hold_seconds > 3:
        raise PipelineError("hold_seconds must be between 0 and 3")

    data = alignment["alignment"]
    aligned_text = "".join(data["characters"])
    starts = data["character_start_times_seconds"]
    ends = data["character_end_times_seconds"]
    scenes = storyboard.get("scenes", [])
    if not scenes:
        raise PipelineError("storyboard has no scenes")

    matches: list[dict[str, Any]] = []
    cursor = 0
    for scene in scenes:
        narration = scene.get("narration", {})
        spoken_text = narration.get("spoken_text", "")
        if not spoken_text:
            raise PipelineError(f"scene {scene.get('scene_id', '?')} has no spoken_text")
        index = aligned_text.find(spoken_text, cursor)
        if index < 0:
            raise PipelineError(
                f"could not map narration for scene {scene.get('scene_id', '?')} "
                "to the provider's original-text alignment"
            )
        final_index = index + len(spoken_text) - 1
        matches.append({
            "scene_id": scene["scene_id"],
            "start_seconds": float(starts[index]),
            "speech_end_seconds": float(ends[final_index]),
            "spoken_text": spoken_text,
            "title": scene.get("title", ""),
            "learning_objective": scene.get("learning_objective", ""),
            "visual": scene.get("visual", {}),
        })
        cursor = index + len(spoken_text)

    audio_duration = float(alignment.get("audio_duration_seconds") or max(ends) + hold_seconds)
    timeline_scenes = []
    for index, scene in enumerate(matches):
        next_start = matches[index + 1]["start_seconds"] if index + 1 < len(matches) else audio_duration
        end = min(max(scene["speech_end_seconds"] + hold_seconds, scene["start_seconds"] + 0.2), next_start)
        if end <= scene["start_seconds"]:
            raise PipelineError(f"scene {scene['scene_id']} has an invalid or zero-length time range")
        timeline_scenes.append({
            **scene,
            "end_seconds": end,
            "duration_seconds": end - scene["start_seconds"],
        })

    captions = _caption_cues(alignment)
    timeline = {
        "schema_version": 1,
        "project_id": storyboard.get("project_id", "unknown"),
        "fps": fps,
        "total_duration_seconds": audio_duration,
        "scenes": timeline_scenes,
        "captions": captions,
    }
    return timeline, render_srt(captions)


def write_timeline(timeline: dict[str, Any], srt: str, timeline_path: Path, srt_path: Path) -> None:
    timeline_path, srt_path = Path(timeline_path), Path(srt_path)
    timeline_path.parent.mkdir(parents=True, exist_ok=True)
    srt_path.parent.mkdir(parents=True, exist_ok=True)
    timeline_path.write_text(json.dumps(timeline, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    srt_path.write_text(srt, encoding="utf-8")
