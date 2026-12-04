import ast
import json
import operator
from pathlib import Path
from jsonschema import Draft202012Validator

def validate_json(path: Path, schema_path: Path):
    data, schema = json.loads(path.read_text(encoding="utf-8")), json.loads(schema_path.read_text(encoding="utf-8"))
    errors = sorted(Draft202012Validator(schema).iter_errors(data), key=lambda e: list(e.path))
    return [f"{'.'.join(map(str,e.path)) or '$'}: {e.message}" for e in errors]

def validate_math(expression: str, expected):
    ops = {ast.Add:operator.add, ast.Sub:operator.sub, ast.Mult:operator.mul, ast.Div:operator.truediv}
    def ev(node):
        if isinstance(node, ast.Expression): return ev(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int,float): return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in ops: return ops[type(node.op)](ev(node.left),ev(node.right))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op,(ast.UAdd,ast.USub)):
            v=ev(node.operand); return v if isinstance(node.op,ast.UAdd) else -v
        raise ValueError("unsupported expression")
    try: return ev(ast.parse(expression,mode="eval")) == expected
    except (ValueError,SyntaxError,ZeroDivisionError): return False
