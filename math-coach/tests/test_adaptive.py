import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from fractions import Fraction

import pytest
from fastapi.testclient import TestClient

from mathcoach import engine, llm
from mathcoach.api import create_app
from mathcoach.graph import Graph
from mathcoach.store import Conflict, Store


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "test.sqlite3")
    s.create_student("同学甲", "高二", "独立应用")
    return s


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.delenv("MATHCOACH_API_KEY", raising=False)
    app = create_app(tmp_path / "test.db", "")
    with TestClient(app) as c:
        assert c.post("/api/students", json={"name": "同学甲"}).status_code == 201
        yield c


@pytest.mark.parametrize(
    "raw,expected",
    [
        (" 2 / 4 ", Fraction(1, 2)),
        ("−3.50", Fraction(-7, 2)),
        ("1/0", None),
        ("1 2", None),
        ("NaN", None),
        ("3**2", None),
        ("2/−3", Fraction(-2, 3)),
    ],
)
def test_exact_numbers(raw, expected):
    assert engine.normalize(raw) == expected


def test_bank():
    from mathcoach.data.build_bank import bank

    assert bank == engine.BANK and len(engine.PROBLEMS) == len(bank) == 96
    assert len({p["stem"] for p in bank}) == len(bank)
    for q in bank:
        assert q["hints"] and q["solution"] and q["target"] in engine.TRACKS
        assert engine.grade(q, q["answer"][0], q["check"][0], 0)["independent"]
        assert not (
            set(engine.public_problem(q)) & {"answer", "check", "hints", "solution"}
        )
    g = Graph()
    assert len(g.nodes) == 26 and len(g.items) == 52
    for q in g.items.values():
        assert engine.normalize(q["answer"]) is not None


def test_offline_no_invented_evidence(client):
    r = client.post(
        "/api/students/1/diagnoses", json={"problem": "已知导数，判定函数单调性。"}
    ).json()
    assert r["first_error"] == "未确认" and r["probes"]
    assert all(f["confidence"] == "hypothesis" for f in r["findings"])
    assert (
        client.post("/api/students/1/drafts", json={"target": "trig"}).status_code
        == 503
    )
    assert (
        client.post("/api/students/2/diagnoses", json={"problem": "test"}).status_code
        == 404
    )
    assert client.post("/api/students", json={"name": "  "}).status_code == 422
    assert client.get("/").status_code == 200


def test_example_not_applied_to_a_different_student():
    problem = "已知 f(x)=x³−3x，在区间 [0, 2] 上求最小值。"
    report = engine.offline_diagnosis(problem, "我的结果是 -2")
    assert report["first_error"] == "未确认"
    assert report["findings"][0]["evidence"] == ""


def test_hint_and_duplicate(store):
    plan = store.create_plan(1, "quadratic")
    assert store.create_plan(1, "quadratic") == plan
    first = store.next_problem(plan["id"])
    assert first == store.next_problem(plan["id"])
    aid = first["assignment_id"]
    assert not first["hints"]
    assert store.hint(aid)["hint_level"] == 1
    args = (aid, "3", "2", "")
    res = store.submit(*args)
    assert res["grade"]["result"] == "assisted_pass"
    assert res["decision"]["stage"] == "diagnostic"
    assert store.submit(*args)["replayed"]
    with pytest.raises(Conflict):
        store.submit(aid, "0", "2", "")
    with pytest.raises(Conflict):
        store.hint(aid)
    assert store.profile(1)["plans"][0]["summary"]["attempts"] == 1
    assert store.next_problem(plan["id"])["assignment_id"] != aid


def test_concurrent_requests(store):
    plan = store.create_plan(1, "quadratic")
    with ThreadPoolExecutor(max_workers=4) as pool:
        tasks = list(pool.map(lambda _: store.next_problem(plan["id"]), range(6)))
        assert len({p["assignment_id"] for p in tasks}) == 1
        answers = list(
            pool.map(
                lambda _: store.submit(tasks[0]["assignment_id"], "3", "2", ""),
                range(6),
            )
        )
        assert sum(not a["replayed"] for a in answers) == 1


def test_wrong_checkpoint_and_exhaustion(client):
    pid = client.post("/api/students/1/plans", json={"target": "quadratic"}).json()[
        "id"
    ]
    for i in range(3):
        q = client.post(f"/api/plans/{pid}/next").json()
        url = f"/api/assignments/{q['assignment_id']}/submit"
        assert (
            client.post(url, json={"answer": "1/0", "checkpoint": "2"}).status_code
            == 409
        )
        r = client.post(url, json={"answer": "3", "checkpoint": "999"}).json()
        assert r["grade"]["result"] == "retry" and r["decision"]["stage"] == "repair"
        assert r["suggested_probe"]["id"] == "quadratic.square"
        if not i:
            assert r["grade"]["answer_correct"]
    assert client.post(f"/api/plans/{pid}/next").json()["status"] == "paused"


@pytest.mark.parametrize("target", list(engine.TRACKS))
def test_all_tracks_two_delayed_reviews(store, target):
    pid = store.create_plan(1, target)["id"]
    now = engine.utcnow()
    used = set()
    for stage in [
        "diagnostic",
        "independent",
        "connection",
        "transfer",
        "review",
        "review",
    ]:
        r = store.next_problem(pid, now)
        p = engine.PROBLEMS[r["problem"]["id"]]
        assert p["id"] not in used and p["stage"] == stage
        used.add(p["id"])
        result = store.submit(
            r["assignment_id"], p["answer"][0], p["check"][0], "", now
        )
        if result["decision"]["status"] == "waiting":
            delay = 1 if stage == "transfer" else 7
            assert (
                store.next_problem(pid, now + timedelta(days=delay, seconds=-1))[
                    "status"
                ]
                == "waiting"
            )
            now += timedelta(days=delay)
    assert store.next_problem(pid, now)["status"] == "complete"
    reopened = Store(store.path)
    assert reopened.profile(1)["plans"][0]["summary"]["independent"] == 6


def test_priority():
    base = {"target": "quadratic", "id": 1, "status": "active"}
    failed = {
        "target": "circle",
        "id": 2,
        "status": "active",
        "history": [{"result": "retry"}],
    }
    due = {
        "target": "trig",
        "id": 3,
        "status": "waiting",
        "due_at": engine.stamp(engine.utcnow()),
    }
    assert engine.prioritize([base, failed]) == failed
    assert engine.prioritize([base, failed, due]) == due
    assert engine.prioritize([base, {**failed, "target": "vector"}]) == base


def test_cross_student_diagnosis(client):
    r = client.post("/api/students/1/diagnoses", json={"problem": "条件概率"}).json()
    client.post("/api/students", json={"name": "第二位"})
    assert (
        client.post(
            "/api/students/2/plans",
            json={"target": "probability", "diagnosis_id": r["id"]},
        ).status_code
        == 404
    )
    assert client.get("/api/students/2/diagnoses").json() == []


def test_model_adapter_downgrades_false_quotes(client, monkeypatch):
    monkeypatch.setenv("MATHCOACH_API_KEY", "local-test")
    monkeypatch.setenv("MATHCOACH_MODEL", "test")

    class Reply:
        def raise_for_status(self):
            pass

        def json(self):
            data = {
                "solution": "示例",
                "first_error": "错误推断",
                "teaching": "复习",
                "recommendations": [],
                "findings": [
                    {
                        "kind": "连接",
                        "observation": "例",
                        "evidence": "不存在的引用",
                        "confidence": "observed",
                        "gap": "待核",
                        "repair": "独立作答",
                        "target_id": "unknown",
                    }
                ],
            }
            return {"choices": [{"message": {"content": json.dumps(data)}}]}

    def post(url, **kwargs):
        assert url.endswith("/chat/completions")
        assert "同学甲" not in str(kwargs["json"])
        return Reply()

    monkeypatch.setattr(llm.httpx, "post", post)
    report = client.post(
        "/api/students/1/diagnoses", json={"problem": "求导数", "attempt": "2x"}
    ).json()
    assert report["first_error"].startswith("未确认")
    f = report["findings"][0]
    assert (
        f["confidence"] == "hypothesis" and not f["evidence"] and f["target_id"] is None
    )
    monkeypatch.setattr(Reply, "json", lambda self: {"choices": []})
    assert (
        client.post("/api/students/1/diagnoses", json={"problem": "求导数"}).status_code
        == 503
    )


def test_draft_gate_and_scope(client, monkeypatch):
    sample = llm.Draft(
        stem="x+2=5。求 x 和 2x。",
        target="数与式",
        purpose="运算",
        difficulty="基础",
        hints=["先移项"],
        solution="x=3，2x=6。",
        answer="3",
        checkpoint="代入",
        validation="已代回",
        limitations="短答",
        answer_label="x",
        check_label="2x",
        check_answer="6",
    )
    monkeypatch.setattr(llm, "ask", lambda *args: sample)
    draft = client.post("/api/students/1/drafts", json={"target": "quadratic"}).json()
    url = f"/api/drafts/{draft['id']}/approve"
    args = {"stage": "diagnostic", "answer": "3", "checkpoint": "6", "confirmed": False}
    assert client.post(url, json=args).status_code == 409
    args["confirmed"] = True
    assert client.post(url, json={**args, "answer": "5"}).status_code == 409
    assert client.post(url, json=args).status_code == 200
    assert client.post(url, json=args).status_code == 409
    client.post("/api/students", json={"name": "另一位"})
    for sid in (1, 2):
        pid = client.post(
            f"/api/students/{sid}/plans", json={"target": "quadratic"}
        ).json()["id"]
        q = client.post(f"/api/plans/{pid}/next").json()
        assert (q["problem"]["stem"] == sample.stem) == (sid == 1)
