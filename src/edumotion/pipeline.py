from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import tempfile
from typing import Any, Iterator

import yaml


class PipelineError(ValueError):
    """Raised when a pipeline transition or artifact contract is invalid."""


class Pipeline:
    MANIFEST_VERSION = 2
    VALID_STATES = {"pending", "running", "completed", "approved", "failed", "blocked", "stale"}

    def __init__(self, config: Path):
        self.config_path = Path(config).resolve()
        try:
            raw = yaml.safe_load(self.config_path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            raise PipelineError(f"cannot read pipeline config: {exc}") from exc
        if not isinstance(raw, dict) or not isinstance(raw.get("stages"), dict) or not raw["stages"]:
            raise PipelineError("pipeline config must contain a non-empty stages mapping")
        self.stages: dict[str, dict[str, Any]] = raw["stages"]
        self._check_graph()

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    @staticmethod
    def _safe_relative_path(value: str) -> PurePosixPath:
        if not isinstance(value, str) or not value or "\\\\" in value or "\\x00" in value:
            raise PipelineError(f"unsafe artifact path: {value!r}")
        path = PurePosixPath(value)
        if path.is_absolute() or PureWindowsPath(value).is_absolute() or any(part in {"", ".", ".."} for part in value.split("/")):
            raise PipelineError(f"artifact path must be a safe relative path: {value!r}")
        return path

    def _check_graph(self) -> None:
        for name, spec in self.stages.items():
            if not isinstance(name, str) or not name or not isinstance(spec, dict):
                raise PipelineError("stage names must be non-empty strings and stage definitions must be mappings")
            dependencies = spec.get("depends_on", [])
            required = spec.get("required", [])
            if not isinstance(dependencies, list) or not all(isinstance(item, str) for item in dependencies):
                raise PipelineError(f"{name}: depends_on must be a list of stage names")
            if not isinstance(required, list) or not all(isinstance(item, str) for item in required):
                raise PipelineError(f"{name}: required must be a list of relative artifact paths")
            for artifact in required:
                self._safe_relative_path(artifact)
            unknown = set(dependencies) - self.stages.keys()
            if unknown:
                raise PipelineError(f"{name}: unknown dependencies {sorted(unknown)}")
            if "approval" in spec and not isinstance(spec["approval"], bool):
                raise PipelineError(f"{name}: approval must be a boolean")
            validators = spec.get("validators", [])
            if not isinstance(validators, list) or not all(isinstance(item, dict) for item in validators):
                raise PipelineError(f"{name}: validators must be a list of validator mappings")
            for validator in validators:
                self._safe_relative_path(validator.get("artifact", ""))
                self._safe_relative_path(validator.get("schema", ""))
            approval_artifact = spec.get("approval_artifact")
            if approval_artifact:
                self._safe_relative_path(approval_artifact)
            required_status = spec.get("required_status")
            if required_status:
                if not isinstance(required_status, dict):
                    raise PipelineError(f"{name}: required_status must be a mapping")
                self._safe_relative_path(required_status.get("artifact", ""))
                if not required_status.get("field") or "equals" not in required_status:
                    raise PipelineError(f"{name}: required_status needs field and equals")
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(name: str) -> None:
            if name in visiting:
                raise PipelineError(f"dependency cycle at {name}")
            if name in visited:
                return
            visiting.add(name)
            for dependency in self.stages[name].get("depends_on", []):
                visit(dependency)
            visiting.remove(name)
            visited.add(name)

        for stage_name in self.stages:
            visit(stage_name)

    @contextmanager
    def _project_lock(self, project: Path) -> Iterator[None]:
        project.mkdir(parents=True, exist_ok=True)
        lock_path = project / ".edumotion.lock"
        try:
            descriptor = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError as exc:
            raise PipelineError("project is locked by another EduMotion process; check .edumotion.lock") from exc
        try:
            os.write(descriptor, f"pid={os.getpid()} at={self._now()}".encode("utf-8"))
            os.close(descriptor)
            yield
        finally:
            try:
                lock_path.unlink(missing_ok=True)
            except OSError:
                pass

    def _project_artifact(self, project: Path, relative: str) -> Path:
        root = project.resolve()
        rel = self._safe_relative_path(relative)
        candidate = root.joinpath(*rel.parts)
        current = root
        for part in rel.parts:
            current = current / part
            if current.is_symlink():
                raise PipelineError(f"symlinks are not allowed in project artifacts: {relative}")
        try:
            candidate.resolve(strict=False).relative_to(root)
        except ValueError as exc:
            raise PipelineError(f"artifact escapes project directory: {relative}") from exc
        return candidate

    def load(self, project: Path) -> dict[str, Any]:
        project = Path(project)
        manifest_path = project / "manifest.json"
        if manifest_path.is_symlink():
            raise PipelineError("manifest.json must not be a symlink")
        if manifest_path.exists():
            try:
                data = json.loads(manifest_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise PipelineError(f"invalid manifest.json: {exc}") from exc
            if not isinstance(data, dict):
                raise PipelineError("manifest.json must contain a JSON object")
        else:
            data = {"project_id": project.name, "version": self.MANIFEST_VERSION, "stages": {}}
        if not isinstance(data.get("stages"), dict):
            raise PipelineError("manifest stages must be a JSON object")
        data["version"] = self.MANIFEST_VERSION
        data.setdefault("project_id", project.name)
        for name in self.stages:
            entry = data["stages"].setdefault(name, {"status": "pending", "attempts": 0})
            if not isinstance(entry, dict):
                raise PipelineError(f"manifest stage {name} must be an object")
            entry.setdefault("status", "pending")
            entry.setdefault("attempts", 0)
            if entry["status"] not in self.VALID_STATES:
                raise PipelineError(f"manifest stage {name} has invalid status {entry['status']!r}")
        return data

    def save(self, project: Path, data: dict[str, Any]) -> None:
        project.mkdir(parents=True, exist_ok=True)
        target = project / "manifest.json"
        if target.is_symlink():
            raise PipelineError("manifest.json must not be a symlink")
        payload = json.dumps(data, ensure_ascii=False, indent=2) + "\\n"
        descriptor, temporary = tempfile.mkstemp(prefix=".manifest-", suffix=".tmp", dir=project)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, target)
        finally:
            Path(temporary).unlink(missing_ok=True)

    def validate(self, project: Path, stage: str) -> list[str]:
        if stage not in self.stages:
            raise PipelineError(f"unknown stage: {stage}")
        missing = []
        for relative in self.stages[stage].get("required", []):
            path = self._project_artifact(project, relative)
            if not path.exists():
                missing.append(relative)
        return missing

    def _artifact_hash(self, project: Path, relative: str) -> None | str:
        path = self._project_artifact(project, relative)
        if not path.exists():
            raise PipelineError(f"required artifact does not exist: {relative}")
        digest = hashlib.sha256()
        if path.is_file():
            digest.update(relative.encode("utf-8"))
            digest.update(path.read_bytes())
            return digest.hexdigest()
        if not path.is_dir():
            raise PipelineError(f"required artifact is neither a file nor directory: {relative}")
        digest.update((relative + "/").encode("utf-8"))
        files = sorted(path.rglob("*"), key=lambda item: item.as_posix())
        if not files:
            digest.update(b"<empty-directory>")
        for item in files:
            if item.is_symlink():
                raise PipelineError(f"symlinks are not allowed in project artifacts: {item}")
            if item.is_file():
                digest.update(item.relative_to(project.resolve()).as_posix().encode("utf-8"))
                digest.update(item.read_bytes())
        return digest.hexdigest()

    def output_hash(self, project: Path, stage: str) -> str:
        if stage not in self.stages:
            raise PipelineError(f"unknown stage: {stage}")
        digest = hashlib.sha256()
        for relative in self.stages[stage].get("required", []):
            digest.update((self._artifact_hash(project, relative) or "").encode("ascii"))
        return digest.hexdigest()

    def _dependency_input_hash(self, project: Path, stage: str, data: dict[str, Any]) -> str:
        digest = hashlib.sha256()
        digest.update(json.dumps(self.stages[stage], ensure_ascii=False, sort_keys=True).encode("utf-8"))
        for dependency in self.stages[stage].get("depends_on", []):
            entry = data["stages"][dependency]
            recorded = entry.get("output_hash")
            if not recorded:
                raise PipelineError(f"{stage} blocked: dependency {dependency} has no recorded output hash")
            actual = self.output_hash(project, dependency)
            if actual != recorded:
                raise PipelineError(
                    f"{stage} blocked: artifacts from dependency {dependency} changed after completion; "
                    "invalidate and rerun the dependency"
                )
            digest.update(dependency.encode("utf-8"))
            digest.update(recorded.encode("ascii"))
        return digest.hexdigest()

    def _check_dependencies(self, project: Path, stage: str, data: dict[str, Any]) -> str:
        for dependency in self.stages[stage].get("depends_on", []):
            expected = "approved" if self.stages[dependency].get("approval", False) else "completed"
            actual = data["stages"][dependency]["status"]
            if actual != expected:
                raise PipelineError(
                    f"{stage} blocked: dependency {dependency} is {actual}; it must be {expected}"
                )
        return self._dependency_input_hash(project, stage, data)

    def start(self, project: Path, stage: str) -> dict[str, Any]:
        if stage not in self.stages:
            raise PipelineError(f"unknown stage: {stage}")
        with self._project_lock(project):
            data = self.load(project)
            entry = data["stages"][stage]
            if entry["status"] not in {"pending", "failed", "stale", "blocked"}:
                raise PipelineError(f"cannot start {stage} from state {entry['status']}")
            input_hash = self._check_dependencies(project, stage, data)
            entry.update({
                "status": "running",
                "attempts": int(entry.get("attempts", 0)) + 1,
                "started_at": self._now(),
                "input_hash": input_hash,
                "error": None,
            })
            self.save(project, data)
            return entry.copy()

    def _validate_contracts(self, project: Path, stage: str) -> None:
        from .validators import validate_json

        repository_root = self.config_path.parent.parent
        for validator in self.stages[stage].get("validators", []):
            artifact = self._project_artifact(project, validator["artifact"])
            schema_path = (repository_root / validator["schema"]).resolve()
            try:
                schema_path.relative_to(repository_root.resolve())
            except ValueError as exc:
                raise PipelineError("schema path escapes the EduMotion repository") from exc
            if not schema_path.is_file():
                raise PipelineError(f"schema file does not exist: {validator['schema']}")
            errors = validate_json(artifact, schema_path)
            if errors:
                raise PipelineError(f"contract validation failed for {validator['artifact']}: " + "; ".join(errors))

    def _validate_stage_conditions(self, project: Path, stage: str) -> None:
        condition = self.stages[stage].get("required_status")
        if not condition:
            return
        path = self._project_artifact(project, condition["artifact"])
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise PipelineError(f"cannot read stage condition artifact {condition['artifact']}: {exc}") from exc
        actual = payload.get(condition["field"])
        if actual != condition["equals"]:
            raise PipelineError(
                f"{stage} blocked: {condition['artifact']}.{condition['field']} "
                f"is {actual!r}, expected {condition['equals']!r}"
            )

    def complete(self, project: Path, stage: str) -> dict[str, Any]:
        if stage not in self.stages:
            raise PipelineError(f"unknown stage: {stage}")
        with self._project_lock(project):
            data = self.load(project)
            entry = data["stages"][stage]
            if entry["status"] != "running":
                raise PipelineError(f"cannot complete {stage}: stage must be running, not {entry['status']}")
            input_hash = self._check_dependencies(project, stage, data)
            if entry.get("input_hash") != input_hash:
                raise PipelineError(f"{stage} blocked: inputs changed while the stage was running")
            missing = self.validate(project, stage)
            if missing:
                raise PipelineError(f"missing required artifacts: {', '.join(missing)}")
            self._validate_contracts(project, stage)
            self._validate_stage_conditions(project, stage)
            entry.update({
                "status": "completed",
                "output_hash": self.output_hash(project, stage),
                "input_hash": input_hash,
                "completed_at": self._now(),
                "error": None,
            })
            self.save(project, data)
            return entry.copy()

    def approve(self, project: Path, stage: str, reviewer: str = "human") -> dict[str, Any]:
        if stage not in self.stages:
            raise PipelineError(f"unknown stage: {stage}")
        spec = self.stages[stage]
        if not spec.get("approval", False):
            raise PipelineError(f"{stage} does not have an approval gate")
        with self._project_lock(project):
            data = self.load(project)
            entry = data["stages"][stage]
            if entry["status"] != "completed":
                raise PipelineError(f"cannot approve {stage}: stage must be completed, not {entry['status']}")
            input_hash = self._check_dependencies(project, stage, data)
            if input_hash != entry.get("input_hash"):
                raise PipelineError(f"cannot approve {stage}: upstream inputs changed after completion; rerun the stage")
            missing = self.validate(project, stage)
            if missing:
                raise PipelineError(f"missing required artifacts: {', '.join(missing)}")
            current_hash = self.output_hash(project, stage)
            if current_hash != entry.get("output_hash"):
                raise PipelineError(f"cannot approve {stage}: artifacts changed after completion; rerun the stage")
            approval_artifact = spec.get("approval_artifact")
            if approval_artifact:
                path = self._project_artifact(project, approval_artifact)
                try:
                    result = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError) as exc:
                    raise PipelineError(f"invalid approval artifact {approval_artifact}: {exc}") from exc
                if result.get(spec.get("approval_field", "approved")) is not True:
                    raise PipelineError(f"{stage} approval refused: {approval_artifact} is not explicitly approved")
                blocking = result.get(spec.get("blocking_field", "blocking"))
                if blocking:
                    raise PipelineError(f"{stage} approval refused: blocking issues remain in {approval_artifact}")
            entry.update({
                "status": "approved",
                "approved_at": self._now(),
                "approved_by": reviewer,
            })
            self.save(project, data)
            return entry.copy()

    def fail(self, project: Path, stage: str, error: str) -> dict[str, Any]:
        if stage not in self.stages:
            raise PipelineError(f"unknown stage: {stage}")
        with self._project_lock(project):
            data = self.load(project)
            entry = data["stages"][stage]
            if entry["status"] != "running":
                raise PipelineError(f"cannot fail {stage}: stage is not running")
            entry.update({"status": "failed", "failed_at": self._now(), "error": str(error)[:1000]})
            self.save(project, data)
            return entry.copy()

    def invalidate(self, project: Path, changed: str) -> list[str]:
        if changed not in self.stages:
            raise PipelineError(f"unknown stage: {changed}")
        affected = {changed}
        frontier = [changed]
        while frontier:
            current = frontier.pop()
            for name, spec in self.stages.items():
                if current in spec.get("depends_on", []) and name not in affected:
                    affected.add(name)
                    frontier.append(name)
        with self._project_lock(project):
            data = self.load(project)
            for name in affected:
                data["stages"][name] = {
                    "status": "stale",
                    "attempts": data["stages"][name].get("attempts", 0),
                    "message": f"upstream artifact changed: {changed}",
                }
            self.save(project, data)
        return [name for name in self.stages if name in affected]

    def status(self, project: Path) -> dict[str, str]:
        return {name: entry["status"] for name, entry in self.load(project)["stages"].items()}

    def manifest(self, project: Path) -> dict[str, Any]:
        return self.load(project)
