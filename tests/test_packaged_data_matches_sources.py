"""Data packaged into the wheel under ``src/edumotion/data`` is a hand-made copy.

It mirrors files that live at the repository root: ``config/``, ``schemas/``, ``styles/*/tokens.json``
and the sample lesson ``examples/MATH-G4-001`` (shipped as the demo). Nothing copies them
automatically, so they drift silently: an installed EduMotion then validates with stale schemas
or initialises a project from a stale demo. A change to a source must be mirrored in the same
commit; these tests make a forgotten copy fail.
"""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGED = ROOT / "src/edumotion/data"
SAMPLE_LESSON = ROOT / "examples/MATH-G4-001"


def _packaged_path(group: str, source: Path) -> Path:
    if group == "styles":
        return PACKAGED / "styles" / source.parent.name / source.name
    if group == "demo":
        return PACKAGED / "demo" / source.name
    return PACKAGED / group / source.name


def _cases() -> list[tuple[Path, Path]]:
    sources = {
        "config": sorted(path for path in (ROOT / "config").iterdir() if path.is_file()),
        "schemas": sorted(path for path in (ROOT / "schemas").iterdir() if path.is_file()),
        "styles": sorted((ROOT / "styles").glob("*/tokens.json")),
        "demo": sorted(path for path in SAMPLE_LESSON.iterdir() if path.is_file()),
    }
    return [
        (source, _packaged_path(group, source))
        for group, group_sources in sources.items()
        for source in group_sources
    ]


@pytest.mark.parametrize(
    "source,packaged",
    [pytest.param(source, packaged, id=f"{source.relative_to(ROOT).as_posix()}") for source, packaged in _cases()],
)
def test_packaged_copy_matches_its_source(source: Path, packaged: Path):
    assert packaged.is_file(), "the wheel would not ship it"
    # Line endings differ between checkouts; the content must not.
    assert packaged.read_bytes().replace(b"\r\n", b"\n") == source.read_bytes().replace(b"\r\n", b"\n")


def test_packaged_data_has_no_file_without_a_source():
    expected = {packaged.relative_to(PACKAGED).as_posix() for _, packaged in _cases()}
    actual = {
        path.relative_to(PACKAGED).as_posix()
        for path in PACKAGED.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }
    assert actual == expected
