from pathlib import Path
from edumotion.validators import validate_json
ROOT=Path(__file__).resolve().parents[1]
def test_task_schema():
    assert validate_json(ROOT/"examples/MATH-G4-001/01_任务.json",ROOT/"schemas/task.schema.json")==[]
def test_storyboard_schema():
    assert validate_json(ROOT/"examples/MATH-G4-001/07_分镜.json",ROOT/"schemas/storyboard.schema.json")==[]
