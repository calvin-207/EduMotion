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
        "project_id": "G4-TEST-001",
        "scenes": [{
            "scene_id": "S001", "estimated_duration_seconds": 30,
            "narration": {"spoken_text": "我们来学习。"},
            "visual": {"component": "ConceptCard", "props": {}}
        }]
    }), encoding="utf-8")
    (lesson / "练习.json").write_text(json.dumps({
        "project_id": "G4-TEST-001",
        "questions": [{
            "id": "Q1", "question": "1+1=?", "options": ["1", "2"],
            "correct_index": 1, "explanation": "两个一相加等于二。"
        }]
    }), encoding="utf-8")
    curriculum = root / "curriculum" / "grade4"
    curriculum.mkdir(parents=True)
    (curriculum / "course_index.json").write_text(json.dumps({
        "lessons": [{
            "id": "G4-TEST-001", "title": "测试", "path": "examples/G4-TEST-001",
            "scenes": 1, "exercises": 1
        }]
    }), encoding="utf-8")
    (curriculum / "lesson_backlog.json").write_text(json.dumps({
        "lesson_count": 1,
        "modules": [{
            "module_id": "G4-TEST", "module_name": "测试",
            "lessons": [{
                "lesson_id": "G4-TEST-001", "project_path": "examples/G4-TEST-001",
                "scene_count": 1, "exercise_count": 1
            }]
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
    assert report["backlog_lesson_count"] == 1
    assert report["lessons"][0]["status"] == "structurally_valid_pending_human_review"


def test_audit_rejects_invalid_exercise_answer_index(tmp_path):
    lesson = make_lesson(tmp_path)
    exercises = json.loads((lesson / "练习.json").read_text(encoding="utf-8"))
    exercises["questions"][0]["correct_index"] = 5
    (lesson / "练习.json").write_text(json.dumps(exercises), encoding="utf-8")
    report = audit_course(tmp_path)
    assert report["status"] == "failed"
    assert any("correct_index" in item["message"] for item in report["errors"])


def test_audit_rejects_boolean_exercise_answer_index(tmp_path):
    lesson = make_lesson(tmp_path)
    exercises = json.loads((lesson / "练习.json").read_text(encoding="utf-8"))
    exercises["questions"][0]["correct_index"] = True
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


def test_audit_rejects_path_traversal_and_malformed_lesson_entries(tmp_path):
    make_lesson(tmp_path)
    index_path = tmp_path / "curriculum/grade4/course_index.json"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    index["lessons"][0]["path"] = "../outside"
    index["lessons"].append(None)
    index_path.write_text(json.dumps(index), encoding="utf-8")
    report = audit_course(tmp_path)
    assert report["status"] == "failed"
    assert any("unsafe" in item["message"] for item in report["errors"])
    assert any("entries must be objects" in item["message"] for item in report["errors"])


def test_audit_rejects_course_index_backlog_mismatch(tmp_path):
    make_lesson(tmp_path)
    backlog_path = tmp_path / "curriculum/grade4/lesson_backlog.json"
    backlog = json.loads(backlog_path.read_text(encoding="utf-8"))
    backlog["modules"][0]["lessons"][0]["project_path"] = "examples/elsewhere"
    backlog_path.write_text(json.dumps(backlog), encoding="utf-8")
    report = audit_course(tmp_path)
    assert report["status"] == "failed"
    assert any("project path differs" in item["message"] for item in report["errors"])
