from __future__ import annotations

import html
import json
import math
from pathlib import Path
import re
import shutil
from typing import Any


class CompositionError(ValueError):
    pass


def _esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _slug(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", value).strip("-")
    return slug or "scene"


def _fmt(value: float) -> str:
    return f"{float(value):.3f}".rstrip("0").rstrip(".")


def _pause_badge(scene: dict[str, Any]) -> str:
    """Reviewer-only marker for a scene-level ``pause_after_seconds`` (preview page only).

    The field sits at the top level of the scene object and is numeric; when it is
    absent or not positive nothing is rendered, so a storyboard without pauses
    looks exactly as before.
    """
    pause = scene.get("pause_after_seconds")
    if isinstance(pause, bool) or not isinstance(pause, (int, float)) or pause <= 0:
        return ""
    return f'<span class="pause-badge">本幕后停顿 {_fmt(pause)} 秒</span>'


_ANIMATION_VERBS = {
    "reveal": "淡入",
    "highlight": "高亮",
    "pulse": "点亮",
    "draw": "描画",
    "split": "拆开",
    "merge": "合并",
}
_ANIMATION_TARGETS = {
    "scene": "整幕画面",
    "visual": "图示区域",
    "title": "标题",
    "display": "画面下方的结论文字",
    "visual-items": "数位分组",
    "grid-items": "100个大格",
    "bar-items": "时间条",
    "choice-items": "选项",
    "list-items": "总结条目",
    "formula": "图中的算式",
    "svg-paths": "图形线条",
    "area-parts": "面积图的两部分",
    "chart-bars": "统计图的柱条",
}
# Built-in entrance of a scene without a plan, for the preview page. The first
# group is animated by HyperFramesCompositionBuilder; every other component
# receives the default plan of timeline._default_animation_plan. Keep these
# sentences in step with those two places: the preview must describe what the
# film really does.
_BUILTIN_ENTRANCE_NOTES = {
    "PlaceValue": "本幕开始0.35秒后，三个数位分组依次淡入（内置入场）",
    "TenThousandGrid": "本幕开始后，100个大格由浅到深依次亮起，随后放大图中的小点依次出现（内置入场）",
    "DailyCountCalendar": "本幕开始0.4秒后，十段时间条从左向右依次展开（内置入场）",
    "Clock": "本幕开始0.35秒后，数字由小放大出现（内置入场）",
    "QuizPrompt": "本幕开始0.5秒后，选项依次淡入（内置入场）",
    "SummaryCard": "本幕开始0.4秒后，总结条目依次从左滑入（内置入场）",
}


def _number(value: Any, default: float) -> float:
    """A plan number for display; anything unreadable falls back to ``default``."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return default
    return float(value)


def _describe_animation(plan: dict[str, Any]) -> str:
    """One plan entry as a plain sentence for the reviewer.

    ``旁白说到“每四个数位分成一级”时 → 依次高亮 数位分组（每个约0.6秒，依次相隔0.6秒）``
    for a text-bound event, ``本幕开始0.35秒后 → 淡入 图中的算式（约0.6秒）`` for an offset
    one. ``依次`` appears only when the plan sets a stagger; a plan without one is
    described plainly even though the engine applies its small default stagger.
    """
    action = plan.get("action", "reveal")
    target = plan.get("target", "visual")
    params = plan.get("params", {})
    params = params if isinstance(params, dict) else {}
    verb = _ANIMATION_VERBS.get(action, str(action))
    stagger = _number(params.get("stagger", 0), 0)
    sequential = action in {"reveal", "highlight", "pulse", "draw"} and stagger > 0
    if sequential:
        verb = "依次" + verb
    what = f"{verb} {_ANIMATION_TARGETS.get(target, str(target))}"
    trigger = plan.get("trigger_text")
    if trigger:
        when = f"旁白说到“{trigger}”时"
    else:
        offset = _number(plan.get("offset_seconds", 0), 0)
        when = "本幕一开始" if offset <= 0 else f"本幕开始{_fmt(offset)}秒后"
    duration = _number(plan.get("duration_seconds", 0.4), 0.4)
    # A sequential event takes duration + stagger x (elements - 1); the element
    # count is not known here, so both numbers are stated for the reviewer.
    pace = f"每个约{_fmt(duration)}秒，依次相隔{_fmt(stagger)}秒" if sequential else f"约{_fmt(duration)}秒"
    return f"{when} → {what}（{pace}）"


def _animation_notes(scene: dict[str, Any]) -> tuple[list[str], bool]:
    """Plain-Chinese animation notes for one scene and whether it has its own plan.

    The truthiness test mirrors ``has_custom_plan`` in the composition builder:
    a scene with a (non-empty) plan gets no built-in entrance, so its notes are
    the plan itself; any other scene is described by its built-in entrance.
    """
    plans = scene.get("animation_plan") or scene.get("visual", {}).get("animation_plan")
    if plans:
        return [_describe_animation(plan) for plan in plans if isinstance(plan, dict)], True
    component = scene.get("visual", {}).get("component", "ConceptCard")
    if component in _BUILTIN_ENTRANCE_NOTES:
        return [_BUILTIN_ENTRANCE_NOTES[component]], False
    # Same resolver as the timeline (it looks at the real markup), so the page describes
    # the default the film really gets: an AreaModel drawn with rectangles has no line to draw.
    from .timeline import _default_animation_plan  # local import: the timeline owns the default plan

    resolved = {(plan.get("action"), plan.get("target")) for plan in _default_animation_plan(scene)}
    if ("draw", "svg-paths") in resolved:
        return ["本幕开始0.35秒后，图形线条像手绘一样依次描出（内置入场）"], False
    if ("reveal", "chart-bars") in resolved:
        return ["本幕开始0.35秒后，柱条依次淡入（内置入场）"], False
    return ["本幕开始0.3秒后，图示区域淡入（内置入场）"], False


def _animation_notes_markup(scene: dict[str, Any]) -> str:
    """Static ``本幕动画`` block of the preview page (never rendered into the film)."""
    notes, has_plan = _animation_notes(scene)
    plan_note = '<p class="plan-note">本幕已指定动画计划，替代组件的内置入场。</p>' if has_plan else ""
    items = "".join(f"<li>{_esc(note)}</li>" for note in notes)
    return f'<section class="animation-notes"><h3>本幕动画</h3><ul>{items}</ul>{plan_note}</section>'


def _visual_markup(scene: dict[str, Any]) -> str:
    visual = scene.get("visual", {})
    component = visual.get("component", "ConceptCard")
    props = visual.get("props", {})
    display = scene.get("narration", {}).get("display_text", "")

    if component == "PlaceValue":
        raw = str(props.get("focus", "100000000"))
        if not re.fullmatch(r"[0-9]{1,12}", raw) or (len(raw) > 1 and raw.startswith("0")):
            raise CompositionError("PlaceValue requires a nonnegative integer of up to 12 digits")
        groups = []
        remaining = raw
        while remaining:
            groups.insert(0, remaining[-4:])
            remaining = remaining[:-4]
        labels = ["个级", "万级", "亿级"]
        markup = []
        for index, value in enumerate(reversed(groups)):
            markup.append(
                f'<div class="number-group"><span class="group-label">{labels[index]}</span>'
                f'<strong class="number-digits">{_esc(value)}</strong></div>'
            )
        markup.reverse()
        caption = " | ".join(groups)
        if raw == "100000000":
            caption += " = 一亿"
        return (
            '<div class="place-value"><div class="place-groups">' + "".join(markup)
            + '</div><div class="number-meaning">从右往左，每四个数位分成一级</div>'
            f'<div class="visual-caption">{_esc(caption)}</div></div>'
        )

    if component in {"DigitTable", "CompareNumbers", "NumberLine", "MathSteps", "UnitExchange"}:
        from .math_visuals import render_math_visual
        return render_math_visual(component, props)

    if component in {"AreaModel", "ArithmeticLongMultiplication", "ArithmeticLongDivision", "GeometryLine", "Angle", "Triangle", "ParallelLines", "BarChart", "MeanModel", "DecimalGrid", "UnitConversion", "FlowDiagram", "BalanceModel", "Protractor", "TriangleAngleSum", "DecimalPlace", "DecimalCompare", "DecimalArithmetic"}:
        from .topic_visuals import render_topic_visual
        return render_topic_visual(component, props)

    if component == "TenThousandGrid":
        expected = {"groups": 100, "items_per_group": 100, "value_per_item": 10000, "total": 100000000}
        if any(props.get(key, value) != value for key, value in expected.items()):
            raise CompositionError("TenThousandGrid represents exactly one hundred million")
        # Each cell carries its meaning from the caption line below the grid
        # ("每个大格代表100万，一共100个大格"); a 100-times repeated 14px label
        # was unreadable on a phone. The `cluster` class stays: the stagger
        # animation and the tests target it.
        clusters = "".join('<div class="cluster"></div>' for _ in range(100))
        dots = "".join('<i class="mini-dot"></i>' for _ in range(100))
        return (
            '<div class="big-number-model"><div class="cluster-area">'
            '<div class="cluster-grid">' + clusters + '</div>'
            '<div class="model-math">100组 × 100万 = 1亿</div>'
            '<div class="visual-caption">每个大格代表100万，一共100个大格</div></div>'
            '<div class="zoom-panel"><div class="zoom-title">放大其中一组</div>'
            '<div class="mini-grid">' + dots + '</div>'
            '<strong>100个小点 = 100万</strong>'
            '<span>每个小点代表1万</span></div></div>'
        )

    if component == "DailyCountCalendar":
        days = int(props.get("days", props.get("value", 10000)))
        years = days / 365
        if days <= 0 or abs(float(props.get("years", years)) - years) > 0.05:
            raise CompositionError("inconsistent days-to-years estimate")
        bars = "".join('<i></i>' for _ in range(10))
        year_label = f"{years:.1f}"
        if not props.get("show_years", True):
            return ('<div class="time-model"><div class="time-number">'
                    f'{days:,}<small>天</small></div><div class="time-bars">{bars}</div>'
                    '<div class="visual-caption">十段等长时间，每段是总天数的十分之一</div></div>')
        return (
            '<div class="time-model"><div class="time-number">'
            f'{_esc(format(days, ","))}<small>天</small></div>'
            '<div class="time-bars">' + bars + '</div>'
            f'<div class="time-equation">{_esc(format(days, ","))}天 ≈ {_esc(year_label)} 年</div>'
            '<div class="visual-caption">按一年365天估算，忽略闰年</div></div>'
        )

    if component == "Clock":
        seconds = int(props.get("seconds", 100000000))
        years = seconds / (365 * 24 * 60 * 60)
        if seconds <= 0 or abs(float(props.get("years", years)) - years) > 0.005:
            raise CompositionError("inconsistent seconds-to-years estimate")
        year_label = f"{years:.2f}"
        return (
            '<div class="clock-model"><div class="clock-number">'
            f'{_esc(format(seconds, ","))}</div><div class="clock-unit">秒</div>'
            f'<div class="clock-result">≈ {_esc(year_label)} 年</div>'
            '<div class="visual-caption">每秒数一个数，连续不停地数</div></div>'
        )

    if component == "QuizPrompt":
        question = _esc(props.get("question", display))
        options = props.get("options", [])
        choices = "".join(f'<span class="quiz-choice">{_esc(item)}</span>' for item in options)
        answer = props.get("answer")
        answer_markup = (
            f'<div class="quiz-answer">答案：{_esc(answer)}</div>' if answer is not None else ""
        )
        return (
            '<div class="quiz-card"><div class="quiz-label">轮到你来想一想</div>'
            f'<div class="quiz-question">{question}</div><div class="quiz-choices">{choices}</div>'
            f'{answer_markup}</div>'
        )

    if component == "SummaryCard":
        items = props.get("items", [])
        rows = "".join(
            f'<li><span>{index:02d}</span>{_esc(item)}</li>'
            for index, item in enumerate(items, start=1)
        )
        return f'<div class="summary-card"><ol>{rows}</ol></div>'

    if component != "ConceptCard":
        raise CompositionError(f"unimplemented mathematical component: {component}")
    return (
        '<div class="concept-visual"><div class="concept-icon">数学探索</div>'
        f'<div class="visual-caption">{_esc(display or component)}</div></div>'
    )



def build_storyboard_preview(
    storyboard: dict[str, Any],
    output_path: Path,
    style_tokens: dict[str, Any] | None = None,
    exercises: list[dict[str, Any]] | None = None,
) -> Path:
    """Create a no-audio HTML review page so visuals can be approved before paid TTS."""
    scenes = storyboard.get("scenes", [])
    if not scenes:
        raise CompositionError("storyboard preview requires at least one scene")
    cards = []
    for index, scene in enumerate(scenes, start=1):
        narration = scene.get("narration", {})
        visual = scene.get("visual", {})
        cards.append(
            '<article class="scene-card">'
            f'<header><span class="scene-number">{index:02d}</span><div><h2>{_esc(scene.get("title", ""))}</h2>'
            f'<p class="objective">{_esc(scene.get("learning_objective", ""))}</p></div>{_pause_badge(scene)}</header>'
            f'<div class="visual-stage">{_visual_markup(scene)}</div>'
            f'<p class="display-text">{_esc(narration.get("display_text", ""))}</p>'
            f'<details><summary>查看本幕旁白</summary><p class="spoken-text">{_esc(narration.get("spoken_text", ""))}</p></details>'
            f'<p class="visual-note">{_esc(visual.get("description", ""))}</p>'
            f'{_animation_notes_markup(scene)}'
            '</article>'
        )
    tokens = style_tokens or {}
    style_id = _esc(tokens.get("style_id", "math-lab-v1"))
    colors = tokens.get("colors", {})
    background = _esc(colors.get("background", "#F5F7FF"))
    primary = _esc(colors.get("primary", "#356AE6"))
    accent = _esc(colors.get("secondary", "#FFC857"))
    ink = _esc(colors.get("text", "#17233B"))
    panel = _esc(colors.get("panel", "#FFFFFF"))
    panel_border = _esc(colors.get("panel_border", "#E3E9F4"))
    muted = _esc(colors.get("muted_text", "#66718A"))
    layout = tokens.get("layout", {})
    panel_radius = str(layout.get("panel_radius", "18px"))
    panel_shadow = str(layout.get("panel_shadow", "0 8px 28px rgba(25,45,90,.05)"))
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?(?:vw|px|rem)", panel_radius):
        panel_radius = "18px"
    if not re.fullmatch(r"[A-Za-z0-9#(),.%\s-]+", panel_shadow):
        panel_shadow = "0 8px 28px rgba(25,45,90,.05)"
    typography = tokens.get("typography", {})
    scale = typography.get("scale", 1.0)
    if not isinstance(scale, (int, float)) or isinstance(scale, bool) or not 0.7 <= scale <= 1.5:
        scale = 1.0
    font = _esc(typography.get("font_family", "Noto Sans SC"))
    style = """
:root{color-scheme:light;--bg:__BG__;--primary:__PRIMARY__;--accent:__ACCENT__;--ink:__INK__;--panel:__PANEL__;--panel-border:__BORDER__;--muted:__MUTED__;--panel-radius:__RADIUS__;--panel-shadow:__SHADOW__;--type-scale:__SCALE__}
*{box-sizing:border-box}
body{margin:0;padding:28px;background:var(--bg);color:var(--ink);font-family:"__FONT__","Noto Sans CJK SC","Microsoft YaHei","PingFang SC",sans-serif}
main{max-width:1180px;margin:0 auto}
h1{font-size:calc(30px * var(--type-scale));margin:0 0 8px}
.lead{color:var(--muted);margin:0 0 24px}
.scene-card{background:var(--panel);border:1px solid var(--panel-border);border-radius:var(--panel-radius);padding:24px;margin:18px 0;box-shadow:var(--panel-shadow)}
.scene-card header{display:flex;align-items:center;gap:16px}
.scene-number{display:grid;place-items:center;width:48px;height:48px;border-radius:50%;background:var(--panel-border);color:var(--primary);font-weight:900}
h2{margin:0;font-size:calc(23px * var(--type-scale))}.objective{margin:4px 0 0;color:var(--muted)}
.pause-badge{flex:none;margin-left:auto;padding:4px 12px;border:2px solid var(--accent);border-radius:10px;background:var(--panel);color:var(--ink);font-size:15px;font-weight:800;white-space:nowrap}
.visual-stage{min-height:290px;margin:20px 0 12px;padding:24px;border-radius:var(--panel-radius);border:1px solid var(--panel-border);background:var(--panel);display:flex;align-items:center;justify-content:center;overflow:hidden}
.display-text{font-size:calc(26px * var(--type-scale));font-weight:900;color:var(--primary);text-align:center}
details{margin-top:12px}summary{cursor:pointer;font-weight:800;color:var(--primary)}
.spoken-text{line-height:1.8;background:var(--panel-border);padding:14px;border-radius:var(--panel-radius)}
.visual-note{font-size:14px;color:var(--muted)}
.animation-notes{margin:12px 0 0;padding:12px 16px;border-left:3px solid var(--primary);background:var(--panel);border-radius:var(--panel-radius)}
.animation-notes h3{margin:0 0 6px;font-size:15px;color:var(--primary)}
.animation-notes ul{margin:0;padding-left:1.3em;line-height:1.75;font-size:15px}
.animation-notes .plan-note{margin:8px 0 0;font-size:13px;color:var(--muted)}
.place-value,.big-number-model,.time-model,.quiz-card,.summary-card{width:100%;display:flex;flex-direction:column;align-items:center;gap:14px}
.place-groups{display:flex;align-items:stretch;justify-content:center;gap:14px;flex-wrap:wrap}
.number-group{min-width:150px;padding:18px;border-radius:var(--panel-radius);background:var(--panel-border);display:flex;flex-direction:column;gap:8px;text-align:center}
.group-label{font-size:16px;color:var(--muted);font-weight:700}
.number-digits{font-size:42px;letter-spacing:.12em;color:var(--primary);font-weight:900}
.number-meaning{font-size:20px;font-weight:750}
.visual-caption{font-size:16px;color:var(--muted);text-align:center}
.big-number-model{flex-direction:row;justify-content:center;gap:30px;flex-wrap:wrap}
.cluster-area{display:flex;flex-direction:column;align-items:center;gap:12px}
.cluster-grid{display:grid;grid-template-columns:repeat(10,minmax(32px,48px));gap:4px}
.cluster{height:32px;border-radius:5px;background:var(--primary)}
.model-math{font-size:24px;font-weight:900}
.zoom-panel{min-width:190px;padding:18px;border:2px solid var(--panel-border);border-radius:var(--panel-radius);background:var(--panel);display:flex;flex-direction:column;align-items:center;gap:10px}
.zoom-title{font-size:16px;font-weight:800;color:var(--muted)}
.mini-grid{display:grid;grid-template-columns:repeat(10,8px);gap:3px;padding:10px;background:var(--panel-border);border-radius:var(--panel-radius)}
.mini-dot{width:8px;height:8px;border-radius:50%;background:var(--accent)}
.zoom-panel strong{font-size:18px;color:var(--primary)}.zoom-panel span{font-size:14px;color:var(--muted)}
.time-number{font-size:60px;font-weight:900;color:var(--primary)}.time-number small{font-size:22px;margin-left:8px}
.time-bars{display:grid;grid-template-columns:repeat(10,42px);gap:6px}.time-bars i{height:20px;border-radius:5px;background:var(--primary)}
.time-equation{font-size:26px;font-weight:850}
.clock-model{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:center;gap:12px;color:var(--primary)}
.clock-number{font-size:56px;font-weight:900}.clock-unit{font-size:24px;font-weight:800}
.clock-result{width:100%;font-size:32px;font-weight:900;color:var(--ink);text-align:center}
.quiz-card{padding:12px}.quiz-label{font-size:17px;color:var(--primary);font-weight:900}
.quiz-question{font-size:28px;line-height:1.4;font-weight:850;text-align:center}
.quiz-choices{display:flex;justify-content:center;gap:14px;flex-wrap:wrap}
.quiz-choice{padding:10px 18px;border-radius:var(--panel-radius);background:var(--panel-border);color:var(--primary);font-size:18px;font-weight:850}
.quiz-answer{font-size:20px;color:var(--accent);font-weight:900}
.summary-card ol{list-style:none;padding:0;margin:0;display:grid;gap:12px}
.summary-card li{display:flex;align-items:center;gap:14px;font-size:22px;font-weight:800}
.summary-card li span{display:grid;place-items:center;width:34px;height:34px;border-radius:50%;background:var(--panel-border);color:var(--primary);font-size:15px}
.practice{background:var(--panel);border:1px solid var(--panel-border);border-radius:var(--panel-radius);box-shadow:var(--panel-shadow)}
body[data-style-id="marker-sketch-v1"]{background-image:radial-gradient(rgba(38,54,74,.035) .6px,transparent .6px);background-size:6px 6px}
body[data-style-id="marker-sketch-v1"] .scene-card{box-shadow:2px 3px 0 rgba(80,65,42,.08)}
body[data-style-id="marker-sketch-v1"] .visual-stage{border:2px solid var(--panel-border);box-shadow:2px 3px 0 rgba(80,65,42,.08)}
body[data-style-id="marker-sketch-v1"] .visual-stage svg{stroke-linecap:round;stroke-linejoin:round;filter:drop-shadow(1px 1px 0 rgba(38,54,74,.10))}
body[data-style-id="marker-sketch-v1"] .visual-stage{border-radius:8px 12px 10px 9px}
body[data-style-id="marker-sketch-v1"] .number-group,body[data-style-id="marker-sketch-v1"] .quiz-choice{background:var(--panel);border:2px solid var(--primary);border-radius:8px 11px 9px 10px;box-shadow:1px 2px 0 rgba(80,65,42,.08)}
body[data-style-id="marker-sketch-v1"] .cluster{background:var(--panel);border:2px solid var(--primary);border-radius:4px 5px 4px 5px}
body[data-style-id="marker-sketch-v1"] .time-bars i{background:var(--panel);border:2px solid var(--primary)}
body[data-style-id="marker-sketch-v1"] .zoom-panel{border-color:var(--primary);border-radius:8px 12px 10px 9px;box-shadow:1px 2px 0 rgba(80,65,42,.08)}
body[data-style-id="marker-sketch-v1"] .mini-grid{background:var(--panel);border:1.5px solid var(--panel-border)}
body[data-style-id="marker-sketch-v1"] .scene-number{background:var(--panel);border:2px solid var(--primary)}
body[data-style-id="marker-sketch-v1"] .display-text{text-decoration:underline wavy var(--accent);text-decoration-thickness:2px;text-underline-offset:6px}
body[data-style-id="marker-sketch-v1"] .spoken-text{background:var(--panel);border-left:3px solid var(--accent)}
body[data-style-id="marker-sketch-v1"] .summary-card li span{background:var(--panel);border:1.5px solid var(--primary)}
body[data-style-id="children-illustration-v1"] .scene-card,body[data-style-id="children-illustration-v1"] .visual-stage{border-radius:24px}
body[data-style-id="chalkboard-v1"]{background:#21483d;color:#e1e9df}
body[data-style-id="chalkboard-v1"] .scene-card,body[data-style-id="chalkboard-v1"] .practice{background:#21483d;border-color:#42685a;color:#e1e9df}
body[data-style-id="chalkboard-v1"] .visual-stage{background:#21483d;border-color:#42685a}
body[data-style-id="chalkboard-v1"] .number-group{background:#2b5548}
body[data-style-id="math-visualization-v1"]{background:#142337;color:#e1e8f5}
body[data-style-id="math-visualization-v1"] .scene-card,body[data-style-id="math-visualization-v1"] .practice{background:#1b2f4a;border-color:#365074;color:#e1e8f5}
body[data-style-id="math-visualization-v1"] .visual-stage{background:radial-gradient(circle at 50% 45%,#233a5a 0%,var(--panel) 72%);border-color:#365074}
@media(max-width:700px){body{padding:12px}.scene-card{padding:16px}.visual-stage{padding:12px}.cluster-grid{grid-template-columns:repeat(10,minmax(18px,1fr))}.cluster{height:24px}.number-digits{font-size:30px}.quiz-question{font-size:21px}.display-text{font-size:21px}}
""".replace("__BG__", background).replace("__PRIMARY__", primary).replace("__ACCENT__", accent).replace("__INK__", ink).replace("__PANEL__", panel).replace("__BORDER__", panel_border).replace("__MUTED__", muted).replace("__RADIUS__", panel_radius).replace("__SHADOW__", panel_shadow).replace("__SCALE__", str(scale)).replace("__FONT__", font)
    learning_header = ""
    learning_footer = ""
    heading = _esc(storyboard.get("title", storyboard.get("project_id", "EduMotion")))
    lead = "无音频分镜预览：审核数学图示、画面与旁白。"
    if exercises is not None:
        from .learning_preview import learning_controls
        learning_header, learning_footer = learning_controls(exercises)
        lead = "学习预览 · 观察图形，读懂讲解，自己完成挑战。此版未配音，尚待教学审核。"
        cards = [card.replace("<details>", "<details open>") for card in cards]
        style += """
body{padding:24px 16px}.scene-card[hidden],.practice[hidden]{display:none}
.navbar{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:18px 0;flex-wrap:wrap}
.navbar button,.practice button{font:inherit;color:var(--ink);background:white;border:1px solid #c9d6ed;border-radius:12px;padding:12px 18px;cursor:pointer}
.navbar button:disabled{opacity:.4;cursor:default}.navbar button:focus-visible,.practice button:focus-visible{outline:3px solid #d58a00}
.practice button{display:block;text-align:left;margin:8px 0;width:100%}
.practice button[aria-pressed=true]{outline:3px solid var(--primary)}
.practice{background:white;border:1px solid #dce5f4;padding:22px;border-radius:18px;margin:18px 0}
.practice fieldset{border:0;border-top:1px solid #dce5f4;margin:20px 0;padding:14px 0 0;min-width:0}
.practice legend{font-weight:800;padding:0 4px}.feedback{min-height:1.6em;line-height:1.5}
.visual-stage{min-height:230px}.visual-stage svg{max-width:100%;height:auto}
.cluster-area{max-width:100%}.cluster-grid{grid-template-columns:repeat(10,minmax(0,1fr));width:min(480px,100%)}
.time-bars{grid-template-columns:repeat(10,minmax(0,1fr));width:min(480px,100%)}
@media(max-width:700px){.number-group{min-width:84px;padding:10px}.number-digits{font-size:24px}.place-groups{gap:6px}.visual-stage{min-height:150px}.time-number,.clock-number{font-size:36px}.time-equation{font-size:20px}.model-math{font-size:18px}.scene-card h2{font-size:20px}.summary-card li{font-size:17px}.clock-result{font-size:24px}.pause-badge{font-size:13px;padding:3px 8px}}
"""
    document = (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{_esc(storyboard.get("project_id", "EduMotion"))} · 分镜预览</title>'
        f'<style>{style}</style></head><body data-style-id="{style_id}"><main>'
        f'<h1>{heading} · {"学习预览" if exercises is not None else "分镜视觉预览"}</h1>'
        f'<p class="lead">{_esc(lead)}</p>'
        + learning_header + "".join(cards) + learning_footer
        + '</main></body></html>'
    )
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(document, encoding="utf-8")
    return target


class HyperFramesCompositionBuilder:
    """Build a local, seekable HyperFrames composition from approved artifacts."""

    HYPERFRAMES_VERSION = "0.10.13"
    GSAP_VERSION = "3.13.0"

    # "objective" is deliberately absent: the film renders no learning
    # objective, so an event that targets it fails loudly at compose time
    # instead of animating nothing.
    TARGET_SELECTORS = {
        "scene": "",
        "visual": ".visual-stage",
        "title": "h1",
        "display": ".display-text",
        "visual-items": ".visual-stage .number-group",
        "grid-items": ".visual-stage .cluster",
        "bar-items": ".visual-stage .time-bars i",
        "choice-items": ".visual-stage .quiz-choice",
        "list-items": ".visual-stage .summary-card li",
        "formula": ".visual-stage .model-math, .visual-stage .time-equation, .visual-stage .clock-number",
        "svg-paths": ".visual-stage svg path, .visual-stage svg line, .visual-stage svg polygon, .visual-stage svg polyline",
        "area-parts": ".visual-stage",
        "chart-bars": ".visual-stage .bar",
    }

    @classmethod
    def _target_present(cls, target: str, action: str, markup: str) -> bool:
        """Whether the whitelist selector for ``target`` matches anything in ``markup``.

        GSAP animates nothing when a selector matches no element and HyperFrames
        reports no error, so a plan that targets, say, ``formula`` in a scene
        without a formula would promise an animation the film never shows. The
        test is derived from the same selector table the GSAP is generated from.
        """
        if target == "scene":
            return True
        classes: set[str] = set()
        for value in re.findall(r'class="([^"]*)"', markup):
            classes.update(value.split())
        tags = set(re.findall(r"<([A-Za-z][A-Za-z0-9]*)", markup))
        if action in {"split", "merge"}:
            return {"area-part-left", "area-part-right"} <= classes
        for alternative in cls.TARGET_SELECTORS[target].split(","):
            tokens = alternative.split()
            if tokens and all(
                (token[1:] in classes) if token.startswith(".") else (token in tags)
                for token in tokens
            ):
                return True
        return False

    def build(
        self,
        project_dir: Path,
        storyboard: dict[str, Any],
        timeline: dict[str, Any],
        voice_audio: Path,
        style_tokens: dict[str, Any] | None = None,
        font_file: Path | None = None,
        resolution: dict[str, int] | None = None,
    ) -> Path:
        project_dir = Path(project_dir).resolve()
        scenes = storyboard.get("scenes", [])
        timed_scenes = timeline.get("scenes", [])
        if not scenes or len(scenes) != len(timed_scenes):
            raise CompositionError("storyboard and timeline must contain the same non-zero number of scenes")
        voice_audio = Path(voice_audio)
        if not voice_audio.is_file() or voice_audio.stat().st_size == 0:
            raise CompositionError("a non-empty narration MP3 is required to build the composition")
        project_dir.mkdir(parents=True, exist_ok=True)
        assets = project_dir / "assets"
        assets.mkdir(exist_ok=True)
        shutil.copy2(voice_audio, assets / "voiceover.mp3")

        tokens = style_tokens or {}
        style_id = tokens.get("style_id", "math-lab-v1")
        if style_id not in {"math-lab-v1", "marker-sketch-v1", "math-visualization-v1", "children-illustration-v1", "chalkboard-v1"}:
            raise CompositionError(f"unsupported visual style: {style_id}")
        colors = tokens.get("colors", {})
        background = colors.get("background", "#F5F7FF")
        primary = colors.get("primary", "#356AE6")
        accent = colors.get("secondary", "#FFC857")
        text_color = colors.get("text", "#17233B")
        panel = colors.get("panel", "#FFFFFF")
        panel_border = colors.get("panel_border", "#E3E9F4")
        caption_background = colors.get("caption_background", "rgba(23,35,59,.88)")
        muted_text = colors.get("muted_text", "#5D6981")
        layout_tokens = tokens.get("layout", {})
        panel_radius = str(layout_tokens.get("panel_radius", "2.2vw"))
        panel_shadow = str(layout_tokens.get("panel_shadow", "0 1.2vw 3vw rgba(40,70,130,.10)"))
        type_scale = float(tokens.get("typography", {}).get("scale", 1.0))
        # Same validation as build_storyboard_preview. The patterns are raw strings:
        # a decimal radius ("0.8vw") and a spaced shadow must pass, otherwise the
        # style tokens were silently replaced by the math-lab defaults.
        if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?(?:vw|px|rem)", panel_radius):
            panel_radius = "2.2vw"
        if not re.fullmatch(r"[A-Za-z0-9#(),.%\s-]+", panel_shadow):
            panel_shadow = "0 1.2vw 3vw rgba(40,70,130,.10)"
        if not 0.7 <= type_scale <= 1.5:
            type_scale = 1.0
        font_family = "sans-serif"
        font_css = ""
        if font_file:
            font_file = Path(font_file)
            if not font_file.is_file():
                raise CompositionError(f"font file does not exist: {font_file}")
            font_dir = assets / "fonts"
            font_dir.mkdir(exist_ok=True)
            shutil.copy2(font_file, font_dir / font_file.name)
            font_formats = {".woff2": "woff2", ".woff": "woff", ".ttf": "truetype",
                            ".otf": "opentype", ".ttc": "collection"}
            font_format = font_formats.get(font_file.suffix.lower())
            if font_format is None:
                raise CompositionError("font file must be WOFF2, WOFF, TTF, OTF, or TTC")
            font_css = (
                "@font-face{font-family:'EduMotionCJK';"
                f"src:url('assets/fonts/{_esc(font_file.name)}') format('{font_format}');"
                "font-style:normal;font-weight:400;font-display:block;}"
            )
            font_family = "EduMotionCJK"

        duration = float(timeline["total_duration_seconds"])
        resolution = resolution or {}
        width = int(resolution.get("width", 1920))
        height = int(resolution.get("height", 1080))
        fps = int(timeline.get("fps", resolution.get("fps", 30)))
        if width < 320 or height < 240 or fps < 1 or fps > 120:
            raise CompositionError("invalid output resolution or frame rate")
        scene_markup = []
        root_animation_lines = []
        scene_animation_lines: dict[str, list[str]] = {}
        scene_documents: dict[str, str] = {}
        scene_composition_ids: dict[str, str] = {}
        scene_element_ids: dict[str, str] = {}
        scene_start_times: dict[str, float] = {}
        scene_durations: dict[str, float] = {}
        for index, (scene, timed) in enumerate(zip(scenes, timed_scenes, strict=True), start=1):
            scene_id = _slug(str(timed["scene_id"]))
            element_id = f"scene-{index:03d}-{scene_id}"
            composition_id = f"scene-comp-{index:03d}"
            source_scene_id = str(timed["scene_id"])
            scene_element_ids[source_scene_id] = element_id
            scene_composition_ids[source_scene_id] = composition_id
            start = float(timed["start_seconds"])
            end = float(timed["end_seconds"])
            scene_start_times[source_scene_id] = start
            scene_durations[source_scene_id] = end - start
            scene_lines: list[str] = []
            if start < 0 or end <= start or end > duration + 0.25:
                raise CompositionError(f"invalid scene timing for {scene_id}")
            title = scene.get("title", timed.get("title", ""))
            display_text = scene.get("narration", {}).get("display_text", "")
            # learning_objective is reviewer metadata: it stays on the storyboard
            # preview page and is deliberately not rendered into the film.
            scene_documents[composition_id] = (
                f'<section id="{element_id}" class="scene">'
                f'<div class="scene-kicker">EDUMOTION · 第 {index:02d} 幕</div>'
                f'<h1>{_esc(title)}</h1>'
                f'<div class="visual-stage">{_visual_markup(scene)}</div>'
                f'<div class="display-text">{_esc(display_text)}</div>'
                '</section>'
            )
            scene_markup.append(
                f'<div id="host-{index:03d}" class="clip scene-host" data-composition-id="{composition_id}" '
                f'data-composition-src="compositions/{composition_id}.html" data-start="{_fmt(start)}" '
                f'data-duration="{_fmt(end - start)}" data-track-index="0" '
                f'data-width="{width}" data-height="{height}"></div>'
            )
            component = scene.get("visual", {}).get("component")
            has_custom_plan = bool(scene.get("animation_plan") or scene.get("visual", {}).get("animation_plan"))
            if not has_custom_plan and component == "PlaceValue":
                scene_lines.append(
                    f'tl.fromTo("#{element_id} .number-group",{{opacity:0,y:16}},'
                    f'{{opacity:1,y:0,duration:0.35,stagger:0.18,ease:"power2.out"}},'
                    f'{_fmt(0.35)});'
                )
            elif not has_custom_plan and component == "TenThousandGrid":
                scene_lines.append(
                    f'tl.fromTo("#{element_id} .cluster",{{opacity:0.18,scale:0.82}},'
                    f'{{opacity:1,scale:1,duration:0.24,stagger:0.006,ease:"back.out(1.2)"}},'
                    f'{_fmt(0.35)});'
                    f'tl.fromTo("#{element_id} .mini-dot",{{opacity:0,scale:0}},'
                    f'{{opacity:1,scale:1,duration:0.16,stagger:0.008,ease:"back.out(1.6)"}},'
                    f'{_fmt(0.55)});'
                )
            elif not has_custom_plan and component == "DailyCountCalendar":
                scene_lines.append(
                    f'tl.fromTo("#{element_id} .time-bars i",{{scaleX:0,transformOrigin:"left center"}},'
                    f'{{scaleX:1,duration:0.32,stagger:0.08,ease:"power2.out"}},'
                    f'{_fmt(0.4)});'
                )
            elif not has_custom_plan and component == "Clock":
                scene_lines.append(
                    f'tl.fromTo("#{element_id} .clock-number",{{scale:0.88,opacity:0}},'
                    f'{{scale:1,opacity:1,duration:0.55,ease:"back.out(1.5)"}},'
                    f'{_fmt(0.35)});'
                )
            elif not has_custom_plan and component == "QuizPrompt":
                scene_lines.append(
                    f'tl.fromTo("#{element_id} .quiz-choice",{{opacity:0,y:12}},'
                    f'{{opacity:1,y:0,duration:0.28,stagger:0.16,ease:"power2.out"}},'
                    f'{_fmt(0.5)});'
                )
            elif not has_custom_plan and component == "SummaryCard":
                scene_lines.append(
                    f'tl.fromTo("#{element_id} .summary-card li",{{opacity:0,x:-16}},'
                    f'{{opacity:1,x:0,duration:0.35,stagger:0.28,ease:"power2.out"}},'
                    f'{_fmt(0.4)});'
                )
            scene_animation_lines[composition_id] = scene_lines

        target_selectors = self.TARGET_SELECTORS
        for event in timeline.get("animation_events", []):
            source_scene_id = str(event.get("scene_id"))
            element_id = scene_element_ids.get(source_scene_id)
            composition_id = scene_composition_ids.get(source_scene_id)
            if not element_id or not composition_id:
                raise CompositionError(f"animation references unknown scene: {event.get('scene_id')}")
            scene_lines = scene_animation_lines[composition_id]
            target = event.get("target")
            action = event.get("action")
            if target not in target_selectors or action not in {"reveal", "highlight", "pulse", "draw", "split", "merge"}:
                raise CompositionError("animation event has an unsupported target or action")
            # Checked against the whole scene document, not only the component:
            # every whitelist selector lives under .visual-stage, and the title
            # and display targets live outside it.
            if not self._target_present(target, action, scene_documents[composition_id]):
                raise CompositionError(
                    f"animation target {target} matches nothing in scene {source_scene_id}; "
                    "the film would not show it"
                )
            # Every alternative of a multi-part selector ("formula", "svg-paths")
            # gets the scene id: a bare ".visual-stage .time-equation" would also
            # reach the same class in any other scene that shares the document.
            if target_selectors[target]:
                selector = ", ".join(
                    f"#{element_id} {alternative.strip()}"
                    for alternative in target_selectors[target].split(",")
                )
            else:
                selector = f"#{element_id}"
            start = _fmt(float(event["start_seconds"]) - scene_start_times[source_scene_id])
            event_duration = _fmt(float(event["duration_seconds"]))
            easing = event.get("easing", "power2.out")
            if easing not in {"power1.out", "power2.out", "power3.out", "back.out(1.2)", "back.out(1.5)"}:
                raise CompositionError("animation event has an unsupported easing")
            params = event.get("params", {})
            distance = min(240, max(0, float(params.get("distance", 36))))
            scale = min(1.5, max(0.5, float(params.get("scale", 1.06))))
            stagger = min(1, max(0, float(params.get("stagger", 0.06))))
            color = params.get("color", "#FFC857")
            if not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(color)):
                raise CompositionError("animation event color must be a six-digit hex color")
            if action == "reveal":
                scene_lines.append(
                    f'tl.fromTo("{selector}",{{opacity:0,y:{_fmt(distance/2)}}},'
                    f'{{opacity:1,y:0,duration:{event_duration},stagger:{_fmt(stagger)},ease:"{easing}"}},{start});'
                )
            elif action == "highlight":
                # Amber halo plus a slight scale-up, then back to rest. Both tweens
                # carry the stagger so every element holds for the whole duration and
                # hands over to the next one; an un-staggered reset used to cut the
                # later elements short and leave any element whose delay reached past
                # the duration highlighted for the rest of the scene. The halo fades
                # back to a zero drop-shadow rather than to "none": GSAP cannot
                # interpolate a complex string to "none" and would switch the glow off
                # in a single frame while the scale was still easing back.
                release = _fmt(
                    float(event["start_seconds"]) - scene_start_times[source_scene_id]
                    + float(event["duration_seconds"])
                )
                scene_lines.append(
                    f'tl.to("{selector}",{{scale:{_fmt(scale)},filter:"drop-shadow(0 0 14px {color})",'
                    f'duration:{event_duration},stagger:{_fmt(stagger)},ease:"{easing}"}},{start});'
                    f'tl.to("{selector}",{{scale:1,filter:"drop-shadow(0 0 0px rgba(0,0,0,0))",'
                    f'duration:0.2,stagger:{_fmt(stagger)},ease:"power1.out"}},{release});'
                )
            elif action == "pulse":
                # The from-state (slightly small and dim) is applied from the
                # start of the scene, so a pulse on a grid reads as cells waiting
                # to be lit; the stagger walks the light across them.
                scene_lines.append(
                    f'tl.fromTo("{selector}",{{scale:0.88,opacity:0.55}},'
                    f'{{scale:1,opacity:1,duration:{event_duration},stagger:{_fmt(stagger)},ease:"{easing}"}},{start});'
                )
            elif action == "draw":
                scene_lines.append(
                    f'tl.fromTo("{selector}",{{strokeDasharray:"100%",strokeDashoffset:"100%",fillOpacity:0}},'
                    f'{{strokeDashoffset:0,fillOpacity:1,duration:{event_duration},stagger:{_fmt(stagger)},ease:"{easing}"}},{start});'
                )
            elif action == "split":
                scene_lines.append(
                    f'tl.to("#{element_id} .area-part-left",{{x:-{_fmt(distance)},duration:{event_duration},ease:"{easing}"}},{start});'
                    f'tl.to("#{element_id} .area-part-right",{{x:{_fmt(distance)},duration:{event_duration},ease:"{easing}"}},{start});'
                )
            elif action == "merge":
                scene_lines.append(
                    f'tl.to("#{element_id} .area-part-left",{{x:0,duration:{event_duration},ease:"{easing}"}},{start});'
                    f'tl.to("#{element_id} .area-part-right",{{x:0,duration:{event_duration},ease:"{easing}"}},{start});'
                )

        compositions_dir = project_dir / "compositions"
        compositions_dir.mkdir(parents=True, exist_ok=True)
        for source_scene_id, composition_id in scene_composition_ids.items():
            child_duration = _fmt(scene_durations[source_scene_id])
            child_root = (
                f'<div id="{composition_id}-root" class="scene-composition" '
                f'data-composition-id="{composition_id}" data-width="{width}" data-height="{height}" '
                f'data-duration="{child_duration}">'
                f'{scene_documents[composition_id]}'
                '<script>window.__timelines=window.__timelines||{};'
                'const tl=gsap.timeline({paused:true});'
                + "".join(scene_animation_lines[composition_id])
                + f'window.__timelines["{composition_id}"]=tl;</script></div>'
            )
            child_html = f'<template id="{composition_id}-template">{child_root}</template>'
            (compositions_dir / f"{composition_id}.html").write_text(child_html, encoding="utf-8")

        # Each caption stays on screen until the next one starts, so punctuation
        # pauses no longer blank the caption line. A caption never extends past
        # the end of the scene it belongs to; the last one keeps its own end.
        cues = [
            cue for cue in timeline.get("captions", [])
            if float(cue["end_seconds"]) > float(cue["start_seconds"])
        ]
        caption_markup = []
        for index, cue in enumerate(cues, start=1):
            start = float(cue["start_seconds"])
            end = float(cue["end_seconds"])
            if index < len(cues):
                hold_until = float(cues[index]["start_seconds"])
                scene_end = next(
                    (offset + scene_durations[scene_id] for scene_id, offset in scene_start_times.items()
                     if offset <= start < offset + scene_durations[scene_id]),
                    None,
                )
                if scene_end is not None:
                    hold_until = min(hold_until, scene_end)
                end = max(end, hold_until)
            caption_id = f"caption-{index:04d}"
            # Full-width clip for positioning; the inner span hugs the text so
            # the caption box is only as wide as the line it shows. The clip
            # itself only animates opacity (HyperFrames lint), the slide is on
            # the child span.
            caption_markup.append(
                f'<div id="{caption_id}" class="clip caption" data-start="{_fmt(start)}" '
                f'data-duration="{_fmt(end - start)}" data-track-index="2">'
                f'<span class="caption-text">{_esc(cue["text"])}</span></div>'
            )
            root_animation_lines.append(
                f'tl.fromTo("#{caption_id}",{{opacity:0}},'
                f'{{opacity:1,duration:0.12,ease:"power1.out"}},{_fmt(start)});'
                f'tl.fromTo("#{caption_id} .caption-text",{{y:12}},'
                f'{{y:0,duration:0.12,ease:"power1.out"}},{_fmt(start)});'
            )

        # HyperFrames derives render duration from the root GSAP timeline. Scene
        # clip metadata alone is not enough: an empty root timeline can render as
        # the renderer's 0.5s fallback and cut every scene off. A no-op clock tween
        # keeps the root timeline alive for the full editorial duration.
        root_animation_lines.append(
            f'const durationClock={{value:0}};tl.to(durationClock,'
            f'{{value:1,duration:{_fmt(duration)},ease:"none"}},0);'
        )

        html_doc = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_esc(storyboard.get("project_id", "EduMotion"))}</title>
<style>
{font_css}
/* Layout: a scene is a flex column (kicker, title, visual stage, display
   line). The stage takes all the height left between the title and the
   display line (flex:1 1 0; min-height:0) instead of a fixed percentage, and
   the bottom padding reserves the caption band. Component sizes are in vw/vh
   so they scale with the frame at any 16:9 resolution. Nothing is clipped
   with overflow:hidden: a component that does not fit shows up as a
   HyperFrames check error rather than being silently cut. */
:root{{--bg:{_esc(background)};--primary:{_esc(primary)};--accent:{_esc(accent)};--ink:{_esc(text_color)};--panel:{_esc(panel)};--panel-border:{_esc(panel_border)};--caption-bg:{_esc(caption_background)};--muted:{_esc(muted_text)};--panel-radius:{_esc(panel_radius)};--panel-shadow:{_esc(panel_shadow)};--type-scale:{_fmt(type_scale)};}}
*{{box-sizing:border-box}}
html,body{{margin:0;width:100%;height:100%;overflow:hidden;background:var(--bg);color:var(--ink);font-family:"{_esc(font_family)}",sans-serif}}
#root{{position:relative;width:100%;height:100%;overflow:hidden;background:var(--bg)}}
 .scene-host{{position:absolute;inset:0;width:100%;height:100%}}
.scene-composition{{position:relative;width:100%;height:100%;overflow:hidden;background:var(--bg);color:var(--ink);font-family:"{_esc(font_family)}",sans-serif}}
.scene{{position:relative;width:100%;height:100%;padding:7vh 8% 18vh;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;opacity:1}}
 .scene-kicker{{font-size:1.6vw;letter-spacing:.16em;color:var(--primary);font-weight:800;margin-bottom:2.1vh}}
h1{{font-size:calc(4.1vw * var(--type-scale));line-height:1.15;margin:0 0 2.4vh;font-weight:850;letter-spacing:.02em}}
.visual-stage{{width:88%;flex:1 1 0;min-height:0;display:flex;align-items:center;justify-content:center;border-radius:var(--panel-radius);background:var(--panel);border:1px solid var(--panel-border);box-shadow:var(--panel-shadow);padding:2.2vw}}
.display-text{{font-size:calc(2.8vw * var(--type-scale));line-height:1.35;font-weight:800;color:var(--primary);max-width:88%;margin-top:2.4vh}}
.place-value,.big-number-model,.time-model,.quiz-card,.summary-card{{width:100%;display:flex;flex-direction:column;align-items:center;gap:1.2vh}}
.place-groups{{display:flex;align-items:stretch;justify-content:center;gap:1vw}}
.number-group{{min-width:10vw;padding:1vw 1.2vw;border-radius:1vw;background:var(--panel-border);display:flex;flex-direction:column;gap:.8vh}}
.group-label{{font-size:1.6vw;color:var(--muted);font-weight:700}}
.number-digits{{font-size:3.6vw;letter-spacing:.12em;color:var(--primary);font-weight:900}}
.number-meaning{{font-size:1.7vw;color:var(--ink);font-weight:750}}
.visual-caption{{font-size:1.6vw;color:var(--muted);margin-top:.5vh}}
.big-number-model{{flex-direction:row;justify-content:center;gap:2.5vw}}
.cluster-area{{display:flex;flex-direction:column;align-items:center;gap:.8vh}}
.cluster-grid{{display:grid;grid-template-columns:repeat(10,3.4vw);gap:.22vw}}
.cluster{{height:1.4vw;border-radius:.28vw;background:var(--primary)}}
.model-math{{font-size:2vw;font-weight:900;color:var(--ink)}}
.zoom-panel{{min-width:14vw;padding:1.2vw;border:2px solid var(--panel-border);border-radius:1vw;background:var(--panel);display:flex;flex-direction:column;align-items:center;gap:.8vh}}
.zoom-title{{font-size:1.6vw;font-weight:800;color:var(--muted)}}
.mini-grid{{display:grid;grid-template-columns:repeat(10,.42vw);gap:.13vw;padding:.5vw;background:var(--panel-border);border-radius:.5vw}}
.mini-dot{{width:.42vw;height:.42vw;border-radius:50%;background:var(--accent)}}
.zoom-panel strong{{font-size:1.5vw;color:var(--primary)}}
.zoom-panel span{{font-size:1.6vw;color:var(--muted)}}
.time-number{{font-size:5vw;font-weight:900;color:var(--primary);line-height:1}}
.time-number small{{font-size:1.8vw;margin-left:.5vw}}
.time-bars{{display:grid;grid-template-columns:repeat(10,4.2vw);gap:.45vw}}
.time-bars i{{height:2vw;border-radius:.35vw;background:var(--primary)}}
.time-equation{{font-size:2.1vw;font-weight:850;color:var(--ink)}}
.clock-model{{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:center;gap:.8vw;color:var(--primary)}}
.clock-number{{font-size:4.2vw;font-weight:900}}
.clock-unit{{font-size:1.8vw;font-weight:800}}
.clock-result{{width:100%;font-size:2.4vw;font-weight:900;color:var(--ink)}}
.quiz-card{{padding:1vw 2vw}}
.quiz-label{{font-size:1.5vw;color:var(--primary);font-weight:900;letter-spacing:.12em}}
.quiz-question{{font-size:2.4vw;line-height:1.35;font-weight:850;max-width:90%}}
.quiz-choices{{display:flex;justify-content:center;gap:1.2vw;flex-wrap:wrap}}
.quiz-choice{{padding:.8vw 1.5vw;border-radius:1vw;background:var(--panel-border);color:var(--primary);font-size:1.6vw;font-weight:850}}
.quiz-answer{{font-size:1.8vw;color:#16865c;font-weight:900}}
.summary-card ol{{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:1fr;gap:1.1vh;text-align:left}}
.summary-card li{{display:flex;align-items:center;gap:1vw;font-size:1.8vw;font-weight:800}}
.summary-card li span{{display:grid;place-items:center;width:2.7vw;height:2.7vw;border-radius:50%;background:var(--panel-border);color:var(--primary);font-size:1.5vw}}
.concept-visual{{display:flex;flex-direction:column;align-items:center;gap:1.5vh}}
.concept-icon{{font-size:3vw;font-weight:900;color:var(--primary)}}
[data-style-id="math-lab-v1"] .group-label{{color:#4B5A73!important}}
[data-style-id="marker-sketch-v1"] .group-label{{color:#4F4A42!important}}
[data-style-id="math-visualization-v1"] .group-label{{color:#E1E8F5!important}}
[data-style-id="children-illustration-v1"] .group-label{{color:#5C4B53!important}}
[data-style-id="chalkboard-v1"] .group-label{{color:#E1E9DF!important}}
/* marker-sketch-v1: paper ground, dark grey-blue marker outlines, slightly
   uneven corners, amber for the one emphasis per shot. Same language for every
   component (number groups, quiz choices, grid cells, time bars, zoom panel)
   and for the caption: a light paper note with a narrow amber bar, never a
   full-width dark subtitle box. */
[data-style-id="marker-sketch-v1"] .visual-stage{{background:var(--panel);border:2px solid var(--panel-border);border-radius:.65vw .9vw .7vw .8vw;box-shadow:2px 3px 0 rgba(80,65,42,.08)}}
[data-style-id="marker-sketch-v1"] .visual-stage svg{{stroke-linecap:round;stroke-linejoin:round;filter:drop-shadow(1px 1px 0 rgba(38,54,74,.10))}}
[data-style-id="marker-sketch-v1"] .scene-kicker{{letter-spacing:.12em}}
[data-style-id="marker-sketch-v1"] .number-group,[data-style-id="marker-sketch-v1"] .quiz-choice{{background:var(--panel);border:2px solid var(--primary);border-radius:.65vw .9vw .7vw .8vw;box-shadow:1px 2px 0 rgba(80,65,42,.08)}}
[data-style-id="marker-sketch-v1"] .cluster{{background:var(--panel);border:2px solid var(--primary);border-radius:.28vw .4vw .3vw .36vw}}
[data-style-id="marker-sketch-v1"] .time-bars i{{background:var(--panel);border:2px solid var(--primary)}}
[data-style-id="marker-sketch-v1"] .zoom-panel{{border-color:var(--primary);border-radius:.65vw .9vw .7vw .8vw;box-shadow:1px 2px 0 rgba(80,65,42,.08)}}
[data-style-id="marker-sketch-v1"] .mini-grid{{background:var(--panel);border:1.5px solid var(--panel-border)}}
[data-style-id="marker-sketch-v1"] .display-text{{text-decoration:underline wavy var(--accent);text-decoration-thickness:2px;text-underline-offset:.3em}}
[data-style-id="marker-sketch-v1"] .summary-card li span{{background:var(--panel);border:1.5px solid var(--primary)}}
[data-style-id="marker-sketch-v1"] .caption-text{{background:var(--panel);color:var(--ink);border:2px solid var(--panel-border);border-left:.45vw solid var(--accent);border-radius:.4vw .6vw .5vw .55vw;box-shadow:2px 3px 0 rgba(80,65,42,.08)}}
[data-style-id="math-visualization-v1"] .visual-stage{{background:radial-gradient(circle at 50% 45%,#233a5a 0%,var(--panel) 72%);border-color:#365074}}
[data-style-id="math-visualization-v1"] .visual-stage svg{{filter:drop-shadow(0 0 12px rgba(112,215,255,.18))}}
[data-style-id="children-illustration-v1"] .visual-stage{{border-width:2px;border-radius:2.8vw}}
[data-style-id="children-illustration-v1"] .number-group,[data-style-id="children-illustration-v1"] .quiz-choice{{border-radius:1.6vw}}
[data-style-id="chalkboard-v1"] .visual-stage{{background:repeating-linear-gradient(0deg,rgba(255,255,255,.018),rgba(255,255,255,.018) 1px,transparent 1px,transparent 5px),#21483d;border-color:#42685a;box-shadow:inset 0 0 28px rgba(0,0,0,.16)}}
[data-style-id="chalkboard-v1"] .number-group{{background:#2b5548}}
[data-style-id="chalkboard-v1"] .group-label,[data-style-id="chalkboard-v1"] .visual-caption{{color:#d5e3d7}}
.caption{{position:absolute;left:12%;right:12%;bottom:8%;z-index:20;text-align:center;opacity:0}}
.caption-text{{display:inline-block;max-width:100%;padding:1.2vh 2vw;border-radius:1vw;background:var(--caption-bg);color:#fff;font-size:2.1vw;line-height:1.35;font-weight:700}}
</style>
<script src="./node_modules/gsap/dist/gsap.min.js"></script>
</head>
<body>
<div id="root" data-style-id="{_esc(style_id)}" data-composition-id="main" data-start="0" data-duration="{_fmt(duration)}" data-width="{width}" data-height="{height}" data-fps="{fps}">
{''.join(scene_markup)}
<audio id="voiceover" class="clip" data-start="0" data-duration="{_fmt(duration)}" data-track-index="1" src="assets/voiceover.mp3"></audio>
{''.join(caption_markup)}
</div>
<script>
window.__timelines=window.__timelines||{{}};
const tl=gsap.timeline({{paused:true}});
{''.join(root_animation_lines)}
window.__timelines["main"]=tl;
</script>
</body>
</html>
"""
        (project_dir / "index.html").write_text(html_doc, encoding="utf-8")
        package = {
            "name": "edumotion-hyperframes-project",
            "private": True,
            "type": "module",
            "scripts": {
                "lint": "hyperframes lint --json",
                "check": "hyperframes check --json",
                "render": "hyperframes render --output ../11_预览.mp4 --quality delivery",
            },
            "dependencies": {
                "gsap": self.GSAP_VERSION,
                "hyperframes": self.HYPERFRAMES_VERSION,
            },
        }
        (project_dir / "package.json").write_text(
            json.dumps(package, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        notes = (
            "# Render notes\n\nInstall pinned dependencies with npm install. "
            "Run HyperFrames lint and check, inspect snapshots, and render only after human review. "
            "A system CJK font fallback is used unless a licensed local font file is supplied.\n"
        )
        (project_dir / "EDUMOTION_RENDER_NOTES.md").write_text(notes, encoding="utf-8")
        return project_dir / "index.html"
