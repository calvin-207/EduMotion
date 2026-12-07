import subprocess
from pathlib import Path

import pytest

from edumotion.providers.hyperframes import HyperFramesError, HyperFramesRunner


def test_hyperframes_cli_is_pinned():
    runner = HyperFramesRunner(version="0.10.13")
    assert runner._argv("render", "--json") == [
        "npx", "--yes", "hyperframes@0.10.13", "render", "--json"
    ]


def test_hyperframes_lint_and_check(monkeypatch, tmp_path):
    calls = []
    # Keep argv POSIX-shaped on Windows so the fake can match commands;
    # the cmd.exe shim itself is exercised by the real render smoke.
    monkeypatch.setattr(HyperFramesRunner, "_portable_argv", staticmethod(lambda arguments: arguments))

    def fake_run(command, **kwargs):
        calls.append(command)
        if command[0] == "npm":
            project = Path(kwargs["cwd"])
            bundle = project / "node_modules" / "gsap" / "dist" / "gsap.min.js"
            bundle.parent.mkdir(parents=True, exist_ok=True)
            bundle.write_text("gsap", encoding="utf-8")
            binary = project / "node_modules" / ".bin" / "hyperframes"
            binary.parent.mkdir(parents=True, exist_ok=True)
            binary.write_text("cli", encoding="utf-8")
            return subprocess.CompletedProcess(command, 0, "", "")
        stdout = '{"ok":true}' if "check" in command else '{"ok":true}'
        return subprocess.CompletedProcess(command, 0, stdout, "")

    (tmp_path / "package.json").write_text('{"dependencies":{"hyperframes":"0.10.13","gsap":"3.13.0"}}', encoding="utf-8")
    monkeypatch.setattr(subprocess, "run", fake_run)
    result = HyperFramesRunner().lint_and_check(tmp_path)
    assert result["check"]["ok"] is True
    assert len(calls) == 3


def test_hyperframes_render_requires_nonempty_output(monkeypatch, tmp_path):
    monkeypatch.setattr(HyperFramesRunner, "_portable_argv", staticmethod(lambda arguments: arguments))

    def fake_run(command, **kwargs):
        if command[0] == "npm":
            project = Path(kwargs["cwd"])
            bundle = project / "node_modules" / "gsap" / "dist" / "gsap.min.js"
            bundle.parent.mkdir(parents=True, exist_ok=True)
            bundle.write_text("gsap", encoding="utf-8")
            binary = project / "node_modules" / ".bin" / "hyperframes"
            binary.parent.mkdir(parents=True, exist_ok=True)
            binary.write_text("cli", encoding="utf-8")
            return subprocess.CompletedProcess(command, 0, "", "")
        output = Path(command[command.index("--output") + 1])
        output.write_bytes(b"mp4")
        return subprocess.CompletedProcess(command, 0, '{"ok":true}', "")

    (tmp_path / "package.json").write_text('{"dependencies":{"hyperframes":"0.10.13","gsap":"3.13.0"}}', encoding="utf-8")
    monkeypatch.setattr(subprocess, "run", fake_run)
    result = HyperFramesRunner().render(tmp_path, tmp_path / "out.mp4", fps=30)
    assert result["bytes"] == 3


def test_hyperframes_nonzero_exit_is_reported(monkeypatch, tmp_path):
    def fake_run(command, **kwargs):
        return subprocess.CompletedProcess(command, 1, "", "bad composition")

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(HyperFramesError, match="bad composition"):
        HyperFramesRunner().run(tmp_path, "lint")
