from __future__ import annotations

import json
from pathlib import Path
from typing import Any

VALID_STYLE_IDS = {
    "math-lab-v1",
    "marker-sketch-v1",
    "math-visualization-v1",
    "children-illustration-v1",
    "chalkboard-v1",
}
REQUIRED_FILES = (
    "01_任务.json",
    "02_资源.md",
    "03_疑问.md",
    "04_初稿.md",
    "05_审核意见.json",
    "05_改稿.html",
    "06_定稿.md",
    "07_分镜.json",
    "07_分镜审核.json",
    "练习.json",
    "README.md",
)


def _read_json(path: Path, errors: list[dict[str, str]], lesson_id: str) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append({"lesson_id": lesson_id, "file": path.name, "message": f"invalid JSON: {exc}"})
        return None
    if not isinstance(value, dict):
        errors.append({"lesson_id": lesson_id, "file": path.name, "message": "JSON root must be an object"})
        return None
    return value


def audit_course(root: Path, index_path: Path | None = None) -> dict[str, Any]:
    """Audit lesson package structure without granting pedagogical or publication approval."""
    root = Path(root).resolve()
    index_path = Path(index_path) if index_path else root / "curriculum" / "grade4" / "course_index.json"
    errors: list[dict[str, str]] = []
    lessons_report: list[dict[str, Any]] = []
    try:
        index = json.loads(index_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {
            "schema_version": 1,
            "status": "failed",
            "lesson_count": 0,
            "structurally_valid": 0,
            "pending_human_review": 0,
            "errors": [{"lesson_id": "", "file": str(index_path), "message": f"invalid course index: {exc}"}],
            "lessons": [],
        }

    lessons = index.get("lessons", [])
    if not isinstance(lessons, list) or not lessons:
        errors.append({"lesson_id": "", "file": index_path.name, "message": "course index must contain a non-empty lessons array"})
        lessons = []

    pending_count = 0
    valid_count = 0
    seen_ids: set[str] = set()
    for lesson in lessons:
        lesson_id = str(lesson.get("id", ""))
        lesson_path = str(lesson.get("path", ""))
        if not lesson_id or lesson_id in seen_ids:
            errors.append({"lesson_id": lesson_id, "file": index_path.name, "message": "lesson id is missing or duplicated"})
        seen_ids.add(lesson_id)
        if not lesson_path or Path(lesson_path).is_absolute() or ".." in Path(lesson_path).parts:
            errors.append({"lesson_id": lesson_id, "file": index_path.name, "message": "lesson path is missing or unsafe"})
            continue
        directory = root / lesson_path
        lesson_errors: list[dict[str, str]] = []
        missing = [name for name in REQUIRED_FILES if not (directory / name).is_file()]
        for name in missing:
            lesson_errors.append({"lesson_id": lesson_id, "file": name, "message": "required lesson artifact is missing"})

        task = _read_json(directory / "01_任务.json", lesson_errors, lesson_id) if (directory / "01_任务.json").is_file() else None
        script_review = _read_json(directory / "05_审核意见.json", lesson_errors, lesson_id) if (directory / "05_审核意见.json").is_file() else None
        storyboard = _read_json(directory / "07_分镜.json", lesson_errors, lesson_id) if (directory / "07_分镜.json").is_file() else None
        storyboard_review = _read_json(directory / "07_分镜审核.json", lesson_errors, lesson_id) if (directory / "07_分镜审核.json").is_file() else None
        exercises = _read_json(directory / "练习.json", lesson_errors, lesson_id) if (directory / "练习.json").is_file() else None

        if task is not None:
            if task.get("style_id") not in VALID_STYLE_IDS:
                lesson_errors.append({"lesson_id": lesson_id, "file": "01_任务.json", "message": "unknown or missing style_id"})
            if not isinstance(task.get("duration_seconds"), (int, float)) or task["duration_seconds"] <= 0:
                lesson_errors.append({"lesson_id": lesson_id, "file": "01_任务.json", "message": "duration_seconds must be positive"})

        scenes = storyboard.get("scenes", []) if storyboard else []
        if storyboard is not None:
            if not isinstance(scenes, list) or not scenes:
                lesson_errors.append({"lesson_id": lesson_id, "file": "07_分镜.json", "message": "storyboard must contain at least one scene"})
                scenes = []
            expected_scenes = lesson.get("scenes")
            if isinstance(expected_scenes, int) and expected_scenes != len(scenes):
                lesson_errors.append({"lesson_id": lesson_id, "file": "07_分镜.json", "message": f"scene count mismatch: index={expected_scenes}, actual={len(scenes)}"})
            scene_ids: set[str] = set()
            for position, scene in enumerate(scenes, start=1):
                scene_id = str(scene.get("scene_id", ""))
                if not scene_id or scene_id in scene_ids:
                    lesson_errors.append({"lesson_id": lesson_id, "file": "07_分镜.json", "message": f"scene {position} has a missing or duplicate scene_id"})
                scene_ids.add(scene_id)
                narration = scene.get("narration", {})
                visual = scene.get("visual", {})
                if not str(narration.get("spoken_text", "")).strip():
                    lesson_errors.append({"lesson_id": lesson_id, "file": "07_分镜.json", "message": f"{scene_id or position}: spoken_text is empty"})
                if not str(visual.get("component", "")).strip():
                    lesson_errors.append({"lesson_id": lesson_id, "file": "07_分镜.json", "message": f"{scene_id or position}: visual.component is empty"})
                estimate = scene.get("estimated_duration_seconds")
                if estimate is not None and (not isinstance(estimate, (int, float)) or estimate <= 0):
                    lesson_errors.append({"lesson_id": lesson_id, "file": "07_分镜.json", "message": f"{scene_id or position}: estimated duration must be positive"})

        questions = exercises.get("questions", []) if exercises else []
        if exercises is not None:
            if not isinstance(questions, list) or not questions:
                lesson_errors.append({"lesson_id": lesson_id, "file": "练习.json", "message": "exercise package must contain questions"})
                questions = []
            expected_questions = lesson.get("exercises")
            if isinstance(expected_questions, int) and expected_questions != len(questions):
                lesson_errors.append({"lesson_id": lesson_id, "file": "练习.json", "message": f"question count mismatch: index={expected_questions}, actual={len(questions)}"})
            question_ids: set[str] = set()
            for position, question in enumerate(questions, start=1):
                question_id = str(question.get("id", f"Q{position}"))
                if question_id in question_ids:
                    lesson_errors.append({"lesson_id": lesson_id, "file": "练习.json", "message": f"duplicate question id: {question_id}"})
                question_ids.add(question_id)
                options = question.get("options", [])
                answer = question.get("correct_index")
                if not isinstance(options, list) or len(options) < 2:
                    lesson_errors.append({"lesson_id": lesson_id, "file": "练习.json", "message": f"{question_id}: at least two options are required"})
                elif not isinstance(answer, int) or answer < 0 or answer >= len(options):
                    lesson_errors.append({"lesson_id": lesson_id, "file": "练习.json", "message": f"{question_id}: correct_index is outside the options"})
                if not str(question.get("explanation", "")).strip():
                    lesson_errors.append({"lesson_id": lesson_id, "file": "练习.json", "message": f"{question_id}: explanation is empty"})

        approvals = {
            "script": script_review.get("approved") if script_review else None,
            "storyboard": storyboard_review.get("approved") if storyboard_review else None,
        }
        for stage, review in (("script", script_review), ("storyboard", storyboard_review)):
            if review is not None:
                if not isinstance(review.get("approved"), bool):
                    lesson_errors.append({"lesson_id": lesson_id, "file": "05_审核意见.json" if stage == "script" else "07_分镜审核.json", "message": "approved must be a boolean"})
                elif review["approved"] and (not str(review.get("reviewer", "")).strip() or not str(review.get("reviewed_at", "")).strip()):
                    lesson_errors.append({"lesson_id": lesson_id, "file": "05_审核意见.json" if stage == "script" else "07_分镜审核.json", "message": "approved review requires reviewer and reviewed_at"})

        lesson_pending = any(value is not True for value in approvals.values())
        if lesson_pending:
            pending_count += 1
        if not lesson_errors:
            valid_count += 1
        errors.extend(lesson_errors)
        lessons_report.append({
            "lesson_id": lesson_id,
            "path": lesson_path,
            "status": "structurally_valid_pending_human_review" if not lesson_errors and lesson_pending else (
                "structurally_valid" if not lesson_errors else "failed"
            ),
            "scene_count": len(scenes),
            "question_count": len(questions),
            "style_id": task.get("style_id") if task else None,
            "approvals": approvals,
            "errors": lesson_errors,
        })

    return {
        "schema_version": 1,
        "status": "passed_with_human_review_pending" if not errors else "failed",
        "lesson_count": len(lessons),
        "structurally_valid": valid_count,
        "pending_human_review": pending_count,
        "errors": errors,
        "lessons": lessons_report,
        "limitations": [
            "本报告只检查文件完整性、字段结构、练习答案索引和审核状态。",
            "不证明数学内容、教材版本适配、教学效果、配音质量或视觉美感正确。",
            "任何课程都不会因为自动审计通过而被自动批准或发布。",
        ],
    }
