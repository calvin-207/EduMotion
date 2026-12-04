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
