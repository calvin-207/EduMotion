import json
import os
from pathlib import Path
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

PROMPTS = Path(__file__).with_name("prompts")


class ModelError(RuntimeError):
    pass


class Finding(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str
    observation: str
    evidence: str
    confidence: Literal["observed", "hypothesis"]
    gap: str
    repair: str
    target_id: str | None = None


class Diagnosis(BaseModel):
    model_config = ConfigDict(extra="forbid")
    solution: str
    first_error: str
    findings: list[Finding]
    teaching: str
    recommendations: list[str]
    concepts: list[str] = Field(default_factory=list, max_length=12)


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stem: str
    target: str
    purpose: str
    difficulty: str
    hints: list[str]
    solution: str
    answer: str
    checkpoint: str
    validation: str
    limitations: str
    answer_label: str
    check_label: str
    check_answer: str


def enabled():
    return bool(os.getenv("MATHCOACH_API_KEY") and os.getenv("MATHCOACH_MODEL"))


def ask(task, payload, schema):
    if not enabled():
        raise ModelError("尚未配置模型 API 与模型名称。")
    base = os.getenv("MATHCOACH_API_BASE", "https://api.openai.com/v1").rstrip("/")
    if not base.startswith(("https://", "http://127.0.0.1:", "http://localhost:")):
        raise ModelError("模型地址须为 HTTPS 或本机 HTTP。")
    messages = [
        {
            "role": "system",
            "content": (PROMPTS / "system.md").read_text(encoding="utf-8")
            + "\n"
            + (PROMPTS / f"{task}.md").read_text(encoding="utf-8"),
        },
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]
    try:
        r = httpx.post(
            base + "/chat/completions",
            headers={"Authorization": "Bearer " + os.environ["MATHCOACH_API_KEY"]},
            json={
                "model": os.environ["MATHCOACH_MODEL"],
                "messages": messages,
                "response_format": {"type": "json_object"},
            },
            timeout=float(os.getenv("MATHCOACH_TIMEOUT", "90")),
        )
        r.raise_for_status()
        raw = r.json()["choices"][0]["message"]["content"]
        return schema.model_validate_json(raw)
    except (
        httpx.HTTPError,
        KeyError,
        IndexError,
        TypeError,
        ValueError,
        ValidationError,
    ):
        raise ModelError(
            "模型调用或结构校验失败，请检查模型兼容性、配置和网络。"
        ) from None


def diagnose(problem, attempt, catalog, evidence=None):
    result = ask(
        "diagnosis",
        {
            "problem": problem,
            "attempt": attempt,
            "catalog": catalog,
            "recent_checks": evidence or [],
        },
        Diagnosis,
    )
    allowed = {x["id"] for x in catalog}
    observed = False
    for f in result.findings:
        if f.target_id not in allowed:
            f.target_id = None
        if (
            not f.evidence.strip()
            or f.evidence not in attempt
            or f.confidence != "observed"
        ):
            f.confidence = "hypothesis"
            if f.evidence not in attempt:
                f.evidence = ""
        else:
            observed = True
    if not observed:
        result.first_error = "未确认（缺少可核对的直接证据）"
    return result.model_dump()
