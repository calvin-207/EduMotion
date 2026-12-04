from __future__ import annotations
import hashlib
import json
from pathlib import Path
import yaml

class PipelineError(ValueError):
    pass

class Pipeline:
    def __init__(self, config: Path):
        raw = yaml.safe_load(config.read_text(encoding="utf-8"))
        self.stages = raw["stages"]
        self._check_graph()

    def _check_graph(self):
        for name, spec in self.stages.items():
            unknown = set(spec.get("depends_on", [])) - self.stages.keys()
            if unknown:
                raise PipelineError(f"{name}: unknown dependencies {sorted(unknown)}")
        visiting, visited = set(), set()
        def visit(name):
            if name in visiting:
                raise PipelineError(f"dependency cycle at {name}")
            if name in visited:
                return
            visiting.add(name)
            for dep in self.stages[name].get("depends_on", []):
                visit(dep)
            visiting.remove(name)
            visited.add(name)
        for name in self.stages:
            visit(name)

    def load(self, project: Path):
        path = project / "manifest.json"
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {
            "project_id": project.name, "version": 1, "stages": {}}
        for name in self.stages:
            data["stages"].setdefault(name, {"status": "pending"})
        return data

    def save(self, project: Path, data):
        project.mkdir(parents=True, exist_ok=True)
        (project / "manifest.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def validate(self, project: Path, stage: str):
        if stage not in self.stages:
            raise PipelineError(f"unknown stage: {stage}")
        return [p for p in self.stages[stage].get("required", []) if not (project / p).exists()]

    def complete(self, project: Path, stage: str):
        missing = self.validate(project, stage)
        if missing:
            raise PipelineError(f"missing required artifacts: {', '.join(missing)}")
        data = self.load(project)
        data["stages"][stage] = {"status": "completed", "output_hash": self.output_hash(project, stage)}
        self.save(project, data)

    def approve(self, project: Path, stage: str):
        missing = self.validate(project, stage)
        if missing:
            raise PipelineError(f"missing required artifacts: {', '.join(missing)}")
        data = self.load(project)
        data["stages"][stage] = {"status": "approved", "message": "human approval recorded"}
        self.save(project, data)

    def output_hash(self, project: Path, stage: str):
        digest = hashlib.sha256()
        for rel in self.stages[stage].get("required", []):
            path = project / rel
            paths = sorted(path.rglob("*")) if path.is_dir() else [path]
            for item in paths:
                if item.is_file():
                    digest.update(item.relative_to(project).as_posix().encode())
                    digest.update(item.read_bytes())
        return digest.hexdigest()

    def invalidate(self, project: Path, changed: str):
        if changed not in self.stages:
            raise PipelineError(f"unknown stage: {changed}")
        affected, frontier = set(), [changed]
        while frontier:
            current = frontier.pop()
            for name, spec in self.stages.items():
                if current in spec.get("depends_on", []) and name not in affected:
                    affected.add(name)
                    frontier.append(name)
        data = self.load(project)
        for name in affected:
            data["stages"][name] = {"status": "stale", "message": f"upstream changed: {changed}"}
        self.save(project, data)
        return [name for name in self.stages if name in affected]

    def status(self, project: Path):
        return {k: v["status"] for k, v in self.load(project)["stages"].items()}
