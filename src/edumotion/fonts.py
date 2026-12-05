from __future__ import annotations

import os
from pathlib import Path
import tempfile
from urllib.error import URLError
from urllib.request import Request, urlopen

FONT_REVISION = "4662aa00aa3cbe69de11428b65ead922c2ab9683"
FONT_SPECS = {
    "cjk": {
        "filename": "LXGWMarkerGothic-Regular.ttf",
        "output_filename": "LXGWMarkerGothic-Regular.woff2",
        "url": f"https://raw.githubusercontent.com/google/fonts/{FONT_REVISION}/ofl/lxgwmarkergothic/LXGWMarkerGothic-Regular.ttf",
        "minimum_bytes": 1_000_000,
    },
    "latin_regular": {
        "filename": "Kalam-Regular.ttf",
        "output_filename": "Kalam-Regular.woff2",
        "url": f"https://raw.githubusercontent.com/google/fonts/{FONT_REVISION}/ofl/kalam/Kalam-Regular.ttf",
        "minimum_bytes": 100_000,
    },
    "latin_bold": {
        "filename": "Kalam-Bold.ttf",
        "output_filename": "Kalam-Bold.woff2",
        "url": f"https://raw.githubusercontent.com/google/fonts/{FONT_REVISION}/ofl/kalam/Kalam-Bold.ttf",
        "minimum_bytes": 100_000,
    },
}


class FontDownloadError(RuntimeError):
    pass


def _valid_ttf(path: Path, minimum_bytes: int) -> bool:
    try:
        with path.open("rb") as handle:
            header = handle.read(4)
        return path.stat().st_size >= minimum_bytes and header == b"\x00\x01\x00\x00"
    except OSError:
        return False


def _valid_woff2(path: Path) -> bool:
    try:
        with path.open("rb") as handle:
            header = handle.read(4)
        return path.stat().st_size > 1024 and header == b"wOF2"
    except OSError:
        return False


def _convert_to_woff2(source: Path, target: Path) -> None:
    try:
        from fontTools.ttLib import TTFont
    except ImportError as exc:
        raise FontDownloadError(
            "WOFF2 conversion requires fonttools and brotli; install the project dependencies again"
        ) from exc
    try:
        font = TTFont(str(source))
        font.flavor = "woff2"
        font.save(str(target))
    except Exception as exc:
        raise FontDownloadError(f"could not convert {source.name} to WOFF2: {exc}") from exc


def ensure_marker_fonts(font_dir: Path) -> dict[str, Path]:
    """Download pinned OFL TTF sources and cache compact WOFF2 fonts for HyperFrames."""
    font_dir = Path(font_dir)
    font_dir.mkdir(parents=True, exist_ok=True)
    result: dict[str, Path] = {}
    for key, spec in FONT_SPECS.items():
        source = font_dir / spec["filename"]
        target = font_dir / spec["output_filename"]
        if not _valid_ttf(source, int(spec["minimum_bytes"])):
            descriptor, temporary_name = tempfile.mkstemp(
                prefix=f".{source.stem}.", suffix=".ttf", dir=font_dir
            )
            os.close(descriptor)
            temporary = Path(temporary_name)
            try:
                request = Request(
                    str(spec["url"]),
                    headers={"User-Agent": "EduMotion/0.2 font bootstrap"},
                )
                try:
                    with urlopen(request, timeout=60) as response:
                        data = response.read()
                except (OSError, URLError) as exc:
                    raise FontDownloadError(
                        f"could not download {spec['filename']}: {exc}"
                    ) from exc
                temporary.write_bytes(data)
                if not _valid_ttf(temporary, int(spec["minimum_bytes"])):
                    raise FontDownloadError(
                        f"downloaded font {spec['filename']} is not a valid TrueType file"
                    )
                os.replace(temporary, source)
            finally:
                temporary.unlink(missing_ok=True)
        if not _valid_woff2(target):
            descriptor, temporary_name = tempfile.mkstemp(
                prefix=f".{target.stem}.", suffix=".woff2", dir=font_dir
            )
            os.close(descriptor)
            temporary = Path(temporary_name)
            try:
                _convert_to_woff2(source, temporary)
                if not _valid_woff2(temporary):
                    raise FontDownloadError(f"converted font {target.name} is not a valid WOFF2 file")
                os.replace(temporary, target)
            finally:
                temporary.unlink(missing_ok=True)
        result[key] = target
    return result
