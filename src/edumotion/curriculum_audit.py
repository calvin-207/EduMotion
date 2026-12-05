from __future__ import annotations

import json
import math
from pathlib import Path, PureWindowsPath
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
)


def _error(lesson_id: str, file: str, message: str) -> dict[str, str]:
    return {"lesson_id": lesson_id, "file": file, "message": message}


def _read_json(path: Path, errors: list[dict[str, str]], lesson_id: str) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(_error(lesson_id, path.name, f"invalid JSON: {exc}"))
        return None
    if not isinstance(value, dict):
        errors.append(_error(lesson_id, path.name, "JSON root must be an object"))
        return None
    return value


def _positive_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
        and value > 0
    )


def _safe_lesson_directory(root: Path, raw_path: Any) -> Path | None:
    if not isinstance(raw_path, str) or not raw_path.strip():
        return None
    posix_path = Path(raw_path)
    windows_path = PureWindowsPath(raw_path)
    if (
        posix_path.is_absolute()
        or windows_path.is_absolute()
        or ".." in posix_path.parts
        or ".." in windows_path.parts
    ):
        return None
    candidate = (root / posix_path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    return candidate


def _load_backlog(root: Path, errors: list[dict[str, str]]) -> dict[str, dict[str, Any]]:
    path = root / "curriculum" / "grade4" / "lesson_backlog.json"
    if not path.is_file():
        errors.append(_error("", path.name, "curriculum lesson backlog is missing"))
        return {}
    payload = _read_json(path, errors, "")
    if payload is None:
        return {}
    modules = payload.get("modules")
    if not isinstance(modules, list):
        errors.append(_error("", path.name, "modules must be an array"))
        return {}
    backlog: dict[str, dict[str, Any]] = {}
    for module in modules:
        if not isinstance(module, dict) or not isinstance(module.get("lessons"), list):
            errors.append(_error("", path.name, "each module must contain a lessons array"))
            continue
        for lesson in module["lessons"]:
            if not isinstance(lesson, dict):
                errors.append(_error("", path.name, "backlog lesson entries must be objects"))
                continue
            lesson_id = str(lesson.get("lesson_id", "")).strip()
            if not lesson_id or lesson_id in backlog:
                errors.append(_error(lesson_id, path.name, "backlog lesson id is missing or duplicated"))
                continue
            backlog[lesson_id] = lesson
    declared_count = payload.get("lesson_count")
    if not isinstance(declared_count, int) or isinstance(declared_count, bool) or declared_count != len(backlog):
        errors.append(_error("", path.name, f"lesson_count mismatch: declared={declared_count}, actual={len(backlog)}"))
    return backlog


def audit_course(root: Path, index_path: Path | None = None) -> dict[str, Any]:
    """Audit lesson package structure without granting pedagogical or publication approval."""
    root = Path(root).resolve()
    index_path = Path(index_path) if index_path else root / "curriculum" / "grade4" / "course_index.json"
    if not index_path.is_absolute():
        index_path = root / index_path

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
            "backlog_lesson_count": 0,
            "errors": [_error("", str(index_path), f"invalid course index: {exc}")],
            "lessons": [],
        }
    if not isinstance(index, dict):
        return {
            "schema_version": 1,
            "status": "failed",
            "lesson_count": 0,
            "structurally_valid": 0,
            "pending_human_review": 0,
            "backlog_lesson_count": 0,
            "errors": [_error("", str(index_path), "course index root must be an object")],
            "lessons": [],
        }

    lessons = index.get("lessons", [])
    if not isinstance(lessons, list) or not lessons:
        errors.append(_error("", index_path.name, "course index must contain a non-empty lessons array"))
        lessons = []

    backlog = _load_backlog(root, errors)
    index_by_id: dict[str, dict[str, Any]] = {}
    for item in lessons:
        if not isinstance(item, dict):
            errors.append(_error("", index_path.name, "course index lesson entries must be objects"))
            continue
        lesson_id = str(item.get("id", "")).strip()
        if not lesson_id or lesson_id in index_by_id:
            errors.append(_error(lesson_id, index_path.name, "lesson id is missing or duplicated"))
            continue
        index_by_id[lesson_id] = item

    missing_from_index = sorted(set(backlog) - set(index_by_id))
    extra_in_index = sorted(set(index_by_id) - set(backlog))
    for lesson_id in missing_from_index:
        errors.append(_error(lesson_id, index_path.name, "lesson exists in backlog but not in course index"))
    for lesson_id in extra_in_index:
        errors.append(_error(lesson_id, index_path.name, "lesson exists in course index but not in backlog"))
    for lesson_id in sorted(set(backlog) & set(index_by_id)):
        planned = backlog[lesson_id]
        indexed = index_by_id[lesson_id]
        if planned.get("project_path") != indexed.get("path"):
            errors.append(_error(lesson_id, index_path.name, "project path differs between backlog and course index"))
        for field in ("scene_count", "exercise_count"):
            index_field = "scenes" if field == "scene_count" else "exercises"
            if planned.get(field) != indexed.get(index_field):
                errors.append(_error(lesson_id, index_path.name, f"{field} differs between backlog and course index"))

    pending_count = 0
    valid_count = 0
    seen_ids: set[str] = set()
    for lesson in lessons:
        if not isinstance(lesson, dict):
            continue
        lesson_id = str(lesson.get("id", "")).strip()
        lesson_path = lesson.get("path")
        lesson_errors: list[dict[str, str]] = []
        if not lesson_id or lesson_id in seen_ids:
            lesson_errors.append(_error(lesson_id, index_path.name, "lesson id is missing or duplicated"))
        seen_ids.add(lesson_id)

        directory = _safe_lesson_directory(root, lesson_path)
        if directory is None:
            lesson_errors.append(_error(lesson_id, index_path.name, "lesson path is missing, absolute or unsafe"))
            errors.extend(lesson_errors)
            lessons_report.append({
                "lesson_id": lesson_id, "path": str(lesson_path or ""),
                "status": "failed", "scene_count": 0, "question_count": 0,
                "style_id": None, "approvals": {"script": None, "storyboard": None},
                "errors": lesson_errors,
            })
            continue

        missing = [name for name in REQUIRED_FILES if not (directory / name).is_file()]
        for name in missing:
            lesson_errors.append(_error(lesson_id, name, "required lesson artifact is missing"))
        empty = [
            name for name in REQUIRED_FILES
            if (directory / name).is_file() and (directory / name).stat().st_size == 0
        ]
        for name in empty:
            lesson_errors.append(_error(lesson_id, name, "required lesson artifact is empty"))

        def read_if_present(name: str) -> dict[str, Any] | None:
            path = directory / name
            return _read_json(path, lesson_errors, lesson_id) if path.is_file() and path.stat().st_size else None

        task = read_if_present("01_任务.json")
        script_review = read_if_present("05_审核意见.json")
        storyboard = read_if_present("07_分镜.json")
        storyboard_review = read_if_present("07_分镜审核.json")
        exercises = read_if_present("练习.json")

        if task is not None:
            if task.get("style_id") not in VALID_STYLE_IDS:
                lesson_errors.append(_error(lesson_id, "01_任务.json", "unknown or missing style_id"))
            if not _positive_number(task.get("duration_seconds")):
                lesson_errors.append(_error(lesson_id, "01_任务.json", "duration_seconds must be finite and positive"))
            project_id = task.get("project_id")
            if not isinstance(project_id, str) or not project_id.strip() or project_id != directory.name:
                lesson_errors.append(_error(lesson_id, "01_任务.json", "project_id must match the lesson directory name"))

        scenes = storyboard.get("scenes", []) if storyboard else []
        if storyboard is not None:
            if not isinstance(scenes, list) or not scenes:
                lesson_errors.append(_error(lesson_id, "07_分镜.json", "storyboard must contain at least one scene"))
                scenes = []
            expected_scenes = lesson.get("scenes")
            if isinstance(expected_scenes, int) and not isinstance(expected_scenes, bool) and expected_scenes != len(scenes):
                lesson_errors.append(_error(lesson_id, "07_分镜.json", f"scene count mismatch: index={expected_scenes}, actual={len(scenes)}"))
            scene_ids: set[str] = set()
            for position, scene in enumerate(scenes, start=1):
                if not isinstance(scene, dict):
                    lesson_errors.append(_error(lesson_id, "07_分镜.json", f"scene {position} must be an object"))
                    continue
                scene_id = str(scene.get("scene_id", "")).strip()
                if not scene_id or scene_id in scene_ids:
                    lesson_errors.append(_error(lesson_id, "07_分镜.json", f"scene {position} has a missing or duplicate scene_id"))
                scene_ids.add(scene_id)
                narration = scene.get("narration", {})
                visual = scene.get("visual", {})
                if not isinstance(narration, dict) or not str(narration.get("spoken_text", "")).strip():
                    lesson_errors.append(_error(lesson_id, "07_分镜.json", f"{scene_id or position}: spoken_text is empty"))
                if not isinstance(visual, dict) or not str(visual.get("component", "")).strip():
                    lesson_errors.append(_error(lesson_id, "07_分镜.json", f"{scene_id or position}: visual.component is empty"))
                estimate = scene.get("estimated_duration_seconds")
                if estimate is not None and not _positive_number(estimate):
                    lesson_errors.append(_error(lesson_id, "07_分镜.json", f"{scene_id or position}: estimated duration must be finite and positive"))

        questions = exercises.get("questions", []) if exercises else []
        if exercises is not None:
            if not isinstance(questions, list) or not questions:
                lesson_errors.append(_error(lesson_id, "练习.json", "exercise package must contain questions"))
                questions = []
            expected_questions = lesson.get("exercises")
            if isinstance(expected_questions, int) and not isinstance(expected_questions, bool) and expected_questions != len(questions):
                lesson_errors.append(_error(lesson_id, "练习.json", f"question count mismatch: index={expected_questions}, actual={len(questions)}"))
            question_ids: set[str] = set()
            for position, question in enumerate(questions, start=1):
                if not isinstance(question, dict):
                    lesson_errors.append(_error(lesson_id, "练习.json", f"question {position} must be an object"))
                    continue
                question_id = str(question.get("id", f"Q{position}"))
                if question_id in question_ids:
                    lesson_errors.append(_error(lesson_id, "练习.json", f"duplicate question id: {question_id}"))
                question_ids.add(question_id)
                if not str(question.get("question", "")).strip():
                    lesson_errors.append(_error(lesson_id, "练习.json", f"{question_id}: question text is empty"))
                options = question.get("options", [])
                answer = question.get("correct_index")
                if not isinstance(options, list) or len(options) < 2:
                    lesson_errors.append(_error(lesson_id, "练习.json", f"{question_id}: at least two options are required"))
                else:
                    if any(not isinstance(option, str) or not option.strip() for option in options):
                        lesson_errors.append(_error(lesson_id, "练习.json", f"{question_id}: options must be non-empty strings"))
                    if len({option.strip() for option in options if isinstance(option, str)}) != len(options):
                        lesson_errors.append(_error(lesson_id, "练习.json", f"{question_id}: duplicate options are not allowed"))
                    if not isinstance(answer, int) or isinstance(answer, bool) or answer < 0 or answer >= len(options):
                        lesson_errors.append(_error(lesson_id, "练习.json", f"{question_id}: correct_index is outside the options"))
                if not str(question.get("explanation", "")).strip():
                    lesson_errors.append(_error(lesson_id, "练习.json", f"{question_id}: explanation is empty"))

        approvals = {
            "script": script_review.get("approved") if script_review else None,
            "storyboard": storyboard_review.get("approved") if storyboard_review else None,
        }
        for stage, review in (("script", script_review), ("storyboard", storyboard_review)):
            if review is not None:
                review_file = "05_审核意见.json" if stage == "script" else "07_分镜审核.json"
                if not isinstance(review.get("approved"), bool):
                    lesson_errors.append(_error(lesson_id, review_file, "approved must be a boolean"))
                elif review["approved"] and (
                    not str(review.get("reviewer", "")).strip()
                    or not str(review.get("reviewed_at", "")).strip()
                ):
                    lesson_errors.append(_error(lesson_id, review_file, "approved review requires reviewer and reviewed_at"))

        lesson_pending = any(value is not True for value in approvals.values())
        if lesson_pending:
            pending_count += 1
        if not lesson_errors:
            valid_count += 1
        errors.extend(lesson_errors)
        lessons_report.append({
            "lesson_id": lesson_id,
            "path": str(lesson_path),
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
        "backlog_lesson_count": len(backlog),
        "errors": errors,
        "lessons": lessons_report,
        "limitations": [
            "本报告检查文件完整性、课程索引与知识点清单一致性、字段结构、练习答案索引和审核状态。",
            "不证明数学内容、教材版本适配、教学效果、配音质量或视觉美感正确。",
            "任何课程都不会因为自动审计通过而被自动批准或发布。",
        ],
    }
