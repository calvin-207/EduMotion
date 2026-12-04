from __future__ import annotations

import ast
import json
import math
import operator
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, SchemaError


def validate_json(path: Path, schema_path: Path) -> list[str]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        schema = json.loads(Path(schema_path).read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
    except (OSError, json.JSONDecodeError, SchemaError) as exc:
        return [f"cannot load JSON or schema: {exc}"]
    errors = sorted(
        Draft202012Validator(schema).iter_errors(data),
        key=lambda error: (list(map(str, error.path)), error.message),
    )
    return [
        f"{'.'.join(map(str, error.path)) or '$'}: {error.message}"
        for error in errors
    ]


def validate_alignment_payload(payload: dict[str, Any]) -> list[str]:
    alignment = payload.get("alignment", payload)
    if not isinstance(alignment, dict):
        return ["alignment must be an object"]
    required = ("characters", "character_start_times_seconds", "character_end_times_seconds")
    missing = [key for key in required if key not in alignment]
    if missing:
        return [f"alignment missing fields: {', '.join(missing)}"]
    characters = alignment["characters"]
    starts = alignment["character_start_times_seconds"]
    ends = alignment["character_end_times_seconds"]
    if not all(isinstance(value, list) for value in (characters, starts, ends)):
        return ["alignment characters and timestamp fields must be arrays"]
    if not (len(characters) == len(starts) == len(ends)):
        return ["alignment character and timestamp arrays must have equal lengths"]
    if not characters:
        return ["alignment must contain at least one character"]
    previous_start = -1.0
    previous_end = -1.0
    for index, (character, start, end) in enumerate(zip(characters, starts, ends, strict=True)):
        if not isinstance(character, str):
            return [f"alignment.characters[{index}] must be a string"]
        if isinstance(start, bool) or isinstance(end, bool):
            return [f"alignment timestamp at index {index} must be numeric"]
        if not isinstance(start, (int, float)) or not isinstance(end, (int, float)):
            return [f"alignment timestamp at index {index} must be numeric"]
        if not math.isfinite(start) or not math.isfinite(end):
            return [f"alignment timestamp at index {index} must be finite"]
        if start < 0 or end < start:
            return [f"alignment timestamp at index {index} has an invalid interval"]
        if start < previous_start or end < previous_end:
            return [f"alignment timestamps are not monotonic at index {index}"]
        previous_start, previous_end = float(start), float(end)
    duration = payload.get("audio_duration_seconds")
    if duration is not None:
        if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration <= 0:
            return ["audio_duration_seconds must be a positive finite number"]
        if previous_end > duration + 0.25:
            return ["alignment extends beyond the audio duration"]
    return []


def validate_math(expression: str, expected: int | float) -> bool:
    if not isinstance(expression, str) or len(expression) > 256:
        return False
    operations = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
    }

    def evaluate(node: ast.AST) -> int | float:
        if isinstance(node, ast.Expression):
            return evaluate(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            if isinstance(node.value, float) and not math.isfinite(node.value):
                raise ValueError("non-finite number")
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in operations:
            result = operations[type(node.op)](evaluate(node.left), evaluate(node.right))
            if isinstance(result, float) and not math.isfinite(result):
                raise ValueError("non-finite result")
            if abs(result) > 10**15:
                raise ValueError("result exceeds safety limit")
            return result
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = evaluate(node.operand)
            return value if isinstance(node.op, ast.UAdd) else -value
        raise ValueError("unsupported expression")

    try:
        tree = ast.parse(expression, mode="eval")
        if sum(1 for _ in ast.walk(tree)) > 64:
            return False
        actual = evaluate(tree)
        return actual == expected
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError, TypeError):
        return False
