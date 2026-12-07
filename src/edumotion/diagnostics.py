from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from typing import Any


def _version(binary: str, args: list[str]) -> str | None:
    executable = shutil.which(binary)
    if not executable:
        return None
    try:
        result = subprocess.run(
            [executable, *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return (result.stdout or result.stderr).strip().splitlines()[0]


def environment_report() -> dict[str, Any]:
    checks: list[dict[str, str]] = []

    def add(name: str, status: str, details: str) -> None:
        checks.append({"name": name, "status": status, "details": details})

    python_ok = sys.version_info >= (3, 11)
    add("Python", "passed" if python_ok else "failed", sys.version.split()[0])

    node = _version(os.getenv("NODE_EXECUTABLE", "node"), ["--version"])
    node_match = re.search(r"(\d+)\.(\d+)\.(\d+)", node or "")
    node_ok = bool(node_match and tuple(map(int, node_match.groups())) >= (22, 19, 0))
    add("Node.js", "passed" if node_ok else "failed", node or "not installed; requires 22.19+")

    npm = _version(os.getenv("NPM_EXECUTABLE", "npm"), ["--version"])
    add("npm", "passed" if npm else "failed", npm or "not installed")

    ffmpeg = shutil.which(os.getenv("FFMPEG_COMMAND", "ffmpeg"))
    ffprobe = shutil.which(os.getenv("FFPROBE_COMMAND", "ffprobe"))
    add("FFmpeg", "passed" if ffmpeg else "failed", ffmpeg or "not installed")
    add("FFprobe", "passed" if ffprobe else "failed", ffprobe or "not installed")

    hyperframes_version = os.getenv("HYPERFRAMES_CLI_VERSION", "0.10.13")
    pinned = bool(re.fullmatch(r"\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?", hyperframes_version))
    add(
        "HyperFrames CLI",
        "passed" if pinned else "failed",
        f"pinned version {hyperframes_version}" if pinned else "set an exact semantic version",
    )

    has_key = bool(os.getenv("ELEVENLABS_API_KEY"))
    has_voice = bool(os.getenv("ELEVENLABS_VOICE_ID"))
    credentials_ok = has_key and has_voice
    add(
        "ElevenLabs",
        "passed" if credentials_ok else "warning",
        "API key and voice ID configured" if credentials_ok else "configure ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID",
    )

    font_path = os.getenv("EDUMOTION_CJK_FONT")
    font_ok = bool(font_path and os.path.isfile(font_path))
    add(
        "CJK font",
        "passed" if font_ok else "warning",
        font_path if font_ok else "no local font configured; verify host fallback or pass --font-file",
    )

    blocking = [item for item in checks if item["status"] == "failed"]
    warnings = [item for item in checks if item["status"] == "warning"]
    return {
        "ready": not blocking,
        "checks": checks,
        "blocking_count": len(blocking),
        "warning_count": len(warnings),
    }
