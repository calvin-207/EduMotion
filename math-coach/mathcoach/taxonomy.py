"""Optional local-only adapter for a content-pinned cn-math-taxonomy snapshot."""

import argparse
import hashlib
import json
from collections import Counter
from graphlib import TopologicalSorter
from pathlib import Path
from tempfile import NamedTemporaryFile

from .engine import normalize

REPOSITORY = "https://github.com/xiaoyang111222/cn-math-taxonomy"
REVISION = "57dfbb9c903aeee37d27aefb5b25e3044a7d52d2"
BLOBS = {
    "topics.json": "bf7e2b6adb3ecbb2626ddb934aaf9007e9ce060c",
    "dependencies.json": "b193d90b0c94bd39d8b86334cea051d2f5762d17",
    "questions/math.json": "7658890809ae94fe3c474bf71eb5a3d28cf3dc66",
}
CREDIT = {
    "author": "xiaoyang111222",
    "title": "cn-math-taxonomy",
    "url": f"{REPOSITORY}/tree/{REVISION}",
    "license": "CC BY-NC 4.0",
    "license_url": "https://creativecommons.org/licenses/by-nc/4.0/",
    "changes": "仅选数学，重建索引，规范字段与题型，去掉执行表达式。先修与答案待教师核对。",
}


def validate(nodes, edges, questions):
    seen = set()
    graph = TopologicalSorter()
    for edge in edges:
        a, b = edge["prerequisiteId"], edge["topicId"]
        if a not in nodes or b not in nodes or (a, b) in seen or a == b:
            raise ValueError(f"无效先修关系 {a} → {b}")
        if edge["strength"] not in {"hard", "soft"}:
            raise ValueError("无效先修强度")
        seen.add((a, b))
        graph.add(b, a)
    graph.prepare()
    for q in questions.values():
        if q["topicId"] not in nodes or not q["prompt"].strip():
            raise ValueError("题目缺少有效知识点或题面")


def keyed(items):
    result = {}
    for item in items:
        key = item["id"]
        if not key or key in result:
            raise ValueError("缺失或重复的 ID")
        result[key] = item
    return result


def question(raw):
    keys = (
        "id",
        "topicId",
        "difficulty",
        "type",
        "prompt",
        "answer",
        "choices",
        "explanation",
    )
    q = {k: raw[k] for k in keys if k in raw}
    if q["type"] == "numeric":
        eligible = (
            raw.get("single_value") is True and normalize(q["answer"]) is not None
        )
    elif q["type"] == "choice":
        options = [c["key"] for c in q["choices"]]
        eligible = len(set(options)) == len(options) and q["answer"] in options
    else:
        eligible = False
    q["eligible"] = eligible and bool(q.get("explanation", "").strip())
    return q


def adapt(topics, dependencies, questions):
    # This snapshot has no subject key on many math entries.
    keys = (
        "id",
        "name",
        "domain",
        "grade",
        "chapter",
        "description",
        "mastery_criteria",
        "standards",
    )
    nodes = keyed(
        {k: x[k] for k in keys if k in x} for x in topics if x["id"].startswith("cnm_")
    )
    edges = [
        {k: e[k] for k in ("topicId", "prerequisiteId", "strength")}
        for e in dependencies
        if e["topicId"] in nodes or e["prerequisiteId"] in nodes
    ]
    items = keyed(question(x) for x in questions)
    validate(nodes, edges, items)
    return {"source": CREDIT, "nodes": nodes, "edges": edges, "questions": items}


def snapshot(root):
    files = []
    for name, expected in BLOBS.items():
        raw = (root / "data" / name).read_bytes().replace(b"\r\n", b"\n")
        actual = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        if actual != expected:
            raise ValueError(f"{name} 与指定版本不符。请检出 {REVISION}。")
        files.append(json.loads(raw))
    return adapt(*files)


def stats(data):
    return {
        "topics": len(data["nodes"]),
        "high_school": sum(t["grade"] >= 10 for t in data["nodes"].values()),
        "edges": dict(Counter(e["strength"] for e in data["edges"])),
        "questions": len(data["questions"]),
        "reviewable": sum(q["eligible"] for q in data["questions"].values()),
    }


def main():
    parser = argparse.ArgumentParser(
        description="导入已获准使用的数学数据，在本机建立隔离索引"
    )
    parser.add_argument("root", type=Path, help="上游仓库根目录")
    parser.add_argument("--output", type=Path, default=Path(".local/taxonomy.json"))
    args = parser.parse_args()
    data = snapshot(args.root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        "w", encoding="utf-8", dir=args.output.parent, delete=False
    ) as temp:
        json.dump(data, temp, ensure_ascii=False)
    Path(temp.name).replace(args.output)
    print(CREDIT["url"], CREDIT["license"])
    print(stats(data))
    print("设置 MATHCOACH_TAXONOMY 环境变量指向", args.output, "后重启服务。")


if __name__ == "__main__":
    main()
