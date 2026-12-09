from pathlib import Path, PurePosixPath
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGED = ROOT / "src/edumotion/data"


def _newest_wheel() -> Path | None:
    wheels = sorted(Path("dist").glob("edumotion-*.whl"), key=lambda path: path.stat().st_mtime)
    return wheels[-1] if wheels else None


def test_built_wheel_contains_runtime_resources():
    wheel = _newest_wheel()
    if wheel is None:
        pytest.skip("wheel is built by the CI workflow before this test")
    with ZipFile(wheel) as archive:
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


def test_built_wheel_ships_packaged_data_identical_to_sources():
    """Presence is not enough. setuptools only recopies a data file into build/lib when the
    source is newer, so a wheel rebuilt after a source was overwritten with an older-dated
    file can ship stale content while every other test passes. Delete build/lib and rebuild."""
    wheel = _newest_wheel()
    if wheel is None:
        pytest.skip("wheel is built by the CI workflow before this test")
    from test_packaged_data_matches_sources import _cases  # the same source-to-package mapping

    def normalize(data: bytes) -> bytes:
        return data.replace(b"\r\n", b"\n")

    with ZipFile(wheel) as archive:
        for source, packaged in _cases():
            member = (PurePosixPath("edumotion/data") / packaged.relative_to(PACKAGED)).as_posix()
            assert member in archive.namelist(), f"{wheel.name} does not ship {member}"
            assert normalize(archive.read(member)) == normalize(source.read_bytes()), (
                f"{wheel.name} ships a stale {member}; delete build/lib and rebuild the wheel"
            )
