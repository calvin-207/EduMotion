from __future__ import annotations

import html
import json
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
        clusters = "".join('<div class="cluster">100万</div>' for _ in range(100))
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
            f'<p class="objective">{_esc(scene.get("learning_objective", ""))}</p></div></header>'
            f'<div class="visual-stage">{_visual_markup(scene)}</div>'
            f'<p class="display-text">{_esc(narration.get("display_text", ""))}</p>'
            f'<details><summary>查看本幕旁白</summary><p class="spoken-text">{_esc(narration.get("spoken_text", ""))}</p></details>'
            f'<p class="visual-note">{_esc(visual.get("description", ""))}</p>'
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
.visual-stage{min-height:290px;margin:20px 0 12px;padding:24px;border-radius:var(--panel-radius);border:1px solid var(--panel-border);background:var(--panel);display:flex;align-items:center;justify-content:center;overflow:hidden}
.display-text{font-size:calc(26px * var(--type-scale));font-weight:900;color:var(--primary);text-align:center}
details{margin-top:12px}summary{cursor:pointer;font-weight:800;color:var(--primary)}
.spoken-text{line-height:1.8;background:var(--panel-border);padding:14px;border-radius:var(--panel-radius)}
.visual-note{font-size:14px;color:var(--muted)}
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
.cluster{height:32px;border-radius:5px;background:var(--primary);color:white;display:grid;place-items:center;font-size:11px;font-weight:800}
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
body[data-style-id="marker-sketch-v1"] .visual-stage{border:2px solid #d8d0c0;box-shadow:2px 3px 0 rgba(80,65,42,.08)}
body[data-style-id="marker-sketch-v1"] .visual-stage svg{stroke-linecap:round;stroke-linejoin:round;filter:drop-shadow(1px 1px 0 rgba(38,54,74,.10))}
body[data-style-id="marker-sketch-v1"] .visual-stage{border-radius:8px 12px 10px 9px}
body[data-style-id="marker-sketch-v1"] .number-group,body[data-style-id="marker-sketch-v1"] .quiz-choice{background:var(--panel);border:2px solid var(--primary);border-radius:8px 11px 9px 10px;box-shadow:1px 2px 0 rgba(80,65,42,.08)}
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
@media(max-width:700px){body{padding:12px}.scene-card{padding:16px}.visual-stage{padding:12px}.cluster-grid{grid-template-columns:repeat(10,minmax(18px,1fr))}.cluster{font-size:8px;height:24px}.number-digits{font-size:30px}.quiz-question{font-size:21px}.display-text{font-size:21px}}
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
@media(max-width:700px){.number-group{min-width:84px;padding:10px}.number-digits{font-size:24px}.place-groups{gap:6px}.visual-stage{min-height:150px}.time-number,.clock-number{font-size:36px}.time-equation{font-size:20px}.cluster{font-size:8px}.model-math{font-size:18px}.scene-card h2{font-size:20px}.summary-card li{font-size:17px}.clock-result{font-size:24px}}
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
        if not re.fullmatch(r"[0-9]+(?:\\.[0-9]+)?(?:vw|px|rem)", panel_radius):
            panel_radius = "2.2vw"
        if not re.fullmatch(r"[A-Za-z0-9#(),.%\\s-]+", panel_shadow):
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
            objective = scene.get("learning_objective", "")
            display_text = scene.get("narration", {}).get("display_text", "")
            scene_documents[composition_id] = (
                f'<section id="{element_id}" class="scene">'
                f'<div class="scene-kicker">EDUMOTION · 第 {index:02d} 幕</div>'
                f'<h1>{_esc(title)}</h1>'
                f'<div class="visual-stage">{_visual_markup(scene)}</div>'
                f'<div class="display-text">{_esc(display_text)}</div>'
                f'<div class="objective">{_esc(objective)}</div>'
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

        target_selectors = {
            "scene": "",
            "visual": ".visual-stage",
            "title": "h1",
            "display": ".display-text",
            "objective": ".objective",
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
            selector = f"#{element_id}" + (f" {target_selectors[target]}" if target_selectors[target] else "")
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
                scene_lines.append(
                    f'tl.to("{selector}",{{scale:{_fmt(scale)},filter:"drop-shadow(0 0 14px {color})",duration:{event_duration},ease:"{easing}"}},{start});'
                    f'tl.to("{selector}",{{scale:1,filter:"none",duration:0.2,ease:"power1.out"}},{_fmt(float(event["start_seconds"])-scene_start_times[source_scene_id]+float(event["duration_seconds"]))});'
                )
            elif action == "pulse":
                scene_lines.append(
                    f'tl.fromTo("{selector}",{{scale:0.88,opacity:0.55}},'
                    f'{{scale:1,opacity:1,duration:{event_duration},ease:"{easing}"}},{start});'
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

        caption_markup = []
        for index, cue in enumerate(timeline.get("captions", []), start=1):
            start = float(cue["start_seconds"])
            end = float(cue["end_seconds"])
            if end <= start:
                continue
            caption_id = f"caption-{index:04d}"
            caption_markup.append(
                f'<div id="{caption_id}" class="clip caption" data-start="{_fmt(start)}" '
                f'data-duration="{_fmt(end - start)}" data-track-index="2">{_esc(cue["text"])}</div>'
            )
            root_animation_lines.append(
                f'tl.fromTo("#{caption_id}",{{opacity:0,y:12}},'
                f'{{opacity:1,y:0,duration:0.12,ease:"power1.out"}},{_fmt(start)});'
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
:root{{--bg:{_esc(background)};--primary:{_esc(primary)};--accent:{_esc(accent)};--ink:{_esc(text_color)};--panel:{_esc(panel)};--panel-border:{_esc(panel_border)};--caption-bg:{_esc(caption_background)};--muted:{_esc(muted_text)};--panel-radius:{_esc(panel_radius)};--panel-shadow:{_esc(panel_shadow)};--type-scale:{_fmt(type_scale)};}}
*{{box-sizing:border-box}}
html,body{{margin:0;width:100%;height:100%;overflow:hidden;background:var(--bg);color:var(--ink);font-family:"{_esc(font_family)}",sans-serif}}
#root{{position:relative;width:100%;height:100%;overflow:hidden;background:var(--bg)}}
 .scene-host{{position:absolute;inset:0;width:100%;height:100%}}
.scene-composition{{position:relative;width:100%;height:100%;overflow:hidden;background:var(--bg);color:var(--ink);font-family:"{_esc(font_family)}",sans-serif}}
.scene{{position:relative;width:100%;height:100%;padding:7.5% 8%;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;opacity:1}}
 .scene-kicker{{font-size:1.6vw;letter-spacing:.16em;color:var(--primary);font-weight:800;margin-bottom:2.1vh}}
h1{{font-size:calc(4.1vw * var(--type-scale));line-height:1.15;margin:0 0 2.4vh;font-weight:850;letter-spacing:.02em}}
.visual-stage{{width:88%;height:54%;display:flex;align-items:center;justify-content:center;border-radius:var(--panel-radius);background:var(--panel);border:1px solid var(--panel-border);box-shadow:var(--panel-shadow);padding:2.2vw;margin-bottom:2.4vh}}
.display-text{{font-size:calc(2.8vw * var(--type-scale));line-height:1.35;font-weight:800;color:var(--primary);max-width:88%}}
.objective{{position:absolute;bottom:4.5%;font-size:1.25vw;color:#66718a}}
.place-value,.big-number-model,.time-model,.quiz-card,.summary-card{{width:100%;display:flex;flex-direction:column;align-items:center;gap:1.2vh}}
.place-groups{{display:flex;align-items:stretch;justify-content:center;gap:1vw}}
.number-group{{min-width:10vw;padding:1vw 1.2vw;border-radius:1vw;background:var(--panel-border);display:flex;flex-direction:column;gap:.8vh}}
 .group-label{{font-size:1.6vw;color:#65728c;font-weight:700}}
.number-digits{{font-size:3.6vw;letter-spacing:.12em;color:var(--primary);font-weight:900}}
.number-meaning{{font-size:1.7vw;color:var(--ink);font-weight:750}}
 .visual-caption{{font-size:1.6vw;color:#66718a;margin-top:.5vh}}
.big-number-model{{flex-direction:row;justify-content:center;gap:2.5vw}}
.cluster-area{{display:flex;flex-direction:column;align-items:center;gap:.8vh}}
.cluster-grid{{display:grid;grid-template-columns:repeat(10,3.4vw);gap:.22vw}}
.cluster{{height:1.55vw;border-radius:.28vw;background:linear-gradient(145deg,#4779e8,#2e5dc5);color:white;display:grid;place-items:center;font-size:.82vw;font-weight:800}}
.model-math{{font-size:2vw;font-weight:900;color:var(--ink)}}
.zoom-panel{{min-width:14vw;padding:1.2vw;border:2px solid #e5eaf5;border-radius:1vw;background:#fff;display:flex;flex-direction:column;align-items:center;gap:.8vh}}
 .zoom-title{{font-size:1.6vw;font-weight:800;color:#66718a}}
.mini-grid{{display:grid;grid-template-columns:repeat(10,.42vw);gap:.13vw;padding:.5vw;background:#eef3ff;border-radius:.5vw}}
.mini-dot{{width:.42vw;height:.42vw;border-radius:50%;background:var(--accent)}}
.zoom-panel strong{{font-size:1.5vw;color:var(--primary)}}
 .zoom-panel span{{font-size:1.6vw;color:#66718a}}
.time-number{{font-size:5vw;font-weight:900;color:var(--primary);line-height:1}}
.time-number small{{font-size:1.8vw;margin-left:.5vw}}
.time-bars{{display:grid;grid-template-columns:repeat(10,4.2vw);gap:.45vw}}
.time-bars i{{height:2vw;border-radius:.35vw;background:linear-gradient(90deg,#356ae6,#83a4f5)}}
.time-equation{{font-size:2.1vw;font-weight:850;color:var(--ink)}}
.clock-model{{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:center;gap:.8vw;color:var(--primary)}}
.clock-number{{font-size:4.2vw;font-weight:900}}
.clock-unit{{font-size:1.8vw;font-weight:800}}
.clock-result{{width:100%;font-size:2.4vw;font-weight:900;color:var(--ink)}}
.quiz-card{{padding:1vw 2vw}}
.quiz-label{{font-size:1.5vw;color:var(--primary);font-weight:900;letter-spacing:.12em}}
.quiz-question{{font-size:2.4vw;line-height:1.35;font-weight:850;max-width:90%}}
.quiz-choices{{display:flex;justify-content:center;gap:1.2vw;flex-wrap:wrap}}
.quiz-choice{{padding:.8vw 1.5vw;border-radius:1vw;background:#edf2ff;color:var(--primary);font-size:1.6vw;font-weight:850}}
.quiz-answer{{font-size:1.8vw;color:#16865c;font-weight:900}}
.summary-card ol{{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:1fr;gap:1.1vh;text-align:left}}
.summary-card li{{display:flex;align-items:center;gap:1vw;font-size:1.8vw;font-weight:800}}
.summary-card li span{{display:grid;place-items:center;width:2.7vw;height:2.7vw;border-radius:50%;background:#edf2ff;color:var(--primary);font-size:1.2vw}}
.concept-visual{{display:flex;flex-direction:column;align-items:center;gap:1.5vh}}
.concept-icon{{font-size:3vw;font-weight:900;color:var(--primary)}}
[data-style-id="math-lab-v1"] .group-label{{color:#4B5A73!important}}
[data-style-id="marker-sketch-v1"] .group-label{{color:#4F4A42!important}}
[data-style-id="math-visualization-v1"] .group-label{{color:#E1E8F5!important}}
[data-style-id="children-illustration-v1"] .group-label{{color:#5C4B53!important}}
[data-style-id="chalkboard-v1"] .group-label{{color:#E1E9DF!important}}
[data-style-id="marker-sketch-v1"] .visual-stage{{background:#fffdf7;border:2px solid #d8d0c0;box-shadow:2px 3px 0 rgba(80,65,42,.08)}}
[data-style-id="marker-sketch-v1"] .visual-stage svg{{stroke-linecap:round;stroke-linejoin:round;filter:drop-shadow(1px 1px 0 rgba(38,54,74,.10))}}
[data-style-id="marker-sketch-v1"] .scene-kicker{{letter-spacing:.12em}}
[data-style-id="marker-sketch-v1"] .number-group{{background:#fffdf7!important;border:2px solid #26364A;border-radius:.65vw .9vw .7vw .8vw;box-shadow:1px 2px 0 rgba(80,65,42,.08)}}
[data-style-id="marker-sketch-v1"] .quiz-choice{{background:#fffdf7!important;border:2px solid #26364A;border-radius:.65vw .9vw .7vw .8vw;box-shadow:1px 2px 0 rgba(80,65,42,.08)}}
[data-style-id="marker-sketch-v1"] .scene-number{{background:#fffdf7;border:2px solid #26364A}}
[data-style-id="marker-sketch-v1"] .display-text{{text-decoration:underline wavy #E8B84B;text-decoration-thickness:2px;text-underline-offset:.3em}}
[data-style-id="marker-sketch-v1"] .spoken-text{{background:#fffdf7;border-left:3px solid #E8B84B}}
[data-style-id="marker-sketch-v1"] .summary-card li span{{background:#fffdf7;border:1.5px solid #26364A}}
[data-style-id="math-visualization-v1"] .visual-stage{{background:radial-gradient(circle at 50% 45%,#233a5a 0%,var(--panel) 72%);border-color:#365074}}
[data-style-id="math-visualization-v1"] .visual-stage svg{{filter:drop-shadow(0 0 12px rgba(112,215,255,.18))}}
[data-style-id="children-illustration-v1"] .visual-stage{{border-width:2px;border-radius:2.8vw}}
[data-style-id="children-illustration-v1"] .number-group,[data-style-id="children-illustration-v1"] .quiz-choice{{border-radius:1.6vw}}
[data-style-id="chalkboard-v1"] .visual-stage{{background:repeating-linear-gradient(0deg,rgba(255,255,255,.018),rgba(255,255,255,.018) 1px,transparent 1px,transparent 5px),#21483d;border-color:#42685a;box-shadow:inset 0 0 28px rgba(0,0,0,.16)}}
[data-style-id="chalkboard-v1"] .number-group{{background:#2b5548}}
[data-style-id="chalkboard-v1"] .group-label,[data-style-id="chalkboard-v1"] .visual-caption{{color:#d5e3d7}}
.caption{{position:absolute;left:12%;right:12%;bottom:8%;z-index:20;text-align:center;padding:1.2vh 2vw;border-radius:1vw;background:var(--caption-bg);color:#fff;font-size:2.1vw;line-height:1.35;font-weight:700;opacity:0}}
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
