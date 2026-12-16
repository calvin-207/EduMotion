"""可审计、确定性的训练调度。模型输出只是建议，不直接改变能力状态。"""

import json
import re
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path

DATA = Path(__file__).with_name("data")
CATALOG = json.loads((DATA / "knowledge.json").read_text(encoding="utf-8"))
TRACKS = {r["id"]: r for r in CATALOG}
BANK = json.loads((DATA / "bank.json").read_text(encoding="utf-8"))
PROBLEMS = {p["id"]: p for p in BANK}
STAGES = ("diagnostic", "repair", "independent", "connection", "transfer", "review")


def utcnow():
    return datetime.now(UTC)


def stamp(t):
    return t.isoformat()


def normalize(value):
    value = value.strip().replace("−", "-").replace("／", "/").replace("＋", "+")
    value = re.sub(r"\s*/\s*", "/", value)
    if len(value) > 80:
        return None
    try:
        if re.fullmatch(r"[+-]?\d+/[+-]?\d+", value):
            a, b = value.split("/")
            return Fraction(int(a), int(b))
        if re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)", value):
            return Fraction(Decimal(value))
    except (ValueError, ZeroDivisionError, InvalidOperation):
        pass
    return None


def matches(value, options):
    n = normalize(value)
    return n is not None and any(n == normalize(o) for o in options)


def grade(problem, answer, check, hint_level):
    a = matches(answer, problem["answer"])
    c = matches(check, problem["check"])
    return {
        "answer_correct": a,
        "checkpoint_correct": c,
        "independent": a and c and hint_level == 0,
        "result": "independent_pass"
        if a and c and hint_level == 0
        else ("assisted_pass" if a and c else "retry"),
        "limitation": "仅核对标准短答与关键量；不代表完整书面证明已通过评审。",
    }


def public_problem(p):
    return {
        k: v for k, v in p.items() if k not in ("answer", "check", "solution", "hints")
    }


def offline_diagnosis(problem, attempt):
    example = worked_example(problem, attempt)
    if example:
        return example
    text = (
        problem.lower()
        .replace("′", "'")
        .replace(" ", "")
        .replace("^3", "³")
        .replace("^2", "²")
    )
    candidate = [x["id"] for x in CATALOG if any(k in text for k in x["keywords"])]
    if (
        "x²" in text
        and "x³" not in text
        and "quadratic" not in candidate
        and "y²" not in text
    ):
        candidate.append("quadratic")
    return {
        "mode": "offline",
        "solution": "未调用模型，不能自动求解开放题。",
        "first_error": "未确认",
        "findings": [
            {
                "kind": "知识映射",
                "observation": "仅按题面关键词定位候选训练模块",
                "evidence": "",
                "confidence": "hypothesis",
                "gap": "待通过独立诊断题验证",
                "repair": "教师确认目标后开始诊断",
                "target_id": x,
            }
            for x in candidate
        ],
        "teaching": "离线模式提供经构造校验的短答训练，不推断学生根因。",
        "recommendations": ["请确认目标，再通过诊断任务收集证据。"],
    }


def pick_problem(target, stage, used):
    return next(
        (
            p
            for p in BANK
            if p["target"] == target and p["stage"] == stage and p["id"] not in used
        ),
        None,
    )


def transition(stage, result, review_count=0):
    """回传下一个阶段；复测失败回到修复，提示通过不能晋级。"""
    if result == "independent_pass":
        nxt = {
            "diagnostic": "independent",
            "repair": "independent",
            "independent": "connection",
            "connection": "transfer",
            "transfer": "review",
            "review": "review",
        }[stage]
        if stage == "review":
            return {
                "stage": "review",
                "status": "complete" if review_count >= 1 else "waiting",
                "delay_days": None if review_count >= 1 else 7,
                "reason": "复测通过；记录短答保持证据",
            }
        if stage == "transfer":
            return {
                "stage": "review",
                "status": "waiting",
                "delay_days": 1,
                "reason": "即时迁移短答通过，等待延迟复测",
            }
        return {
            "stage": nxt,
            "status": "active",
            "delay_days": None,
            "reason": "无提示正确且关键量正确，推进下一阶段",
        }
    if result == "assisted_pass":
        return {
            "stage": stage,
            "status": "active",
            "delay_days": None,
            "reason": "提示下完成，使用不同题目独立验证",
        }
    nxt = (
        "repair"
        if stage in ("diagnostic", "independent", "review")
        else ("connection" if stage == "transfer" else "repair")
    )
    return {
        "stage": nxt,
        "status": "active",
        "delay_days": None,
        "reason": "关键短答未通过，回溯修复或知识连接",
    }


def prioritize(plans, now=None):
    now = now or utcnow()
    valid = []

    # Rank within the same due/prerequisite tier. This is a policy, not a mastery probability.
    def urgency(p):
        recent = p.get("history", [])[-4:]
        need = sum(
            {"retry": 3, "assisted_pass": 1, "independent_pass": -1}[a["result"]]
            for a in recent
        )
        return -(TRACKS[p["target"]]["impact"] + need)

    for p in plans:
        if (
            p["status"] == "waiting"
            and p["due_at"]
            and datetime.fromisoformat(p["due_at"]) <= now
        ):
            valid.append((0, urgency(p), p["id"], p))
        elif p["status"] == "active":
            # 前置轨道仅在已创建而尚未完成时阻止依赖轨道优先。
            blocked = any(
                q["target"] in TRACKS[p["target"]]["prerequisites"]
                and q["status"] in ("active", "paused")
                for q in plans
            )
            valid.append((2 if blocked else 1, urgency(p), p["id"], p))
    return min(valid, key=lambda x: x[:3])[-1] if valid else None


def summarize(attempts):
    c = Counter(a["result"] for a in attempts)
    return {
        "attempts": len(attempts),
        "independent": c["independent_pass"],
        "assisted": c["assisted_pass"],
        "retry": c["retry"],
        "evidence": "短答及关键量；不是完整知识掌握概率",
    }


def worked_example(problem, attempt):
    """A deliberately narrow offline example, never extrapolated to unseen work."""
    stem = "已知 f(x)=x³−3x，在区间 [0, 2] 上求最小值。"
    work = "f'(x)=3x²−3，令 f'(x)=0 得 x=1，所以 x=1 时取得最大值。"
    if problem != stem:
        return None
    has_work = attempt == work
    return {
        "mode": "worked_example",
        "solution": "f′(x)=3(x−1)(x+1)。区间内仅有驻点 1。在 [0,1) 上导数为负，(1,2] 上为正。比较 f(0)=0、f(1)=−2、f(2)=2，最小值为 −2，在 x=1 取得。",
        "first_error": "从导数为零直接推出最大值，且没有回答原题的最小值。"
        if has_work
        else "未确认",
        "findings": [
            {
                "kind": "驻点与极值",
                "observation": "求导与区间内驻点正确，极值类型判断有误。"
                if has_work
                else "请检查驻点两侧的单调性。",
                "evidence": "所以 x=1 时取得最大值" if has_work else "",
                "confidence": "observed" if has_work else "hypothesis",
                "gap": "可能混淆驻点与极值点，需要用新题验证。",
                "repair": "画出导数正负号表，再把驻点和两个端点的函数值放在一起比较。",
                "target_id": "derivative",
            }
        ],
        "teaching": "把曲线看作一段路。斜率为 0 只说明此处平坦。先下坡再上坡才出现局部最低点。反例 g(x)=x³ 在 0 处切线水平，但两侧都递增。",
        "recommendations": [
            "先独立验证闭区间最值，再根据答题表现决定是否复习导数符号。"
        ],
    }
