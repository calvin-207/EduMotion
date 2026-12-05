#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path

from edumotion.fonts import ensure_marker_fonts

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="Download the OFL fonts for the Marker on Paper style.")
    parser.add_argument("--output", type=Path, default=ROOT / "fonts")
    args = parser.parse_args()
    for name, path in ensure_marker_fonts(args.output).items():
        print(f"{name}: {path} ({path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
