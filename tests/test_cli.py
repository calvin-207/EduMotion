import json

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
    monkeypatch.setattr(cli, "_style_tokens_path", lambda: style)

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
    monkeypatch.setattr(cli, "_require_running", lambda _project, _stage: None)
    monkeypatch.setattr(cli, "_style_tokens_path", lambda: style)

    cli.storyboard_preview(project)

    review = json.loads(review_path.read_text(encoding="utf-8"))
    assert review["approved"] is False
    assert review["blocking"]
    assert review["suggestions"] == "把标题再放大一点"


def test_visual_style_profiles_are_available_and_valid():
    from edumotion.cli import _style_tokens_path

    for style_id in (
        "math-lab-v1", "marker-sketch-v1", "math-visualization-v1",
        "children-illustration-v1", "chalkboard-v1",
    ):
        payload = json.loads(_style_tokens_path(style_id).read_text(encoding="utf-8"))
        assert payload["style_id"] == style_id
        assert payload["colors"]["background"].startswith("#")
