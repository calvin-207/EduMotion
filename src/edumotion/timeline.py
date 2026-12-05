from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

from .pipeline import PipelineError
from .validators import validate_alignment_payload


PUNCTUATION = set("，。！？；：,.!?;:")
SRT_MAX_CHARS = 18
SRT_MAX_SECONDS = 4.5

ANIMATION_ACTIONS = {"reveal", "highlight", "pulse", "draw", "split", "merge"}
ANIMATION_TARGETS = {
    "scene", "visual", "title", "display", "objective", "visual-items",
    "grid-items", "bar-items", "choice-items", "list-items", "formula",
    "svg-paths", "area-parts", "chart-bars",
}
ANIMATION_EASINGS = {"power1.out", "power2.out", "power3.out", "back.out(1.2)", "back.out(1.5)"}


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
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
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
        if character in {"\n", "\\r"}:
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



def _default_animation_plan(scene: dict[str, Any]) -> list[dict[str, Any]]:
    component = scene.get("visual", {}).get("component", "ConceptCard")
    legacy = {"ConceptCard", "PlaceValue", "TenThousandGrid", "DailyCountCalendar", "Clock", "QuizPrompt", "SummaryCard"}
    if component in legacy:
        return []
    if component in {"AreaModel", "Triangle", "TriangleAngleSum", "Protractor", "Angle",
                     "GeometryLine", "ParallelLines", "ArithmeticLongMultiplication"}:
        return [{"action": "draw", "target": "svg-paths", "offset_seconds": 0.35,
                 "duration_seconds": 0.7, "easing": "power2.out"}]
    if component in {"BarChart", "MeanModel"}:
        return [{"action": "reveal", "target": "chart-bars", "offset_seconds": 0.35,
                 "duration_seconds": 0.45, "params": {"stagger": 0.08}}]
    return [{"action": "reveal", "target": "visual", "offset_seconds": 0.3,
             "duration_seconds": 0.45}]


def _build_animation_events(
    scenes: list[dict[str, Any]],
    timed_scenes: list[dict[str, Any]],
    starts: list[float],
) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for scene, timed in zip(scenes, timed_scenes, strict=True):
        narration = scene.get("narration", {})
        spoken = narration.get("spoken_text", "")
        plans = scene.get("animation_plan")
        if plans is None:
            plans = scene.get("visual", {}).get("animation_plan")
        if plans is None:
            plans = _default_animation_plan(scene)
        if not isinstance(plans, list):
            raise PipelineError(f"animation_plan for {timed['scene_id']} must be a list")
        for index, plan in enumerate(plans, start=1):
            if not isinstance(plan, dict):
                raise PipelineError(f"animation {index} in {timed['scene_id']} must be an object")
            action = plan.get("action", "reveal")
            target = plan.get("target", "visual")
            easing = plan.get("easing", "power2.out")
            if action not in ANIMATION_ACTIONS:
                raise PipelineError(f"unsupported animation action: {action}")
            if target not in ANIMATION_TARGETS:
                raise PipelineError(f"unsupported animation target: {target}")
            if easing not in ANIMATION_EASINGS:
                raise PipelineError(f"unsupported animation easing: {easing}")
            if action in {"split", "merge"} and target != "area-parts":
                raise PipelineError(f"{action} animations must target area-parts")

            trigger = plan.get("trigger_text")
            if trigger is not None:
                if not isinstance(trigger, str) or not trigger:
                    raise PipelineError("animation trigger_text must be a non-empty string")
                local_index = spoken.find(trigger)
                if local_index < 0:
                    raise PipelineError(
                        f"animation trigger {trigger!r} is not present in scene {timed['scene_id']} narration"
                    )
                start = starts[timed["alignment_start_index"] + local_index]
            else:
                offset = float(plan.get("offset_seconds", 0.0))
                if not math.isfinite(offset) or offset < 0:
                    raise PipelineError("animation offset_seconds must be a finite nonnegative number")
                start = float(timed["start_seconds"]) + offset

            duration = float(plan.get("duration_seconds", 0.4))
            if not math.isfinite(duration) or duration <= 0 or duration > 8:
                raise PipelineError("animation duration_seconds must be greater than zero and at most 8")
            remaining = float(timed["end_seconds"]) - start
            if remaining <= 0:
                raise PipelineError(f"animation starts after scene {timed['scene_id']} has ended")
            duration = min(duration, remaining)

            params = plan.get("params", {})
            if not isinstance(params, dict):
                raise PipelineError("animation params must be an object")
            distance = float(params.get("distance", 36))
            scale = float(params.get("scale", 1.06))
            stagger = float(params.get("stagger", 0.06))
            color = params.get("color", "#FFC857")
            if not math.isfinite(distance) or not 0 <= distance <= 240:
                raise PipelineError("animation distance must be between 0 and 240")
            if not math.isfinite(scale) or not 0.5 <= scale <= 1.5:
                raise PipelineError("animation scale must be between 0.5 and 1.5")
            if not math.isfinite(stagger) or not 0 <= stagger <= 1:
                raise PipelineError("animation stagger must be between 0 and 1")
            if not isinstance(color, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
                raise PipelineError("animation color must be a six-digit hex color")

            events.append({
                "event_id": f"{timed['scene_id']}-A{index:02d}",
                "scene_id": timed["scene_id"],
                "action": action,
                "target": target,
                "start_seconds": round(start, 4),
                "duration_seconds": round(duration, 4),
                "easing": easing,
                "params": {"distance": distance, "scale": scale, "stagger": stagger, "color": color},
                "trigger_text": trigger,
            })
    return events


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
            f"{index}\n{_srt_time(start)} --> {_srt_time(end)}\n{cue['text']}"
        )
    return "\n\n".join(blocks) + ("\n" if blocks else "")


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
            "alignment_start_index": index,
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

    animation_events = _build_animation_events(scenes, timeline_scenes, starts)
    for timed in timeline_scenes:
        timed.pop("alignment_start_index", None)

    captions = _caption_cues(alignment)
    timeline = {
        "schema_version": 1,
        "project_id": storyboard.get("project_id", "unknown"),
        "fps": fps,
        "total_duration_seconds": audio_duration,
        "scenes": timeline_scenes,
        "animation_events": animation_events,
        "captions": captions,
    }
    return timeline, render_srt(captions)


def write_timeline(timeline: dict[str, Any], srt: str, timeline_path: Path, srt_path: Path) -> None:
    timeline_path, srt_path = Path(timeline_path), Path(srt_path)
    timeline_path.parent.mkdir(parents=True, exist_ok=True)
    srt_path.parent.mkdir(parents=True, exist_ok=True)
    timeline_path.write_text(json.dumps(timeline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    srt_path.write_text(srt, encoding="utf-8")
