import json

from edumotion.curriculum_audit import audit_course


def make_lesson(root):
    lesson = root / "examples" / "G4-TEST-001"
    lesson.mkdir(parents=True)
    for name in (
        "02_资源.md", "03_疑问.md", "04_初稿.md", "05_改稿.html",
        "06_定稿.md", "README.md",
    ):
        (lesson / name).write_text("内容", encoding="utf-8")
    (lesson / "01_任务.json").write_text(json.dumps({
        "project_id": "G4-TEST-001", "duration_seconds": 30, "style_id": "marker-sketch-v1"
    }), encoding="utf-8")
    review = {"approved": False, "reviewer": "", "reviewed_at": ""}
    (lesson / "05_审核意见.json").write_text(json.dumps(review), encoding="utf-8")
    (lesson / "07_分镜审核.json").write_text(json.dumps(review), encoding="utf-8")
    (lesson / "07_分镜.json").write_text(json.dumps({
        "scenes": [{
            "scene_id": "S001", "estimated_duration_seconds": 30,
            "narration": {"spoken_text": "我们来学习。"},
            "visual": {"component": "ConceptCard", "props": {}}
        }]
    }), encoding="utf-8")
    (lesson / "练习.json").write_text(json.dumps({
        "questions": [{
            "id": "Q1", "question": "1+1=?", "options": ["1", "2"],
            "correct_index": 1, "explanation": "两个一相加等于二。"
        }]
    }), encoding="utf-8")
    (root / "curriculum" / "grade4").mkdir(parents=True)
    (root / "curriculum" / "grade4" / "course_index.json").write_text(json.dumps({
        "lessons": [{
            "id": "G4-TEST-001", "path": "examples/G4-TEST-001", "scenes": 1, "exercises": 1
        }]
    }), encoding="utf-8")
    return lesson


def test_audit_reports_structural_success_without_approving_lesson(tmp_path):
    make_lesson(tmp_path)
    report = audit_course(tmp_path)
    assert report["status"] == "passed_with_human_review_pending"
    assert report["lesson_count"] == 1
    assert report["structurally_valid"] == 1
    assert report["pending_human_review"] == 1
    assert report["lessons"][0]["status"] == "structurally_valid_pending_human_review"


def test_audit_rejects_invalid_exercise_answer_index(tmp_path):
    lesson = make_lesson(tmp_path)
    exercises = json.loads((lesson / "练习.json").read_text(encoding="utf-8"))
    exercises["questions"][0]["correct_index"] = 5
    (lesson / "练习.json").write_text(json.dumps(exercises), encoding="utf-8")
    report = audit_course(tmp_path)
    assert report["status"] == "failed"
    assert any("correct_index" in item["message"] for item in report["errors"])


def test_audit_rejects_approved_review_without_reviewer_identity(tmp_path):
    lesson = make_lesson(tmp_path)
    review = {"approved": True, "reviewer": "", "reviewed_at": ""}
    (lesson / "05_审核意见.json").write_text(json.dumps(review), encoding="utf-8")
    report = audit_course(tmp_path)
    assert report["status"] == "failed"
    assert any("reviewer" in item["message"] for item in report["errors"])
