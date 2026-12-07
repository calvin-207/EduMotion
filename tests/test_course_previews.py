import importlib.util
import json
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "build_course_previews.py"
SPEC = importlib.util.spec_from_file_location("edumotion_build_course_previews", SCRIPT_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC is not None and SPEC.loader is not None
SPEC.loader.exec_module(MODULE)
build_all = MODULE.build_all


def test_course_previews_use_each_lessons_declared_style(tmp_path):
    root = tmp_path
    lesson_dir = root / "examples" / "G4-TEST-001"
    lesson_dir.mkdir(parents=True)
    (lesson_dir / "01_任务.json").write_text(json.dumps({
        "project_id": "G4-TEST-001",
        "duration_seconds": 30,
        "style_id": "marker-sketch-v1",
    }), encoding="utf-8")
    (lesson_dir / "07_分镜.json").write_text(json.dumps({
        "project_id": "G4-TEST-001",
        "scenes": [{
            "scene_id": "S001",
            "title": "一亿",
            "learning_objective": "理解数位分级",
            "narration": {"spoken_text": "一亿有多大？", "display_text": "1 | 0000 | 0000"},
            "visual": {"component": "PlaceValue", "props": {"focus": "100000000"}},
        }],
    }), encoding="utf-8")
    (lesson_dir / "练习.json").write_text(json.dumps({
        "questions": [{
            "id": "Q1",
            "question": "一亿有几个一万？",
            "options": ["100", "1000", "10000"],
            "correct_index": 2,
            "explanation": "一亿等于一万个一万。",
        }],
    }), encoding="utf-8")

    curriculum = root / "curriculum" / "grade4"
    curriculum.mkdir(parents=True)
    (curriculum / "course_index.json").write_text(json.dumps({
        "lessons": [{
            "id": "G4-TEST-001",
            "title": "一亿有多大",
            "path": "examples/G4-TEST-001",
            "module": "大数的认识",
        }],
    }), encoding="utf-8")

    style_dir = root / "styles" / "marker-sketch-v1"
    style_dir.mkdir(parents=True)
    (style_dir / "tokens.json").write_text(json.dumps({
        "style_id": "marker-sketch-v1",
        "colors": {
            "background": "#FAF8F0",
            "primary": "#26364A",
            "secondary": "#E8B84B",
            "text": "#242424",
            "panel": "#FFFDF7",
            "panel_border": "#D9D2C3",
            "muted_text": "#5B574E",
        },
        "layout": {"panel_radius": "0.8vw", "panel_shadow": "2px 3px 0 rgba(80,65,42,.08)"},
        "typography": {"font_family": "sans-serif", "scale": 1.0},
    }), encoding="utf-8")

    output = root / "build" / "learning-previews"
    assert build_all(root, output) == 2
    html = (output / "G4-TEST-001.html").read_text(encoding="utf-8")
    assert 'data-style-id="marker-sketch-v1"' in html
    assert "--bg:#FAF8F0" in html
    assert "--primary:#26364A" in html
    assert "background:var(--panel)" in html
    assert "body[data-style-id=\"marker-sketch-v1\"] .quiz-choice" in html
    assert "text-decoration:underline wavy var(--accent)" in html
