import json
from pathlib import Path

import pytest
import yaml

from edumotion.pipeline import Pipeline, PipelineError

ROOT = Path(__file__).resolve().parents[1]


def write(path: Path, content: str = "ok") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def make_simple_pipeline(tmp_path: Path) -> Pipeline:
    config = tmp_path / "pipeline.yaml"
    config.write_text(
        yaml.safe_dump({
            "stages": {
                "task": {"depends_on": [], "required": ["task.json"], "approval": False},
                "review": {
                    "depends_on": ["task"],
                    "required": ["review.json"],
                    "approval": True,
                    "approval_artifact": "review.json",
                },
                "storyboard": {
                    "depends_on": ["review"],
                    "required": ["storyboard.json"],
                    "approval": False,
                },
            }
        }),
        encoding="utf-8",
    )
    return Pipeline(config)


def complete_stage(pipeline: Pipeline, project: Path, stage: str, artifact: str, content: str = "ok"):
    pipeline.start(project, stage)
    write(project / artifact, content)
    return pipeline.complete(project, stage)


def test_status_initializes_all_stages(tmp_path):
    pipeline = Pipeline(ROOT / "config/pipeline.yaml")
    assert pipeline.status(tmp_path)["research"] == "pending"


def test_cycle_and_unknown_dependency_rejected(tmp_path):
    cycle = tmp_path / "cycle.yaml"
    cycle.write_text("stages:\n  a: {depends_on: [b]}\n  b: {depends_on: [a]}\n", encoding="utf-8")
    with pytest.raises(PipelineError, match="cycle"):
        Pipeline(cycle)
    unknown = tmp_path / "unknown.yaml"
    unknown.write_text("stages:\n  a: {depends_on: [missing]}\n", encoding="utf-8")
    with pytest.raises(PipelineError, match="unknown dependencies"):
        Pipeline(unknown)


def test_downstream_is_blocked_until_dependency_completed(tmp_path):
    pipeline = make_simple_pipeline(tmp_path)
    project = tmp_path / "project"
    with pytest.raises(PipelineError, match="dependency task is pending"):
        pipeline.start(project, "review")
    complete_stage(pipeline, project, "task", "task.json")
    pipeline.start(project, "review")


def test_approval_gate_requires_explicit_approved_review(tmp_path):
    pipeline = make_simple_pipeline(tmp_path)
    project = tmp_path / "project"
    complete_stage(pipeline, project, "task", "task.json")
    pipeline.start(project, "review")
    write(project / "review.json", json.dumps({"approved": False, "blocking": "incorrect fact"}))
    pipeline.complete(project, "review")
    with pytest.raises(PipelineError, match="not explicitly approved"):
        pipeline.approve(project, "review")
    write(project / "review.json", json.dumps({"approved": True, "blocking": ""}))
    with pytest.raises(PipelineError, match="artifacts changed after completion"):
        pipeline.approve(project, "review")
    pipeline.invalidate(project, "review")
    pipeline.start(project, "review")
    write(project / "review.json", json.dumps({"approved": True, "blocking": ""}))
    pipeline.complete(project, "review")
    pipeline.approve(project, "review")
    pipeline.start(project, "storyboard")


def test_invalidation_includes_changed_stage_and_all_descendants(tmp_path):
    pipeline = Pipeline(ROOT / "config/pipeline.yaml")
    project = tmp_path / "project"
    invalidated = pipeline.invalidate(project, "script")
    assert invalidated == [
        "script", "review", "final_script", "storyboard", "voice",
        "alignment", "timeline", "animation", "render", "inspection", "delivery",
    ]
    assert pipeline.status(project)["script"] == "stale"
    assert pipeline.status(project)["voice"] == "stale"


def test_changed_dependency_artifact_blocks_downstream_start(tmp_path):
    pipeline = make_simple_pipeline(tmp_path)
    project = tmp_path / "project"
    complete_stage(pipeline, project, "task", "task.json", "version 1")
    write(project / "task.json", "version 2")
    with pytest.raises(PipelineError, match="changed after completion"):
        pipeline.start(project, "review")


def test_complete_requires_running_and_required_artifacts(tmp_path):
    pipeline = make_simple_pipeline(tmp_path)
    project = tmp_path / "project"
    with pytest.raises(PipelineError, match="must be running"):
        pipeline.complete(project, "task")
    pipeline.start(project, "task")
    with pytest.raises(PipelineError, match="missing required artifacts"):
        pipeline.complete(project, "task")


def test_path_traversal_and_symlink_artifacts_are_rejected(tmp_path):
    unsafe = tmp_path / "unsafe.yaml"
    unsafe.write_text("stages:\n  task: {depends_on: [], required: ['../outside']}\n", encoding="utf-8")
    with pytest.raises(PipelineError, match="safe relative"):
        Pipeline(unsafe)
    pipeline = make_simple_pipeline(tmp_path)
    with pytest.raises(PipelineError, match="unsafe artifact path"):
        pipeline._safe_relative_path("dir\\\\file.txt")
    with pytest.raises(PipelineError, match="unsafe artifact path"):
        pipeline._safe_relative_path("bad\\x00name")
    project = tmp_path / "project"
    pipeline.start(project, "task")
    outside = tmp_path / "outside.txt"
    write(outside)
    (project / "task.json").symlink_to(outside)
    with pytest.raises(PipelineError, match="symlinks"):
        pipeline.complete(project, "task")


def test_task_schema_is_enforced_on_stage_completion(tmp_path):
    pipeline = Pipeline(ROOT / "config/pipeline.yaml")
    project = tmp_path / "project"
    pipeline.start(project, "task")
    write(project / "01_任务.json", '{"grade":99}')
    with pytest.raises(PipelineError, match="contract validation failed"):
        pipeline.complete(project, "task")

def test_required_status_condition_blocks_failed_quality_gate(tmp_path):
    config = tmp_path / "quality.yaml"
    config.write_text(
        "stages:\n  inspection:\n    depends_on: []\n    required: [quality.json]\n    required_status: {artifact: quality.json, field: status, equals: passed}\n",
        encoding="utf-8",
    )
    pipeline = Pipeline(config)
    project = tmp_path / "project"
    pipeline.start(project, "inspection")
    write(project / "quality.json", json.dumps({"status": "failed"}))
    with pytest.raises(PipelineError, match="expected 'passed'"):
        pipeline.complete(project, "inspection")
