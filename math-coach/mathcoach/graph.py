"""Evidence-based prerequisite probes, isolated from formal test scores."""

import hashlib
import json
import re
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from . import engine, taxonomy
from .store import Conflict, NotFound

# Crosswalk uses upstream identifiers only; no third-party content is bundled.
LINKS = {
    "quadratic": ["cnm_232", "cnm_235", "cnm_h023", "cnm_h025", "cnm_h034"],
    "derivative": [
        "cnm_h221",
        "cnm_h222",
        "cnm_h224",
        "cnm_h225",
        "cnm_h226",
        "cnm_h227",
        "cnm_h228",
    ],
    "probability": ["cnm_h134", "cnm_h137", "cnm_h237", "cnm_h244"],
    "vector": ["cnm_h086", "cnm_h087", "cnm_h088", "cnm_h089", "cnm_h090"],
    "sequence": ["cnm_h201", "cnm_h202", "cnm_h204", "cnm_h206"],
    "circle": ["cnm_h174", "cnm_h176", "cnm_h179", "cnm_h180"],
    "trig": ["cnm_h061", "cnm_h062", "cnm_h063", "cnm_h073", "cnm_h074"],
    "log": ["cnm_h043", "cnm_h044", "cnm_h046", "cnm_h047"],
}
FOCUS = {
    "quadratic": "range",
    "derivative": "extreme",
    "probability": "conditional",
    "vector": "length",
    "sequence": "sum",
    "circle": "chord",
    "trig": "double",
    "log": "check",
}
ENTRY = {
    "quadratic": "square",
    "derivative": "zero",
    "probability": "count",
    "vector": "dot",
    "sequence": "term",
    "circle": "radius",
    "trig": "identity",
    "log": "domain",
}


def focus_for(target, stage="connection"):
    return (
        target
        + "."
        + (ENTRY if stage in ("diagnostic", "repair", "independent") else FOCUS)[target]
    )


def native():
    nodes, edges, questions = {}, [], {}
    for t in json.loads((engine.DATA / "skills.json").read_text(encoding="utf-8")):
        tid = t["id"]
        track = engine.TRACKS[t["track"]]
        nodes[tid] = {
            "id": tid,
            "name": t["name"],
            "track": t["track"],
            "domain": track["module"],
            "chapter": track["name"],
            "grade": 0,
            "mastery_criteria": [t["criterion"]],
        }
        for pre in t["requires"]:
            edges.append({"prerequisiteId": pre, "topicId": tid, "strength": "hard"})
        for i, (prompt, answer) in enumerate(t["probes"]):
            qid = f"{tid}.{i}"
            questions[qid] = {
                "id": qid,
                "topicId": tid,
                "prompt": prompt,
                "type": "numeric",
                "answer": answer,
                "explanation": t["explain"],
                "eligible": True,
                "difficulty": "basic",
            }
    for a, b in [
        ("quadratic.range", "derivative.extreme"),
        ("vector.coords", "circle.distance"),
        ("quadratic.square", "log.check"),
    ]:
        edges.append({"prerequisiteId": a, "topicId": b, "strength": "soft"})
    taxonomy.validate(nodes, edges, questions)
    return nodes, edges, questions


def fingerprint(q):
    return hashlib.sha256(
        json.dumps(q, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()


class Graph:
    def __init__(self, path=None):
        self.nodes, self.edges, self.items = native()
        self.external = None
        self.source = None
        if path:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            if data["source"] != taxonomy.CREDIT:
                raise ValueError("资料来源或版本不匹配")
            taxonomy.validate(data["nodes"], data["edges"], data["questions"])
            if (
                set(data["nodes"]) & self.nodes.keys()
                or set(data["questions"]) & self.items.keys()
            ):
                raise ValueError("第三方 ID 与自编库冲突")
            self.external = taxonomy.stats(data)
            self.source = data["source"]
            self.nodes.update(data["nodes"])
            self.edges.extend(data["edges"])
            self.items.update(data["questions"])
        self.pre = defaultdict(list)
        self.after = defaultdict(list)
        self.bank = defaultdict(list)
        for target, ids in LINKS.items():
            for tid in ids:
                if tid in self.nodes:
                    self.nodes[tid]["track"] = target
        for e in self.edges:
            a, b = e["prerequisiteId"], e["topicId"]
            self.pre[b].append((a, e["strength"]))
            self.after[a].append((b, e["strength"]))
        for q in self.items.values():
            self.bank[q["topicId"]].append(q)

    def node(self, tid):
        if tid not in self.nodes:
            raise NotFound("知识点不存在或外部题库未启用")
        return self.nodes[tid]

    def info(self):
        return {
            "nodes": len(self.nodes),
            "edges": len(self.edges),
            "questions": len(self.items),
            "external": self.external,
            "source": self.source,
        }

    def brief(self, tid):
        t = self.node(tid)
        return {k: t[k] for k in ("id", "name", "chapter", "grade", "track") if k in t}

    def nearby(self, tid, depth=2):
        """Breadth-first traversal counts each ancestor once even in a diamond."""
        dist = {tid: 0}
        queue = [tid]
        for current in queue:
            if dist[current] >= depth:
                continue
            for parent, strength in self.pre[current]:
                if strength == "hard" and parent not in dist:
                    dist[parent] = dist[current] + 1
                    queue.append(parent)
        return [{**self.brief(k), "depth": dist[k]} for k in queue[1:]]

    def detail(self, tid):
        t = self.node(tid)
        return {
            **t,
            "prerequisites": [
                {**self.brief(k), "strength": v} for k, v in self.pre[tid]
            ],
            "dependents": [
                {**self.brief(k), "strength": v} for k, v in self.after[tid]
            ],
            "ancestors": self.nearby(tid, 4),
            "questions": len(self.bank[tid]),
            "source": self.source if tid.startswith("cnm_") else None,
        }

    def search(self, query, scope="all", limit=30):
        query = query.strip().lower()
        found = []
        for k, t in self.nodes.items():
            if scope == "high" and t["grade"] < 10:
                continue
            if scope == "native" and t["grade"] != 0:
                continue
            if scope == "external" and t["grade"] == 0:
                continue
            fields = [
                k,
                t["name"],
                t["chapter"],
                t["domain"],
                *t.get("mastery_criteria", []),
            ]
            weights = [i for i, f in enumerate(fields) if query in f.lower()]
            if weights:
                found.append((0 if query in [k, t["name"]] else 1, min(weights), k))
        return [self.brief(k) for _, _, k in sorted(found)[:limit]]

    def candidates(self, text, targets):
        """Literal retrieval suggests probes; it cannot assert a student misconception."""
        compact = re.sub(r"\s+", "", text).lower()
        scores = {}
        for tid, node in self.nodes.items():
            name = node["name"]
            if len(name) > 1 and name.lower() in compact:
                scores[tid] = 20 + len(name)
            elif node["grade"] >= 10:
                # Adjacent-character pairs capture separated concepts like 直线 ... 椭圆 ... 交点.
                pairs = set(re.findall(r"(?=([一-鿿]{2}))", name))
                matched = sum(pair in compact for pair in pairs)
                if matched >= 2:
                    scores[tid] = min(14, matched * 2 + 2 * matched / len(pairs))
        for target in targets:
            if target not in FOCUS:
                continue
            scores.setdefault(focus_for(target), 15)
            if self.external:
                for tid in LINKS[target]:
                    if tid in self.nodes and tid not in scores:
                        name = self.nodes[tid]["name"]
                        hits = sum(
                            name[i : i + 2] in compact for i in range(len(name) - 1)
                        )
                        if hits:
                            scores[tid] = hits + 3
        return [
            {
                **self.brief(tid),
                "basis": "题面匹配或专题关联，尚未验证",
                "hard": [self.brief(a) for a, s in self.pre[tid] if s == "hard"],
            }
            for tid in sorted(scores, key=scores.get, reverse=True)[:6]
        ]


PROBE_SCHEMA = """
CREATE TABLE IF NOT EXISTS probe_reviews(
 digest TEXT PRIMARY KEY, qid TEXT NOT NULL, reviewed_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS probes(
 id INTEGER PRIMARY KEY,student_id INTEGER NOT NULL REFERENCES students(id),root TEXT NOT NULL,topic TEXT NOT NULL,
 qid TEXT NOT NULL,digest TEXT NOT NULL,route TEXT NOT NULL,reason TEXT NOT NULL,created_at TEXT NOT NULL,
 submitted_at TEXT,answer TEXT,correct INTEGER,decision TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS one_open_probe ON probes(student_id,root) WHERE submitted_at IS NULL;
CREATE INDEX IF NOT EXISTS probe_evidence ON probes(student_id,topic,submitted_at);
"""


class Probes:
    def __init__(self, store, graph):
        self.store, self.g = store, graph
        with store.connect() as c:
            c.executescript(PROBE_SCHEMA)

    def approved(self, c):
        return {r[0] for r in c.execute("SELECT digest FROM probe_reviews")}

    def reviews(self, tid):
        self.g.node(tid)
        if not tid.startswith("cnm_"):
            raise Conflict("自编诊断题无需外部题库审核")
        with self.store.connect() as c:
            ok = self.approved(c)
            return [
                {**q, "digest": fingerprint(q), "approved": fingerprint(q) in ok}
                for q in self.g.bank[tid]
            ]

    def approve(self, qid, digest, answer, confirmed):
        q = self.g.items.get(qid)
        if not q or not qid.startswith("cnm_"):
            raise NotFound("外部题目不存在")
        if (
            not confirmed
            or not q["eligible"]
            or digest != fingerprint(q)
            or not correct(q, answer)
        ):
            raise Conflict(
                "只接受已复核的单值数值题或单选题。请核对内容版本与标准答案。"
            )
        with self.store.connect(True) as c:
            c.execute(
                "INSERT OR IGNORE INTO probe_reviews VALUES (?,?,?)",
                (digest, qid, engine.stamp(engine.utcnow())),
            )
        return {"status": "approved", "qid": qid}

    def history(self, sid):
        self.store.student(sid)
        with self.store.connect() as c:
            rows = c.execute(
                "SELECT * FROM probes WHERE student_id=? ORDER BY id DESC", (sid,)
            )
            return [
                {
                    "root": r["root"],
                    "topic": r["topic"],
                    "name": self.g.nodes.get(r["topic"], {}).get("name", r["topic"]),
                    "status": "open"
                    if r["correct"] is None
                    else ("pass" if r["correct"] else "retry"),
                    "date": r["submitted_at"] or r["created_at"],
                    "reason": r["reason"],
                }
                for r in rows
            ]

    def resume(self, sid):
        with self.store.connect() as c:
            rows = c.execute(
                """SELECT * FROM probes WHERE student_id=? AND id IN
               (SELECT MAX(id) FROM probes WHERE student_id=? GROUP BY root) ORDER BY id DESC""",
                (sid, sid),
            )
            for r in rows:
                decision = (
                    json.loads(r["decision"])
                    if r["decision"]
                    else {"route": [r["topic"]], "reason": r["reason"]}
                )
                if not decision["route"]:
                    continue
                topic = decision["route"][-1]
                if topic not in self.g.nodes:
                    continue
                if r["decision"]:
                    used = {
                        row[0]
                        for row in c.execute(
                            "SELECT qid FROM probes WHERE student_id=?", (sid,)
                        )
                    }
                    if not any(
                        q["eligible"] and q["id"] not in used
                        for q in self.g.bank[topic]
                    ):
                        continue
                return {
                    "root": r["root"],
                    "name": self.g.node(topic)["name"],
                    "reason": decision["reason"],
                }
        return None

    def view(self, r):
        item = self.g.items.get(r["qid"])
        if not item or fingerprint(item) != r["digest"]:
            raise Conflict("题目版本已改变，请恢复该版本再继续")
        return {
            "id": r["id"],
            "topic": self.g.brief(r["topic"]),
            "root": r["root"],
            "route": [self.g.brief(k) for k in json.loads(r["route"])],
            "reason": r["reason"],
            "question": {
                k: item[k] for k in ("type", "prompt", "choices") if k in item
            },
            "source": self.g.source if r["topic"].startswith("cnm_") else None,
        }

    def begin(self, sid, root):
        self.store.student(sid)
        self.g.node(root)
        with self.store.connect(True) as c:
            last = c.execute(
                "SELECT * FROM probes WHERE student_id=? AND root=? ORDER BY id DESC LIMIT 1",
                (sid, root),
            ).fetchone()
            if last and last["submitted_at"] is None:
                return self.view(last)
            decision = (
                json.loads(last["decision"])
                if last
                else {"route": [root], "reason": "先独立检测目标知识点"}
            )
            route = decision["route"]
            if not route:
                return {
                    "status": "verified",
                    "reason": "本轮目标短答已通过，可进入专题迁移训练。",
                    "target": self.g.node(root).get("track"),
                }
            topic = route[-1]
            used = {
                r[0]
                for r in c.execute("SELECT qid FROM probes WHERE student_id=?", (sid,))
            }
            reviewed = self.approved(c)
            choices = [
                q for q in self.g.bank[topic] if q["eligible"] and q["id"] not in used
            ]
            q = next(
                (
                    q
                    for q in choices
                    if not topic.startswith("cnm_") or fingerprint(q) in reviewed
                ),
                None,
            )
            if not q:
                return {
                    "status": "needs_review" if choices else "exhausted",
                    "topic": self.g.brief(topic),
                    "reason": "请教师先审核此节点的诊断题。"
                    if choices
                    else "本节点暂无可用新题，需要教师安排补充练习或专题训练。",
                }
            pid = c.execute(
                """INSERT INTO probes(student_id,root,topic,qid,digest,route,reason,created_at)
                VALUES(?,?,?,?,?,?,?,?)""",
                (
                    sid,
                    root,
                    topic,
                    q["id"],
                    fingerprint(q),
                    json.dumps(route),
                    decision["reason"],
                    engine.stamp(engine.utcnow()),
                ),
            ).lastrowid
            return self.view(
                c.execute("SELECT * FROM probes WHERE id=?", (pid,)).fetchone()
            )

    def route(self, c, sid, path, passed):
        if passed:
            return {
                "route": path[:-1],
                "reason": "基础短答通过，回到上层知识点换题验证。"
                if len(path) > 1
                else "目标短答通过，建议继续综合应用。",
            }
        candidates = []
        for pre, strength in self.g.pre[path[-1]]:
            if strength != "hard":
                continue
            recent = c.execute(
                "SELECT correct,submitted_at FROM probes WHERE student_id=? AND topic=? AND submitted_at IS NOT NULL ORDER BY id DESC LIMIT 1",
                (sid, pre),
            ).fetchone()
            if (
                recent
                and recent[0]
                and engine.utcnow() - datetime.fromisoformat(recent[1])
                < timedelta(days=7)
            ):
                continue
            candidates.append((0 if recent and not recent[0] else 1, pre))
        if candidates:
            chosen = min(candidates)[1]
            return {
                "route": path + [chosen],
                "reason": "目标未通过，优先验证有失误记录或尚未验证的强先修。",
            }
        return {
            "route": path,
            "reason": "暂无待查的强先修，先阅读讲解，再换题验证同一知识点。",
        }

    def submit(self, pid, answer):
        with self.store.connect(True) as c:
            r = self.store.required(c, "SELECT * FROM probes WHERE id=?", (pid,))
            self.view(r)
            q = self.g.items[r["qid"]]
            if r["submitted_at"] is not None:
                if answer != r["answer"]:
                    raise Conflict("已提交，不可修改")
                result = json.loads(r["decision"])
            else:
                if q["type"] == "numeric" and engine.normalize(answer) is None:
                    raise Conflict("请输入一个精确数值或分数，例如 3/4。")
                if q["type"] == "choice" and answer.upper() not in {
                    x["key"] for x in q["choices"]
                }:
                    raise Conflict("请提交有效的选项字母。")
                passed = correct(q, answer)
                decision = self.route(
                    c, r["student_id"], json.loads(r["route"]), passed
                )
                result = {
                    **decision,
                    "correct": passed,
                    "target": self.g.node(r["root"]).get("track"),
                }
                c.execute(
                    "UPDATE probes SET submitted_at=?,answer=?,correct=?,decision=? WHERE id=?",
                    (
                        engine.stamp(engine.utcnow()),
                        answer,
                        passed,
                        json.dumps(result, ensure_ascii=False),
                        pid,
                    ),
                )
            return {
                **result,
                "answer": q["answer"],
                "explanation": q["explanation"],
                "next": self.g.brief(result["route"][-1]) if result["route"] else None,
            }


def correct(q, answer):
    if q["type"] == "choice":
        return answer.strip().upper() == q["answer"]
    return engine.matches(answer, [q["answer"]])
