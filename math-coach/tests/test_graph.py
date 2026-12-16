import json
import os
from graphlib import CycleError
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mathcoach import taxonomy
from mathcoach.api import create_app
from mathcoach.graph import Graph, Probes
from mathcoach.store import Conflict, Store


@pytest.fixture
def probes(tmp_path):
    s = Store(tmp_path / "local.sqlite3")
    s.create_student("同学", "高二", "")
    return Probes(s, Graph())


def test_traceback_and_return(probes):
    root = "derivative.extreme"
    first = probes.begin(1, root)
    assert first == probes.begin(1, root)
    assert not {"answer", "explanation", "verify"}.intersection(first["question"])
    wrong = probes.submit(first["id"], "0")
    assert wrong["next"]["id"] == "derivative.sign"
    assert probes.submit(first["id"], "0") == wrong
    with pytest.raises(Conflict):
        probes.submit(first["id"], "18")
    parent = probes.begin(1, root)
    assert parent["topic"]["id"] == "derivative.sign"
    assert probes.submit(parent["id"], "-1")["next"]["id"] == root
    second = probes.begin(1, root)
    assert second["question"] != first["question"]
    assert probes.submit(second["id"], "-16")["next"] is None
    assert probes.begin(1, root)["status"] == "verified"
    assert len(probes.history(1)) == 3


def test_reuse_recent_evidence_ignore_soft_edges(probes):
    p = probes.begin(1, "derivative.sign")
    probes.submit(p["id"], "-1")
    r = probes.begin(1, "derivative.extreme")
    result = probes.submit(r["id"], "-1")
    assert result["route"] == ["derivative.extreme"]
    assert "quadratic.range" not in {
        x["id"] for x in probes.g.nearby("derivative.extreme")
    }


def test_multiple_prerequisites(probes):
    root = "circle.chord"
    q = probes.begin(1, root)
    assert probes.submit(q["id"], "100")["next"]["id"] == "circle.distance"
    assert probes.g.detail(root)["questions"] == 2
    assert len(probes.g.nearby(root)) == 2


def test_cycle_and_dangling_rejected():
    dep = {"prerequisiteId": "a", "topicId": "b", "strength": "hard"}
    with pytest.raises(ValueError):
        taxonomy.validate({"a": {}}, [dep], {})
    with pytest.raises(CycleError):
        taxonomy.validate(
            {"a": {}, "b": {}},
            [dep, {**dep, "prerequisiteId": "b", "topicId": "a"}],
            {},
        )
    with pytest.raises(ValueError):
        taxonomy.validate({"a": {}, "b": {}}, [dep, dep], {})
    with pytest.raises(ValueError):
        taxonomy.keyed([{"id": "a"}, {"id": "a"}])


def test_synthetic_external_import(tmp_path):
    data = taxonomy.adapt(
        [
            {
                "id": "cnm_test",
                "name": "测试点",
                "grade": 10,
                "domain": "函数",
                "chapter": "试验",
            },
            {"id": "other"},
        ],
        [],
        [
            {
                "id": "cnm_test_q1",
                "topicId": "cnm_test",
                "prompt": "五加四等于几？",
                "type": "choice",
                "choices": [{"key": "A", "text": "9"}, {"key": "B", "text": "11"}],
                "answer": "A",
                "explanation": "5+4=9",
                "verify": "DISCARD",
            },
            {
                "id": "cnm_test_q2",
                "topicId": "cnm_test",
                "prompt": "写出两种解法。",
                "type": "self",
                "answer": "",
                "explanation": "略",
            },
        ],
    )
    path = tmp_path / "ext.json"
    path.write_text(json.dumps(data))
    assert "DISCARD" not in path.read_text() and "other" not in data["nodes"]
    with TestClient(create_app(tmp_path / "class.db", path)) as client:
        client.post("/api/students", json={"name": "同学"})
        begin = "/api/students/1/probes/cnm_test"
        assert client.post(begin).json()["status"] == "needs_review"
        q1, q2 = client.get("/api/teacher/topics/cnm_test/questions").json()
        assert not q2["eligible"]
        url = "/api/teacher/questions/cnm_test_q1/approve"
        approve = {"digest": q1["digest"], "answer": "A", "confirmed": True}
        for change in ({"digest": "wrong"}, {"answer": "B"}, {"confirmed": False}):
            assert client.post(url, json={**approve, **change}).status_code == 409
        assert client.post(url, json=approve).status_code == 200
        view = client.post(begin).json()
        assert "answer" not in view["question"]
        assert client.post(
            f"/api/probes/{view['id']}/submit", json={"answer": "a"}
        ).json()["correct"]


@pytest.mark.skipif(
    not os.getenv("TAXONOMY_CHECKOUT"), reason="可选集成测试需要外部仓库"
)
def test_pinned_snapshot(tmp_path):
    data = taxonomy.snapshot(Path(os.environ["TAXONOMY_CHECKOUT"]))
    assert taxonomy.stats(data) == {
        "topics": 883,
        "high_school": 271,
        "edges": {"hard": 1241, "soft": 243},
        "questions": 3700,
        "reviewable": 3524,
    }
    path = tmp_path / "external.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    graph = Graph(path)
    assert len(graph.search("", scope="high", limit=1000)) == 271
    assert {q["topicId"] for q in data["questions"].values()} == set(data["nodes"])
    assert len(graph.nodes) == 909
    assert graph.detail("cnm_h227")["track"] == "derivative"
    assert "cnm_h226" in {x["id"] for x in graph.nearby("cnm_h227")}
    assert "cnm_h034" not in {x["id"] for x in graph.nearby("cnm_h227", 1)}
    store = Store(tmp_path / "local.sqlite3")
    store.create_student("测试", "高二", "")
    flow = Probes(store, graph)
    tid = "cnm_h227"
    assert flow.begin(1, tid)["status"] == "needs_review"
    # Fixture-only approval for an independently recomputed quadratic maximum.
    q = flow.reviews(tid)[0]
    expected = str(max(x * x - 2 * x for x in (0, 1, 3)))
    flow.approve(q["id"], q["digest"], expected, True)
    p = flow.begin(1, tid)
    assert flow.submit(p["id"], "0")["next"]["id"] == "cnm_h226"
    assert flow.begin(1, tid)["status"] == "needs_review"


def test_resume_after_redirect(probes):
    root = "vector.length"
    q = probes.begin(1, root)
    probes.submit(q["id"], "100")
    next_task = probes.resume(1)
    assert next_task["root"] == root and next_task["name"] == "配方与顶点"
    assert probes.begin(1, root)["topic"]["id"] == "quadratic.square"


def test_edumotion_export(tmp_path):
    import jsonschema

    graph = Graph()
    schema = Path(__file__).resolve().parents[2] / "schemas/task.schema.json"
    if os.getenv("EDUMOTION_TASK_SCHEMA"):
        schema = Path(os.environ["EDUMOTION_TASK_SCHEMA"])
    with TestClient(create_app(tmp_path / "local.db", "")) as client:
        for tid in graph.nodes:
            r = client.get(f"/api/topics/{tid}/edumotion?grade=12")
            assert "attachment" in r.headers["content-disposition"]
            task = r.json()
            assert (
                task["grade"] == 12
                and task["knowledge_point"] == graph.node(tid)["name"]
            )
            assert not {"student_id", "answer", "reasoning", "name"}.intersection(task)
            if schema.exists():
                jsonschema.validate(
                    task, json.loads(schema.read_text(encoding="utf-8"))
                )
        assert (
            client.get("/api/topics/derivative.sign/edumotion?grade=13").status_code
            == 422
        )
