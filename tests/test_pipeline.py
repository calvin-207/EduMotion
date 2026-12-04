import json
from pathlib import Path
import pytest
from edumotion.pipeline import Pipeline, PipelineError
from edumotion.validators import validate_math
ROOT=Path(__file__).resolve().parents[1]
def test_graph_status():
    p=Pipeline(ROOT/"config/pipeline.yaml")
    assert p.status(ROOT/"examples/MATH-G4-001")["research"]=="pending"
def test_transitive_invalidation(tmp_path):
    p=Pipeline(ROOT/"config/pipeline.yaml")
    project=tmp_path
    result=p.invalidate(project,"script")
    assert result==["review","final_script","storyboard","voice","alignment","timeline","animation","render","inspection","delivery"]
    assert p.status(project)["voice"]=="stale"
def test_missing_artifact_blocks_completion(tmp_path):
    p=Pipeline(ROOT/"config/pipeline.yaml")
    with pytest.raises(PipelineError,match="missing"): p.complete(tmp_path,"research")
def test_safe_math():
    assert validate_math("10000 * 10000",100000000)
    assert not validate_math("__import__('os').system('x')",0)
    assert not validate_math("1 / 0",0)
def test_cycle_rejected(tmp_path):
    f=tmp_path/"p.yml"; f.write_text("stages:\n  a: {depends_on: [b]}\n  b: {depends_on: [a]}\n")
    with pytest.raises(PipelineError,match="cycle"): Pipeline(f)
