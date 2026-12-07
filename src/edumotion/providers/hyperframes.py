from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from typing import Any


class HyperFramesError(RuntimeError):
    """HyperFrames CLI failed or returned an invalid result."""


class HyperFramesRunner:
    """Pinned, non-interactive HyperFrames CLI adapter."""

    def __init__(
        self,
        version: str | None = None,
        executable: str | None = None,
        timeout_seconds: int = 3600,
        npm_executable: str | None = None,
    ) -> None:
        self.version = version or os.getenv("HYPERFRAMES_CLI_VERSION", "0.10.13")
        self.executable = executable or os.getenv("HYPERFRAMES_EXECUTABLE", "npx")
        self.npm_executable = npm_executable or os.getenv("NPM_EXECUTABLE", "npm")
        self.timeout_seconds = timeout_seconds
        if not re.fullmatch(r"\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?", self.version):
            raise HyperFramesError("HYPERFRAMES_CLI_VERSION must be an exact semantic version")

    @staticmethod
    def _portable_argv(arguments: list[str]) -> list[str]:
        if os.name == "nt":
            resolved = shutil.which(arguments[0])
            if resolved and resolved.lower().endswith((".cmd", ".bat")):
                command_line = subprocess.list2cmdline([resolved, *arguments[1:]])
                return ["cmd.exe", "/d", "/s", "/c", command_line]
        return arguments

    def _argv(self, *arguments: str) -> list[str]:
        executable_name = Path(self.executable).name.lower()
        if executable_name in {"npx", "npx.cmd"}:
            return [self.executable, "--yes", f"hyperframes@{self.version}", *arguments]
        return [self.executable, *arguments]

    def run(self, project_dir: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
        project_dir = Path(project_dir).resolve()
        if not project_dir.is_dir():
            raise HyperFramesError(f"HyperFrames project directory does not exist: {project_dir}")
        command = self._portable_argv(self._argv(*arguments))
        environment = os.environ.copy()
        environment.setdefault("HYPERFRAMES_AGENT", "1")
        environment.setdefault("HYPERFRAMES_NO_TELEMETRY", "1")
        try:
            result = subprocess.run(
                command,
                cwd=project_dir,
                env=environment,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout_seconds,
                check=False,
            )
        except FileNotFoundError as exc:
            raise HyperFramesError(f"cannot find executable: {command[0]}") from exc
        except subprocess.TimeoutExpired as exc:
            raise HyperFramesError(f"HyperFrames command timed out after {self.timeout_seconds}s") from exc
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "no diagnostic output").strip()
            raise HyperFramesError(
                f"HyperFrames command failed ({result.returncode}): "
                f"{' '.join(command)}\\n{detail[-4000:]}"
            )
        return result

    def install_dependencies(self, project_dir: Path) -> None:
        project_dir = Path(project_dir).resolve()
        package_json = project_dir / "package.json"
        if not package_json.is_file():
            raise HyperFramesError("HyperFrames project is missing package.json")
        try:
            package = json.loads(package_json.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise HyperFramesError("HyperFrames project package.json is invalid") from exc
        if package.get("dependencies", {}).get("hyperframes") != self.version:
            raise HyperFramesError(
                f"project HyperFrames version must match the pinned CLI version {self.version}"
            )
        gsap_bundle = project_dir / "node_modules" / "gsap" / "dist" / "gsap.min.js"
        bin_dir = project_dir / "node_modules" / ".bin"
        cli_binary = any((bin_dir / name).exists() for name in ("hyperframes", "hyperframes.cmd", "hyperframes.ps1"))
        if gsap_bundle.is_file() and cli_binary:
            return
        npm_command = self._portable_argv(
            [self.npm_executable, "install", "--no-audit", "--no-fund"]
        )
        try:
            result = subprocess.run(
                npm_command,
                cwd=project_dir,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=min(self.timeout_seconds, 900),
                check=False,
            )
        except FileNotFoundError as exc:
            raise HyperFramesError(f"cannot find npm executable: {self.npm_executable}") from exc
        except subprocess.TimeoutExpired as exc:
            raise HyperFramesError("npm install timed out while installing pinned render dependencies") from exc
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "npm install failed").strip()
            raise HyperFramesError(f"cannot install pinned HyperFrames project dependencies: {detail[-4000:]}")
        cli_installed = any((bin_dir / name).exists() for name in ("hyperframes", "hyperframes.cmd", "hyperframes.ps1"))
        if not gsap_bundle.is_file() or not cli_installed:
            raise HyperFramesError("npm install finished but pinned HyperFrames/GSAP binaries are missing")

    def lint_and_check(self, project_dir: Path) -> dict[str, Any]:
        self.install_dependencies(project_dir)
        lint = self.run(project_dir, "lint", "--json")
        check = self.run(project_dir, "check", "--json")
        try:
            check_result = json.loads(check.stdout)
        except json.JSONDecodeError as exc:
            raise HyperFramesError("HyperFrames check did not return valid JSON") from exc
        if check_result.get("ok") is False:
            raise HyperFramesError(f"HyperFrames check rejected the composition: {check_result}")
        return {
            "version": self.version,
            "lint_stdout": lint.stdout[-2000:],
            "check": check_result,
        }

    def render(
        self,
        project_dir: Path,
        output_path: Path,
        fps: int = 30,
        quality: str = "delivery",
    ) -> dict[str, Any]:
        project_dir = Path(project_dir).resolve()
        self.install_dependencies(project_dir)
        if quality not in {"draft", "looks", "delivery", "standard", "high"}:
            raise HyperFramesError(f"unsupported HyperFrames quality preset: {quality}")
        if fps < 1 or fps > 240:
            raise HyperFramesError("fps must be between 1 and 240")
        output_path = Path(output_path)
        if not output_path.is_absolute():
            output_path = project_dir / output_path
        output_path.parent.mkdir(parents=True, exist_ok=True)
        result = self.run(
            project_dir,
            "render",
            "--output",
            str(output_path),
            "--fps",
            str(fps),
            "--quality",
            quality,
            "--json",
        )
        if not output_path.is_file() or output_path.stat().st_size == 0:
            raise HyperFramesError("HyperFrames reported success but the MP4 output is missing or empty")
        try:
            metadata = json.loads(result.stdout) if result.stdout.strip() else {}
        except json.JSONDecodeError:
            metadata = {"stdout": result.stdout[-2000:]}
        return {
            "output_path": str(output_path),
            "bytes": output_path.stat().st_size,
            "version": self.version,
            "result": metadata,
        }
