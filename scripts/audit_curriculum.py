#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path

from edumotion.curriculum_audit import audit_course

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit EduMotion curriculum package completeness.")
    parser.add_argument("--root", type=Path, default=ROOT, help="EduMotion repository root.")
    parser.add_argument("--index", type=Path, default=None, help="Optional course index JSON.")
    parser.add_argument("--json-out", type=Path, default=None, help="Optional JSON report output.")
    args = parser.parse_args()
    report = audit_course(args.root, args.index)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if report["errors"]:
        for error in report["errors"][:100]:
            print("AUDIT_ERROR " + json.dumps(error, ensure_ascii=False))
    print(json.dumps({
        "status": report["status"],
        "lesson_count": report["lesson_count"],
        "structurally_valid": report["structurally_valid"],
        "pending_human_review": report["pending_human_review"],
        "error_count": len(report["errors"]),
    }, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "passed_with_human_review_pending" else 1


if __name__ == "__main__":
    raise SystemExit(main())
