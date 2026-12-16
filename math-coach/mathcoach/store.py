import json
import sqlite3
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

from . import engine

SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS students(
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, grade TEXT NOT NULL, goal TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS diagnoses(
 id INTEGER PRIMARY KEY, student_id INTEGER NOT NULL REFERENCES students(id), problem TEXT NOT NULL, attempt TEXT NOT NULL,
 report TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS plans(
 id INTEGER PRIMARY KEY, student_id INTEGER NOT NULL REFERENCES students(id), target TEXT NOT NULL, stage TEXT NOT NULL,
 status TEXT NOT NULL, reason TEXT NOT NULL, due_at TEXT, review_count INTEGER NOT NULL DEFAULT 0,
 diagnosis_id INTEGER REFERENCES diagnoses(id), created_at TEXT NOT NULL, UNIQUE(student_id,target));
CREATE TABLE IF NOT EXISTS assignments(
 id INTEGER PRIMARY KEY, plan_id INTEGER NOT NULL REFERENCES plans(id), problem_id TEXT NOT NULL, stage TEXT NOT NULL,
 hint_level INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, UNIQUE(plan_id,problem_id));
CREATE TABLE IF NOT EXISTS attempts(
 id INTEGER PRIMARY KEY, assignment_id INTEGER NOT NULL UNIQUE REFERENCES assignments(id), answer TEXT NOT NULL,
 checkpoint TEXT NOT NULL, reasoning TEXT NOT NULL, hint_level INTEGER NOT NULL, result TEXT NOT NULL,
 grade TEXT NOT NULL, decision TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS drafts(
 id INTEGER PRIMARY KEY, student_id INTEGER NOT NULL REFERENCES students(id), target TEXT NOT NULL,
 payload TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS approved_questions(
 id TEXT PRIMARY KEY, draft_id INTEGER NOT NULL UNIQUE REFERENCES drafts(id), student_id INTEGER NOT NULL REFERENCES students(id),
 target TEXT NOT NULL, stage TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL);
"""


class NotFound(Exception):
    pass


class Conflict(Exception):
    pass


def rowdict(r):
    return dict(r) if r else None


class Store:
    def __init__(self, path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def connect(self, write=False):
        c = sqlite3.connect(self.path, timeout=10)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        try:
            if write:
                c.execute("BEGIN IMMEDIATE")
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()

    def required(self, c, sql, args):
        r = c.execute(sql, args).fetchone()
        if r is None:
            raise NotFound("记录不存在")
        return dict(r)

    def create_student(self, name, grade, goal):
        with self.connect(True) as c:
            id = c.execute(
                "INSERT INTO students(name,grade,goal,created_at) VALUES(?,?,?,?)",
                (name, grade, goal, engine.stamp(engine.utcnow())),
            ).lastrowid
            return self.required(c, "SELECT * FROM students WHERE id=?", (id,))

    def students(self):
        with self.connect() as c:
            return [
                dict(x) for x in c.execute("SELECT * FROM students ORDER BY id DESC")
            ]

    def student(self, sid):
        with self.connect() as c:
            return self.required(c, "SELECT * FROM students WHERE id=?", (sid,))

    def save_diagnosis(self, sid, problem, attempt, report):
        with self.connect(True) as c:
            self.required(c, "SELECT * FROM students WHERE id=?", (sid,))
            id = c.execute(
                "INSERT INTO diagnoses(student_id,problem,attempt,report,created_at) VALUES(?,?,?,?,?)",
                (
                    sid,
                    problem,
                    attempt,
                    json.dumps(report, ensure_ascii=False),
                    engine.stamp(engine.utcnow()),
                ),
            ).lastrowid
            return {"id": id, **report}

    def diagnoses(self, sid):
        self.student(sid)
        with self.connect() as c:
            return [
                {**dict(r), "report": json.loads(r["report"])}
                for r in c.execute(
                    "SELECT * FROM diagnoses WHERE student_id=? ORDER BY id DESC",
                    (sid,),
                )
            ]

    def create_plan(self, sid, target, diagnosis_id=None):
        if target not in engine.TRACKS:
            raise NotFound("训练目标不存在")
        with self.connect(True) as c:
            self.required(c, "SELECT * FROM students WHERE id=?", (sid,))
            if diagnosis_id is not None:
                self.required(
                    c,
                    "SELECT * FROM diagnoses WHERE id=? AND student_id=?",
                    (diagnosis_id, sid),
                )
            c.execute(
                "INSERT OR IGNORE INTO plans(student_id,target,stage,status,reason,diagnosis_id,created_at) VALUES(?,?,'diagnostic','active',?,?,?)",
                (
                    sid,
                    target,
                    "教师选择目标，等待无提示诊断",
                    diagnosis_id,
                    engine.stamp(engine.utcnow()),
                ),
            )
            return self.required(
                c, "SELECT * FROM plans WHERE student_id=? AND target=?", (sid, target)
            )

    def plans(self, sid):
        self.student(sid)
        with self.connect() as c:
            return [
                dict(x)
                for x in c.execute(
                    "SELECT * FROM plans WHERE student_id=? ORDER BY id", (sid,)
                )
            ]

    def profile(self, sid):
        student = self.student(sid)
        with self.connect() as c:
            plans = [
                dict(r)
                for r in c.execute(
                    "SELECT * FROM plans WHERE student_id=? ORDER BY id", (sid,)
                )
            ]
            for p in plans:
                attempts = [
                    dict(r)
                    for r in c.execute(
                        "SELECT t.*,a.problem_id,a.stage FROM attempts t JOIN assignments a ON t.assignment_id=a.id WHERE a.plan_id=? ORDER BY t.id",
                        (p["id"],),
                    )
                ]
                p["summary"] = engine.summarize(attempts)
                p["name"] = engine.TRACKS[p["target"]]["name"]
                p["history"] = [
                    {
                        **a,
                        "stem": self._problem(c, a["problem_id"])["stem"],
                        "grade": json.loads(a["grade"]),
                        "decision": json.loads(a["decision"]),
                    }
                    for a in attempts
                ]
            return {
                "student": student,
                "plans": plans,
                "next_plan": engine.prioritize(plans),
                "scope": "仅通过短答及关键量提供分阶段证据；不推断完整数学证明能力。",
            }

    def _assignment(self, c, aid):
        a = self.required(
            c,
            "SELECT a.*,p.student_id,p.target,p.status,p.review_count FROM assignments a JOIN plans p ON p.id=a.plan_id WHERE a.id=?",
            (aid,),
        )
        return a

    def _problem(self, c, pid):
        if pid in engine.PROBLEMS:
            return engine.PROBLEMS[pid]
        return json.loads(
            self.required(
                c, "SELECT payload FROM approved_questions WHERE id=?", (pid,)
            )["payload"]
        )

    def _view(self, c, a):
        p = self._problem(c, a["problem_id"])
        return {
            "assignment_id": a["id"],
            "plan_id": a["plan_id"],
            "hint_level": a["hint_level"],
            "problem": engine.public_problem(p),
            "hints": p["hints"][: a["hint_level"]],
        }

    def next_problem(self, pid, now=None):
        now = now or engine.utcnow()
        with self.connect(True) as c:
            p = self.required(c, "SELECT * FROM plans WHERE id=?", (pid,))
            a = c.execute(
                "SELECT a.* FROM assignments a LEFT JOIN attempts t ON a.id=t.assignment_id WHERE a.plan_id=? AND t.id IS NULL ORDER BY a.id DESC LIMIT 1",
                (pid,),
            ).fetchone()
            if a:
                return self._view(c, dict(a))
            if p["status"] == "waiting":
                if p["due_at"] and engine.stamp(now) < p["due_at"]:
                    return {
                        "status": "waiting",
                        "due_at": p["due_at"],
                        "reason": p["reason"],
                    }
                c.execute("UPDATE plans SET status='active' WHERE id=?", (pid,))
            elif p["status"] != "active":
                return {"status": p["status"], "reason": p["reason"]}
            used = {
                r[0]
                for r in c.execute(
                    "SELECT problem_id FROM assignments WHERE plan_id=?", (pid,)
                )
            }
            custom = [
                json.loads(r["payload"])
                for r in c.execute(
                    "SELECT payload FROM approved_questions WHERE student_id=? AND target=? AND stage=? ORDER BY created_at DESC",
                    (p["student_id"], p["target"], p["stage"]),
                )
            ]
            problem = next(
                (q for q in custom if q["id"] not in used), None
            ) or engine.pick_problem(p["target"], p["stage"], used)
            if problem is None:
                reason = "未使用的同阶段题目已耗尽；请教师重新诊断或扩充经审核的题库，不能直接晋级。"
                c.execute(
                    "UPDATE plans SET status='paused',reason=? WHERE id=?",
                    (reason, pid),
                )
                return {"status": "paused", "reason": reason}
            aid = c.execute(
                "INSERT INTO assignments(plan_id,problem_id,stage,created_at) VALUES(?,?,?,?)",
                (pid, problem["id"], p["stage"], engine.stamp(now)),
            ).lastrowid
            return self._view(c, self._assignment(c, aid))

    def hint(self, aid):
        with self.connect(True) as c:
            a = self._assignment(c, aid)
            if c.execute(
                "SELECT 1 FROM attempts WHERE assignment_id=?", (aid,)
            ).fetchone():
                raise Conflict("该题已提交")
            max_hint = len(self._problem(c, a["problem_id"])["hints"])
            c.execute(
                "UPDATE assignments SET hint_level=? WHERE id=?",
                (min(a["hint_level"] + 1, max_hint), aid),
            )
            return self._view(c, self._assignment(c, aid))

    def submit(self, aid, answer, checkpoint, reasoning, now=None):
        now = now or engine.utcnow()
        with self.connect(True) as c:
            a = self._assignment(c, aid)
            problem = self._problem(c, a["problem_id"])
            old = c.execute(
                "SELECT * FROM attempts WHERE assignment_id=?", (aid,)
            ).fetchone()
            if old:
                if (old["answer"], old["checkpoint"], old["reasoning"]) != (
                    answer,
                    checkpoint,
                    reasoning,
                ):
                    raise Conflict("此题已提交，不能覆盖原始作答")
                return self._feedback(dict(old), problem, True)
            if engine.normalize(answer) is None or engine.normalize(checkpoint) is None:
                raise Conflict("两个短答框均需填写精确数值或分数，不要填写等式。")
            g = engine.grade(problem, answer, checkpoint, a["hint_level"])
            count = a["review_count"]
            decision = engine.transition(a["stage"], g["result"], count)
            if a["stage"] == "review":
                count = count + 1 if g["independent"] else 0
            due = (
                engine.stamp(now + timedelta(days=decision["delay_days"]))
                if decision["delay_days"]
                else None
            )
            decision["due_at"] = due
            id = c.execute(
                "INSERT INTO attempts(assignment_id,answer,checkpoint,reasoning,hint_level,result,grade,decision,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    aid,
                    answer,
                    checkpoint,
                    reasoning,
                    a["hint_level"],
                    g["result"],
                    json.dumps(g, ensure_ascii=False),
                    json.dumps(decision, ensure_ascii=False),
                    engine.stamp(now),
                ),
            ).lastrowid
            c.execute(
                "UPDATE plans SET stage=?,status=?,reason=?,due_at=?,review_count=? WHERE id=?",
                (
                    decision["stage"],
                    decision["status"],
                    decision["reason"],
                    due,
                    count,
                    a["plan_id"],
                ),
            )
            return self._feedback(
                self.required(c, "SELECT * FROM attempts WHERE id=?", (id,)), problem
            )

    def _feedback(self, t, p, replayed=False):
        return {
            "attempt_id": t["id"],
            "grade": json.loads(t["grade"]),
            "decision": json.loads(t["decision"]),
            "solution": p["solution"],
            "answer": p["answer"],
            "checkpoint": p["check"],
            "replayed": replayed,
        }

    def save_draft(self, sid, target, payload):
        with self.connect(True) as c:
            self.required(c, "SELECT * FROM students WHERE id=?", (sid,))
            id = c.execute(
                "INSERT INTO drafts(student_id,target,payload,created_at) VALUES(?,?,?,?)",
                (
                    sid,
                    target,
                    json.dumps(payload, ensure_ascii=False),
                    engine.stamp(engine.utcnow()),
                ),
            ).lastrowid
            return {"id": id, "status": "needs_teacher_review", "draft": payload}

    def drafts(self, sid):
        self.student(sid)
        with self.connect() as c:
            return [
                {**dict(r), "payload": json.loads(r["payload"])}
                for r in c.execute(
                    "SELECT d.*,q.id AS approved_id FROM drafts d LEFT JOIN approved_questions q ON q.draft_id=d.id WHERE d.student_id=? ORDER BY d.id DESC",
                    (sid,),
                )
            ]

    def approve_draft(self, did, stage, answer, checkpoint, confirmed):
        if not confirmed:
            raise Conflict("必须由教师确认数学推导、题意、答案及关键量。")
        if stage not in engine.STAGES:
            raise Conflict("训练阶段无效。")
        if engine.normalize(answer) is None or engine.normalize(checkpoint) is None:
            raise Conflict(
                "自动训练仅支持精确数值/分数短答；自由证明草案不能批准为自动评分题。"
            )
        with self.connect(True) as c:
            d = self.required(c, "SELECT * FROM drafts WHERE id=?", (did,))
            if c.execute(
                "SELECT 1 FROM approved_questions WHERE draft_id=?", (did,)
            ).fetchone():
                raise Conflict("草案已批准，不可覆盖。")
            raw = json.loads(d["payload"])
            if (
                not raw["stem"].strip()
                or not raw["answer_label"].strip()
                or not raw["check_label"].strip()
                or not raw["solution"].strip()
                or not raw["hints"]
            ):
                raise Conflict("题面、短答字段、提示和解法必须完整。")
            if engine.normalize(raw["answer"]) != engine.normalize(
                answer
            ) or engine.normalize(raw["check_answer"]) != engine.normalize(checkpoint):
                raise Conflict(
                    "教师确认值与草案不一致，请重新生成草案后再审核，不得覆盖错误解析。"
                )
            pid = f"custom-{did}"
            problem = {
                "id": pid,
                "target": d["target"],
                "stage": stage,
                "stem": raw["stem"],
                "answer_label": raw["answer_label"],
                "answer": [answer],
                "check_label": raw["check_label"],
                "check": [checkpoint],
                "hints": raw["hints"][:3],
                "solution": raw["solution"],
                "source": "原创训练题（教师审核）",
                "difficulty": {
                    "diagnostic": 1,
                    "repair": 1,
                    "independent": 2,
                    "connection": 3,
                    "transfer": 4,
                    "review": 3,
                }[stage],
            }
            c.execute(
                "INSERT INTO approved_questions(id,draft_id,student_id,target,stage,payload,created_at) VALUES(?,?,?,?,?,?,?)",
                (
                    pid,
                    did,
                    d["student_id"],
                    d["target"],
                    stage,
                    json.dumps(problem, ensure_ascii=False),
                    engine.stamp(engine.utcnow()),
                ),
            )
            c.execute(
                "UPDATE plans SET status='active',reason='教师新增已审核训练题' WHERE student_id=? AND target=? AND stage=? AND status='paused'",
                (d["student_id"], d["target"], stage),
            )
            return {
                "id": pid,
                "stage": stage,
                "status": "approved",
                "student_id": d["student_id"],
            }
