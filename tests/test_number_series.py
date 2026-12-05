import json
from pathlib import Path

import pytest
from jsonschema import validate

from edumotion.composition import _visual_markup, CompositionError, build_storyboard_preview
from edumotion.math_visuals import render_math_visual

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


SERIES = load(ROOT / "curriculum/grade4/course_index.json")["lessons"]


@pytest.mark.parametrize("lesson", SERIES, ids=[item["id"] for item in SERIES])
def test_each_lesson_has_consistent_artifacts_and_valid_visuals(lesson, tmp_path):
    folder = ROOT / lesson["path"]
    task = load(folder / "01_任务.json")
    storyboard = load(folder / "07_分镜.json")
    validate(task, load(ROOT / "schemas/task.schema.json"))
    validate(storyboard, load(ROOT / "schemas/storyboard.schema.json"))
    assert task["style_id"] == "marker-sketch-v1"
    assert len(storyboard["scenes"]) == lesson["scenes"]
    assert len({s["scene_id"] for s in storyboard["scenes"]}) == lesson["scenes"]
    final = (folder / "06_定稿.md").read_text(encoding="utf-8")
    for scene in storyboard["scenes"]:
        assert scene["narration"]["spoken_text"] in final
        assert _visual_markup(scene)
    for name in ["05_审核意见.json", "07_分镜审核.json"]:
        assert load(folder / name)["approved"] is False
    questions = load(folder / "练习.json")["questions"]
    assert len(questions) == 3
    for question in questions:
        assert 0 <= question["correct_index"] < len(question["options"])
        assert question["explanation"]
    preview = build_storyboard_preview(storyboard, tmp_path / "lesson.html", exercises=questions)
    html = preview.read_text(encoding="utf-8")
    assert 'id="next"' in html and 'class="practice"' in html
    assert html.count('data-correct="true"') == 3


def test_place_value_no_longer_pads_leading_group_or_hardcodes_billion():
    result = _visual_markup({"visual": {"component": "PlaceValue", "props": {"focus": "30500420"}}})
    assert "3050 | 0420" in result and "一亿" not in result
    result = _visual_markup({"visual": {"component": "PlaceValue", "props": {"focus": "100000"}}})
    assert "10 | 0000" in result and "0010" not in result


def test_number_line_and_comparison_are_computed():
    assert "35000 ≈ 40000" in render_math_visual("NumberLine", {"low":30000,"high":40000,"value":35000})
    assert "64900 ≈ 60000" in render_math_visual("NumberLine", {"low":60000,"high":70000,"value":64900})
    assert "4567800 &lt; 4576800" in render_math_visual("CompareNumbers", {"left":4567800,"right":4576800})
    assert "10 × 10000 = 100000" in render_math_visual("UnitExchange", {"unit":10000,"count":10})


def test_invalid_visuals_do_not_silently_render_wrong_math():
    with pytest.raises(CompositionError, match="unimplemented"):
        _visual_markup({"visual":{"component":"Unimplemented","props":{}}})
    with pytest.raises(CompositionError, match="exactly"):
        _visual_markup({"visual":{"component":"TenThousandGrid","props":{"total":123}}})
    with pytest.raises(ValueError, match="interval"):
        render_math_visual("NumberLine", {"low":30000,"high":40000,"value":50000})

def test_full_course_catalog_matches_backlog():
    backlog = load(ROOT / "curriculum/grade4/lesson_backlog.json")
    planned = {item["lesson_id"] for module in backlog["modules"] for item in module["lessons"]}
    assert {item["id"] for item in SERIES} == planned
    assert len(SERIES) == 41
    assert sum(item["scenes"] for item in SERIES) == 175
    assert sum(item["exercises"] for item in SERIES) == 123


def test_new_math_models_are_numeric():
    from edumotion.topic_visuals import render_topic_visual

    assert "16.25" in render_topic_visual("DecimalArithmetic", {"a":"12.50","b":"3.75","op":"+"})
    assert "4.75" in render_topic_visual("DecimalArithmetic", {"a":"8.20","b":"3.45","op":"-"})
    assert "0.80 &gt; 0.75" in render_topic_visual("DecimalCompare", {"left":"0.8","right":"0.75"})
    assert "50° + 60° + 70° = 180°" in render_topic_visual("TriangleAngleSum", {"angles":[50,60,70]})
    assert "商 10    余数 17" in render_topic_visual("ArithmeticLongDivision", {"a":247,"b":23})
    assert "2952" in render_topic_visual("ArithmeticLongMultiplication", {"a":123,"b":24})
    with pytest.raises(ValueError):
        render_topic_visual("TriangleAngleSum", {"angles":[50,50,50]})
