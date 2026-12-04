from pathlib import Path
from zipfile import ZipFile

import pytest


def test_built_wheel_contains_runtime_resources():
    wheels = sorted(Path("dist").glob("edumotion-*.whl"))
    if not wheels:
        pytest.skip("wheel is built by the CI workflow before this test")
    with ZipFile(wheels[-1]) as archive:
        names = set(archive.namelist())
    required = {
        "edumotion/data/config/pipeline.yaml",
        "edumotion/data/schemas/task.schema.json",
        "edumotion/data/schemas/alignment.schema.json",
        "edumotion/data/demo/01_任务.json",
        "edumotion/data/demo/05_改稿.html",
        "edumotion/data/styles/math-lab-v1/tokens.json",
    }
    assert required <= names
