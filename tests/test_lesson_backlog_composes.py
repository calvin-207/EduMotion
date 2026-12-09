"""Every candidate lesson must survive the real timeline and composition code.

The backlog is the next batch of work. An engine change that only shows up on the 41
real storyboards (a stricter animation-target check, an engine default that assumes a
component always draws SVG paths) must fail here, not on the day a lesson is produced.
The alignment is synthetic: this proves the contracts between storyboard, timeline and
composition, never the narration.
"""
import json
from pathlib import Path

import pytest

from edumotion.composition import HyperFramesCompositionBuilder, _animation_notes
from edumotion.timeline import _default_animation_plan, build_timeline

ROOT = Path(__file__).resolve().parents[1]
LESSONS = json.loads(
    (ROOT / "curriculum/grade4/course_index.json").read_text(encoding="utf-8")
)["lessons"]


def _synthetic_alignment(storyboard: dict) -> dict:
    text = "\n".join(scene["narration"]["spoken_text"] for scene in storyboard["scenes"])
    starts = [index * 0.12 for index in range(len(text))]
    ends = [value + 0.1 for value in starts]
    return {
        "alignment": {
            "characters": list(text),
            "character_start_times_seconds": starts,
            "character_end_times_seconds": ends,
        },
        "audio_duration_seconds": ends[-1] + 1.0,
    }


@pytest.mark.parametrize("lesson_id", [lesson["id"] for lesson in LESSONS])
def test_candidate_lesson_builds_a_timeline_and_a_composition(tmp_path, lesson_id):
    """Compose raises when an animation event targets nothing in its scene, so this also
    proves that every planned or engine-default animation of every lesson can really play."""
    lesson = next(item for item in LESSONS if item["id"] == lesson_id)
    folder = ROOT / lesson["path"]
    task = json.loads((folder / "01_任务.json").read_text(encoding="utf-8"))
    storyboard = json.loads((folder / "07_分镜.json").read_text(encoding="utf-8"))
    tokens = json.loads((ROOT / "styles" / task["style_id"] / "tokens.json").read_text(encoding="utf-8"))
    audio = tmp_path / "voice.mp3"
    audio.write_bytes(b"synthetic")

    timeline, captions = build_timeline(storyboard, _synthetic_alignment(storyboard))
    HyperFramesCompositionBuilder().build(
        tmp_path / "10_hyperframes", storyboard, timeline, audio,
        style_tokens=tokens, resolution=task.get("resolution"),
    )

    assert len(timeline["scenes"]) == len(storyboard["scenes"])
    assert captions.strip()
    assert 'data-composition-id="main"' in (tmp_path / "10_hyperframes" / "index.html").read_text(encoding="utf-8")


def test_engine_default_plan_only_targets_what_the_scene_really_draws():
    # An AreaModel made of rectangles has no stroked path to "draw": the engine's default
    # used to be "draw svg-paths" for every AreaModel and silently animated nothing.
    rectangles = next(
        scene for scene in json.loads(
            (ROOT / "examples/G4-MEAS-001/07_分镜.json").read_text(encoding="utf-8")
        )["scenes"] if scene["scene_id"] == "S001"
    )
    assert _default_animation_plan(rectangles) == [
        {"action": "reveal", "target": "visual", "offset_seconds": 0.3, "duration_seconds": 0.45}
    ]
    # The storyboard page tells the reviewer what the film will really do.
    assert _animation_notes(rectangles) == (["本幕开始0.3秒后，图示区域淡入（内置入场）"], False)

    # The same component with stroked lines does get the hand-drawn entrance.
    lines = {
        "visual": {"component": "AreaModel", "props": {"length": 6, "width": 5, "split_at": 4}},
        "narration": {"display_text": "6 × 5"},
    }
    assert _default_animation_plan(lines)[0]["target"] == "svg-paths"
    assert _animation_notes(lines) == (["本幕开始0.35秒后，图形线条像手绘一样依次描出（内置入场）"], False)
