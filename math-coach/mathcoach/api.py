import os
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import engine, llm
from .graph import Graph, Probes, focus_for
from .store import Conflict, NotFound, Store


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class StudentInput(Input):
    name: str = Field(min_length=1, max_length=60)
    grade: str = Field(default="高二", max_length=30)
    goal: str = Field(default="", max_length=200)


class DiagnosisInput(Input):
    problem: str = Field(min_length=1, max_length=12000)
    attempt: str = Field(default="", max_length=12000)


class PlanInput(Input):
    target: str
    diagnosis_id: int | None = None


class AttemptInput(Input):
    answer: str = Field(min_length=1, max_length=500)
    checkpoint: str = Field(min_length=1, max_length=500)
    reasoning: str = Field(default="", max_length=8000)


class DraftInput(Input):
    target: str
    instruction: str = Field(default="", max_length=2000)


class ApprovalInput(Input):
    stage: str
    answer: str = Field(min_length=1, max_length=80)
    checkpoint: str = Field(min_length=1, max_length=80)
    confirmed: bool = False


class ProbeAnswer(Input):
    answer: str = Field(min_length=1, max_length=80)


class ReviewInput(ProbeAnswer):
    digest: str
    confirmed: bool = False


def create_app(db_path=None, taxonomy_path=None):
    store = Store(db_path or os.getenv("MATHCOACH_DB", "mathcoach.sqlite3"))
    app = FastAPI(title="MathCoach 中国高考数学教练", version="0.1.0")
    app.state.store = store
    graph = Graph(
        taxonomy_path if taxonomy_path is not None else os.getenv("MATHCOACH_TAXONOMY")
    )
    probes = Probes(store, graph)
    app.state.graph = graph

    @app.get("/api/graph")
    def graph_info():
        return graph.info()

    @app.get("/api/topics")
    def topics(
        q: str = Query(default="", max_length=90),
        scope: str = "all",
        limit: int = Query(default=30, ge=1, le=1000),
    ):
        return graph.search(q, scope, limit)

    @app.get("/api/topics/{tid}")
    def topic(tid: str):
        return graph.detail(tid)

    @app.get("/api/topics/{tid}/edumotion")
    def lesson(tid: str, grade: int = Query(default=11, ge=10, le=12)):
        topic = graph.node(tid)
        if tid.startswith("cnm_"):
            raise Conflict("仅导出自编节点，扩展库内容保留在本机。")
        title = topic["name"]
        task = {
            "project_id": "MATH-G" + str(grade) + "-" + tid.replace(".", "-").upper(),
            "title": title + " · 易错点微课",
            "subject": "数学",
            "grade": grade,
            "knowledge_point": title,
            "duration_seconds": 90,
            "resolution": {"width": 1920, "height": 1080, "fps": 30},
            "learning_objectives": topic["mastery_criteria"],
            "prerequisites": [
                graph.node(k)["name"]
                for k, strength in graph.pre[tid]
                if strength == "hard"
            ],
            "teaching_note": graph.bank[tid][0]["explanation"],
            "exit_ticket": graph.bank[tid][-1]["prompt"],
        }
        return JSONResponse(
            task,
            headers={
                "Content-Disposition": 'attachment; filename="'
                + task["project_id"]
                + '.json"'
            },
        )

    @app.get("/api/teacher/topics/{tid}/questions")
    def pending(tid: str):
        return probes.reviews(tid)

    @app.post("/api/teacher/questions/{qid}/approve")
    def approve_probe(qid: str, req: ReviewInput):
        return probes.approve(qid, req.digest, req.answer, req.confirmed)

    @app.post("/api/students/{sid}/probes/{root}")
    def begin_probe(sid: int, root: str):
        return probes.begin(sid, root)

    @app.get("/api/students/{sid}/probes")
    def probe_history(sid: int):
        return probes.history(sid)

    @app.post("/api/probes/{pid}/submit")
    def answer_probe(pid: int, req: ProbeAnswer):
        return probes.submit(pid, req.answer)

    @app.exception_handler(NotFound)
    async def missing(request, e):
        return JSONResponse(status_code=404, content={"detail": str(e)})

    @app.exception_handler(Conflict)
    async def conflict(request, e):
        return JSONResponse(status_code=409, content={"detail": str(e)})

    @app.exception_handler(llm.ModelError)
    async def model_error(request, e):
        return JSONResponse(status_code=503, content={"detail": str(e)})

    @app.get("/api/health")
    def health():
        return {
            "status": "ok",
            "model_enabled": llm.enabled(),
            "tracks": len(engine.CATALOG),
            "questions": len(engine.BANK),
        }

    @app.get("/api/knowledge")
    def knowledge():
        return engine.CATALOG

    @app.get("/api/students")
    def students():
        return store.students()

    @app.post("/api/students", status_code=201)
    def create_student(req: StudentInput):
        return store.create_student(req.name, req.grade, req.goal)

    @app.get("/api/students/{sid}")
    def profile(sid: int):
        info = store.profile(sid)
        info["probes"] = probes.history(sid)
        info["resume_probe"] = probes.resume(sid)
        return info

    @app.get("/api/students/{sid}/diagnoses")
    def diagnoses(sid: int):
        return store.diagnoses(sid)

    @app.post("/api/students/{sid}/diagnoses")
    def diagnosis(sid: int, req: DiagnosisInput):
        store.student(sid)
        if llm.enabled():
            evidence = [
                {"concept": x["name"], "status": x["status"]}
                for x in probes.history(sid)
                if not x["topic"].startswith("cnm_") and x["status"] != "open"
            ][:8]
            report = llm.diagnose(req.problem, req.attempt, engine.CATALOG, evidence)
            report["mode"] = "model_unreviewed"
        else:
            report = engine.offline_diagnosis(req.problem, req.attempt)
        targets = {x["target_id"] for x in report["findings"] if x.get("target_id")}
        targets.update(
            x["target_id"]
            for x in engine.offline_diagnosis(req.problem, req.attempt)["findings"]
        )
        terms = " ".join(report.get("concepts", [])[:8])
        report["probes"] = graph.candidates(req.problem + " " + terms, sorted(targets))
        return store.save_diagnosis(sid, req.problem, req.attempt, report)

    @app.post("/api/students/{sid}/plans", status_code=201)
    def plan(sid: int, req: PlanInput):
        return store.create_plan(sid, req.target, req.diagnosis_id)

    @app.post("/api/plans/{pid}/next")
    def next_task(pid: int):
        return store.next_problem(pid)

    @app.post("/api/assignments/{aid}/hint")
    def hint(aid: int):
        return store.hint(aid)

    @app.post("/api/assignments/{aid}/submit")
    def submit(aid: int, req: AttemptInput):
        result = store.submit(aid, req.answer, req.checkpoint, req.reasoning)
        if result["grade"]["result"] == "retry":
            with store.connect() as c:
                a = store._assignment(c, aid)
                result["suggested_probe"] = graph.brief(
                    focus_for(a["target"], a["stage"])
                )
        return result

    @app.post("/api/students/{sid}/drafts")
    def draft(sid: int, req: DraftInput):
        store.student(sid)
        if req.target not in engine.TRACKS:
            raise NotFound("训练目标不存在")
        profile = store.profile(sid)
        # No names or unrelated data are sent to the LLM; only relevant training evidence.
        plan = next((p for p in profile["plans"] if p["target"] == req.target), None)
        evidence = (
            {
                "stage": plan["stage"],
                "history": [
                    {"result": a["result"], "hint_level": a["hint_level"]}
                    for a in plan["history"][-6:]
                ],
            }
            if plan
            else {}
        )
        evidence["prerequisite_checks"] = [
            {"concept": x["name"], "status": x["status"]}
            for x in probes.history(sid)
            if x["topic"].startswith(req.target + ".")
        ][:6]
        evidence["focus"] = graph.detail(
            focus_for(req.target, plan["stage"] if plan else "diagnostic")
        )
        result = llm.ask(
            "generation",
            {
                "target": engine.TRACKS[req.target],
                "evidence": evidence,
                "instruction": req.instruction,
            },
            llm.Draft,
        )
        return store.save_draft(sid, req.target, result.model_dump())

    @app.get("/api/students/{sid}/drafts")
    def drafts(sid: int):
        return store.drafts(sid)

    @app.post("/api/drafts/{did}/approve")
    def approve(did: int, req: ApprovalInput):
        return store.approve_draft(
            did, req.stage, req.answer, req.checkpoint, req.confirmed
        )

    static = Path(__file__).with_name("static")
    app.mount("/assets", StaticFiles(directory=static), name="assets")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(static / "index.html")

    return app
