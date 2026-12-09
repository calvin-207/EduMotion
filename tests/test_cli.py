import json
from pathlib import Path

from edumotion import cli
from edumotion.pipeline import Pipeline


def test_installed_package_resources_include_config_schemas_demo_and_style(monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    config = cli._config_path()
    demo = cli._demo_path()
    style = cli._style_tokens_path()
    assert config.is_file()
    assert (config.parent.parent / "schemas" / "task.schema.json").is_file()
    assert (demo / "01_任务.json").is_file()
    assert (demo / "05_改稿.html").is_file()
    assert style.is_file()
    pipeline = Pipeline(config)
    assert "delivery" in pipeline.stages
    pipeline._validate_contracts(demo, "task")


def test_init_demo_works_without_repository_root(monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    target = tmp_path / "new-project"
    cli.init_demo(project=target)
    assert (target / "01_任务.json").is_file()
    assert (target / "manifest.json").is_file()
    assert Pipeline(cli._config_path()).status(target)["task"] == "pending"


def test_storyboard_preview_creates_unapproved_review_template(monkeypatch, tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "07_分镜.json").write_text(
        json.dumps(
            {
                "project_id": "PREVIEW-TEST",
                "scenes": [
                    {
                        "scene_id": "S001",
                        "title": "一亿",
                        "learning_objective": "认识一亿",
                        "narration": {"spoken_text": "一亿有多大？", "display_text": "1亿"},
                        "visual": {"component": "PlaceValue", "props": {"focus": "100000000"}},
                    }
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    style = tmp_path / "tokens.json"
    style.write_text(json.dumps({"colors": {"primary": "#356AE6"}}), encoding="utf-8")
    monkeypatch.setattr(cli, "_require_running", lambda _project, _stage: None)
    monkeypatch.setattr(cli, "_style_tokens_path", lambda _style_id=None: style)
    (project / "01_任务.json").write_text(json.dumps({"style_id": "math-lab-v1"}), encoding="utf-8")

    cli.storyboard_preview(project)

    preview = (project / "07_分镜预览.html").read_text(encoding="utf-8")
    review = json.loads((project / "07_分镜审核.json").read_text(encoding="utf-8"))
    assert "分镜视觉预览" in preview
    assert "1 | 0000 | 0000" in preview
    assert review["approved"] is False
    assert review["blocking"]


def test_storyboard_preview_resets_stale_approval(monkeypatch, tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "07_分镜.json").write_text(
        json.dumps(
            {
                "project_id": "PREVIEW-RESET",
                "scenes": [
                    {
                        "scene_id": "S001",
                        "title": "一亿",
                        "learning_objective": "认识一亿",
                        "narration": {"spoken_text": "一亿", "display_text": "1亿"},
                        "visual": {"component": "PlaceValue", "props": {"focus": "100000000"}},
                    }
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    review_path = project / "07_分镜审核.json"
    review_path.write_text(
        json.dumps({"approved": True, "blocking": "", "suggestions": "把标题再放大一点"}),
        encoding="utf-8",
    )
    style = tmp_path / "tokens.json"
    style.write_text(json.dumps({"colors": {}}), encoding="utf-8")
    (project / "01_任务.json").write_text(json.dumps({"style_id": "math-lab-v1"}), encoding="utf-8")
    monkeypatch.setattr(cli, "_require_running", lambda _project, _stage: None)
    monkeypatch.setattr(cli, "_style_tokens_path", lambda _style_id=None: style)

    cli.storyboard_preview(project)

    review = json.loads(review_path.read_text(encoding="utf-8"))
    assert review["approved"] is False
    assert review["blocking"]
    assert review["suggestions"] == "把标题再放大一点"


def test_storyboard_preview_uses_the_task_style_like_compose_does(tmp_path):
    """The page a human approves must show the style the render will produce."""
    project = tmp_path / "project"
    project.mkdir()
    storyboard = {
        "project_id": "PREVIEW-STYLE",
        "scenes": [
            {
                "scene_id": "S001",
                "title": "认识一亿",
                "learning_objective": "认识一亿",
                "narration": {"spoken_text": "一亿有多大？", "display_text": "1亿"},
                "visual": {"component": "PlaceValue", "props": {"focus": "100000000"}},
            }
        ],
    }
    (project / "07_分镜.json").write_text(json.dumps(storyboard, ensure_ascii=False), encoding="utf-8")
    task = json.loads((cli._demo_path() / "01_任务.json").read_text(encoding="utf-8"))
    task["style_id"] = "marker-sketch-v1"
    (project / "01_任务.json").write_text(json.dumps(task, ensure_ascii=False), encoding="utf-8")
    (project / "02_资源.md").write_text("研究", encoding="utf-8")
    pipeline = Pipeline(cli._config_path())
    for stage, artifacts in {
        "task": ["01_任务.json"],
        "research": ["02_资源.md"],
        "questions": ["03_疑问.md"],
        "script": ["04_初稿.md"],
    }.items():
        for relative in artifacts:
            if not (project / relative).exists():
                (project / relative).write_text("占位", encoding="utf-8")
        pipeline.start(project, stage)
        pipeline.complete(project, stage)
    (project / "05_审核意见.json").write_text(
        json.dumps({"approved": True, "blocking": "", "suggestions": ""}), encoding="utf-8"
    )
    (project / "05_改稿.html").write_text("<html></html>", encoding="utf-8")
    pipeline.start(project, "review")
    pipeline.complete(project, "review")
    pipeline.approve(project, "review")
    (project / "06_定稿.md").write_text("定稿", encoding="utf-8")
    pipeline.start(project, "final_script")
    pipeline.complete(project, "final_script")
    pipeline.approve(project, "final_script")
    pipeline.start(project, "storyboard")

    cli.storyboard_preview(project, style_id=None)

    preview = (project / "07_分镜预览.html").read_text(encoding="utf-8")
    assert 'data-style-id="marker-sketch-v1"' in preview

    cli.storyboard_preview(project, style_id="chalkboard-v1")

    preview = (project / "07_分镜预览.html").read_text(encoding="utf-8")
    assert 'data-style-id="chalkboard-v1"' in preview


def test_visual_style_profiles_are_available_and_valid():
    from edumotion.cli import _style_tokens_path

    for style_id in (
        "math-lab-v1", "marker-sketch-v1", "math-visualization-v1",
        "children-illustration-v1", "chalkboard-v1",
    ):
        payload = json.loads(_style_tokens_path(style_id).read_text(encoding="utf-8"))
        assert payload["style_id"] == style_id
        assert payload["colors"]["background"].startswith("#")


def test_render_writes_the_preview_next_to_the_project_for_a_relative_project_path(monkeypatch, tmp_path):
    """HyperFramesRunner rebases a relative --output onto the composition directory,
    so a relative PROJECT (as documented in the README loop) must still land 11_预览.mp4 in the project."""
    project = tmp_path / "lessons" / "MATH-G4-TEST"
    project.mkdir(parents=True)
    (project / "09_时间轴.json").write_text(json.dumps({"fps": 30, "total_duration_seconds": 5.0}), encoding="utf-8")
    captured = {}

    class FakeRunner:
        def lint_and_check(self, _project_dir):
            return {"check": {}}

        def render(self, _project_dir, output_path, fps=30, quality="delivery"):
            captured["output_path"] = output_path
            captured["fps"] = fps
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            Path(output_path).write_bytes(b"mp4")
            return {"output_path": str(output_path)}

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "_require_running", lambda _project, _stage: None)
    monkeypatch.setattr(cli, "HyperFramesRunner", FakeRunner)

    cli.render(project / ".." / "MATH-G4-TEST", quality="draft")

    assert captured["output_path"] == (project / "11_预览.mp4").resolve()
    assert Path(captured["output_path"]).is_absolute()
    assert (project / "11_预览.mp4").read_bytes() == b"mp4"
