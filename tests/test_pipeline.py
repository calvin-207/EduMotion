from pathlib import Path
import pytest
from edumotion.pipeline import Pipeline, PipelineError
ROOT=Path(__file__).resolve().parents[1]
def test_status_initializes_all_stages(tmp_path):
    p=Pipeline(ROOT/"config/pipeline.yaml")
    assert p.status(tmp_path)["research"]=="pending"
def test_invalidation_is_transitive(tmp_path):
    p=Pipeline(ROOT/"config/pipeline.yaml")
    result=p.invalidate(tmp_path,"script")
    assert result==["review","final_script","storyboard","voice","alignment","timeline","animation","render","inspection","delivery"]
    assert p.status(tmp_path)["voice"]=="stale"
def test_missing_artifact_blocks_completion(tmp_path):
    p=Pipeline(ROOT/"config/pipeline.yaml")
    with pytest.raises(PipelineError,match="missing"): p.complete(tmp_path,"research")
def test_safe_math():
    from edumotion.validators import validate_math
    assert validate_math("10000 * 10000",100000000)
    assert not validate_math("__import__('os').system('x')",0)
    assert not validate_math("1 / 0",0)
def test_cycle_rejected(tmp_path):
    f=tmp_path/"p.yml"
    f.write_text("stages:\n  a: {depends_on: [b]}\n  b: {depends_on: [a]}\n")
    with pytest.raises(PipelineError,match="cycle"): Pipeline(f)
