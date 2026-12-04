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
        value = str(props.get("focus", props.get("value", "100000000")))
        digits = [char for char in value if char.isdigit()]
        digit_html = "".join(f'<span class="digit">{_esc(digit)}</span>' for digit in digits)
        return (
            f'<div class="place-value"><div class="digits">{digit_html}</div>'
            '<div class="visual-caption">从个位开始，认识每一个数位</div></div>'
        )
    if component == "AreaModel":
        grid = "".join('<i></i>' for _ in range(100))
        return (
            '<div class="area-model"><div class="area-grid">' + grid
            + '</div><div class="area-equation">10,000 × 10,000 = 100,000,000</div>'
            '<div class="visual-caption">示意图：每格代表100万个，100格合计1亿</div></div>'
        )
    if component == "NumberLine":
        return (
            '<div class="number-line"><div class="line"></div>'
            '<div class="ticks"><span>0天</span><span>2,500天</span><span>5,000天</span>'
            '<span>7,500天</span><span>10,000天</span></div>'
            '<div class="visual-caption">把很大的数量放到时间线上</div></div>'
        )
    if component == "Clock":
        seconds = format(int(props.get("seconds", 100000000)), ",")
        return (
            f'<div class="clock-model"><div class="clock-number">{_esc(seconds)}</div>'
            '<div class="clock-unit">秒</div><div class="visual-caption">每秒数一个数，连续不停地数</div></div>'
        )
    if component in {"Angle", "Triangle", "ParallelLines", "BarChart", "ShoppingTotal"}:
        return (
            f'<div class="concept-visual"><div class="concept-icon">{_esc(component)}</div>'
            f'<div class="visual-caption">{_esc(display)}</div></div>'
        )
    return (
        '<div class="concept-visual"><div class="concept-icon">数学探索</div>'
        f'<div class="visual-caption">{_esc(display or component)}</div></div>'
    )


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
        colors = tokens.get("colors", {})
        background = colors.get("background", "#F5F7FF")
        primary = colors.get("primary", "#356AE6")
        accent = colors.get("secondary", "#FFC857")
        text_color = colors.get("text", "#17233B")
        font_family = tokens.get("typography", {}).get("font_family", "Noto Sans SC")
        font_css = ""
        if font_file:
            font_file = Path(font_file)
            if not font_file.is_file():
                raise CompositionError(f"font file does not exist: {font_file}")
            font_dir = assets / "fonts"
            font_dir.mkdir(exist_ok=True)
            shutil.copy2(font_file, font_dir / font_file.name)
            font_css = (
                "@font-face{font-family:'EduMotionCJK';"
                f"src:url('assets/fonts/{_esc(font_file.name)}') format('truetype');font-display:swap;}}"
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
        animation_lines = []
        for index, (scene, timed) in enumerate(zip(scenes, timed_scenes, strict=True), start=1):
            scene_id = _slug(str(timed["scene_id"]))
            element_id = f"scene-{index:03d}-{scene_id}"
            start = float(timed["start_seconds"])
            end = float(timed["end_seconds"])
            if start < 0 or end <= start or end > duration + 0.25:
                raise CompositionError(f"invalid scene timing for {scene_id}")
            title = scene.get("title", timed.get("title", ""))
            objective = scene.get("learning_objective", "")
            display_text = scene.get("narration", {}).get("display_text", "")
            scene_markup.append(
                f'<section id="{element_id}" class="clip scene" data-start="{_fmt(start)}" '
                f'data-duration="{_fmt(end - start)}" data-track-index="0">'
                f'<div class="scene-kicker">EDUMOTION · 第 {index:02d} 幕</div>'
                f'<h1>{_esc(title)}</h1>'
                f'<div class="visual-stage">{_visual_markup(scene)}</div>'
                f'<div class="display-text">{_esc(display_text)}</div>'
                f'<div class="objective">{_esc(objective)}</div>'
                '</section>'
            )
            animation_lines.append(
                f'tl.fromTo("#{element_id}",{{opacity:0,y:28}},'
                f'{{opacity:1,y:0,duration:0.48,ease:"power2.out"}},{_fmt(start)});'
                f'tl.to("#{element_id}",{{opacity:0,duration:0.24,ease:"power1.in"}},'
                f'{_fmt(max(start, end - 0.24))});'
            )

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
            animation_lines.append(
                f'tl.fromTo("#{caption_id}",{{opacity:0,y:12}},'
                f'{{opacity:1,y:0,duration:0.12,ease:"power1.out"}},{_fmt(start)});'
            )

        html_doc = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_esc(storyboard.get("project_id", "EduMotion"))}</title>
<style>
{font_css}
:root{{--bg:{_esc(background)};--primary:{_esc(primary)};--accent:{_esc(accent)};--ink:{_esc(text_color)};}}
*{{box-sizing:border-box}}
html,body{{margin:0;width:100%;height:100%;overflow:hidden;background:var(--bg);color:var(--ink);font-family:"{_esc(font_family)}","Microsoft YaHei","PingFang SC",sans-serif}}
#root{{position:relative;width:100%;height:100%;overflow:hidden;background:radial-gradient(circle at 80% 15%,#ffffff 0%,var(--bg) 58%,#e9efff 100%)}}
.scene{{position:absolute;inset:0;padding:7.5% 8%;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;opacity:0}}
.scene-kicker{{font-size:1.4vw;letter-spacing:.16em;color:var(--primary);font-weight:800;margin-bottom:2.1vh}}
h1{{font-size:4.1vw;line-height:1.15;margin:0 0 2.4vh;font-weight:850;letter-spacing:.02em}}
.visual-stage{{width:78%;height:42%;display:flex;align-items:center;justify-content:center;border-radius:2.2vw;background:rgba(255,255,255,.88);box-shadow:0 1.2vw 3vw rgba(40,70,130,.10);padding:2.2vw;margin-bottom:2.4vh}}
.display-text{{font-size:2.8vw;line-height:1.35;font-weight:800;color:var(--primary);max-width:88%}}
.objective{{position:absolute;bottom:4.5%;font-size:1.25vw;color:#66718a}}
.digits{{display:flex;gap:.45vw;justify-content:center;flex-wrap:wrap}}
.digit{{width:4.2vw;height:5.2vw;border-radius:.8vw;background:#edf2ff;color:var(--primary);font-size:3vw;font-weight:850;display:grid;place-items:center}}
.visual-caption{{font-size:1.55vw;color:#66718a;margin-top:1.5vh}}
.area-model{{display:flex;flex-direction:column;align-items:center;gap:1.2vh}}
.area-grid{{display:grid;grid-template-columns:repeat(10,1.25vw);gap:.24vw}}
.area-grid i{{display:block;width:1.25vw;height:1.25vw;border-radius:.18vw;background:var(--primary);opacity:.78}}
.area-equation{{font-size:2.2vw;font-weight:850;color:var(--ink)}}
.number-line{{width:88%;position:relative;padding-top:2vh}}
.line{{height:.5vw;background:var(--primary);border-radius:2vw;position:relative;margin:2.5vh 0}}
.line:after{{content:"";position:absolute;right:-.1vw;top:-.65vw;border-left:1.3vw solid var(--primary);border-top:.9vw solid transparent;border-bottom:.9vw solid transparent}}
.ticks{{display:flex;justify-content:space-between;font-size:1.15vw;font-weight:700}}
.clock-model{{display:flex;align-items:baseline;gap:1vw;color:var(--primary)}}
.clock-number{{font-size:5vw;font-weight:900}}
.clock-unit{{font-size:2vw;font-weight:800}}
.concept-visual{{display:flex;flex-direction:column;align-items:center;gap:1.5vh}}
.concept-icon{{font-size:3vw;font-weight:900;color:var(--primary)}}
.caption{{position:absolute;left:12%;right:12%;bottom:8%;z-index:20;text-align:center;padding:1.2vh 2vw;border-radius:1vw;background:rgba(23,35,59,.88);color:#fff;font-size:2.1vw;line-height:1.35;font-weight:700;opacity:0}}
</style>
<script src="./node_modules/gsap/dist/gsap.min.js"></script>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{_fmt(duration)}" data-width="{width}" data-height="{height}" data-fps="{fps}">
{''.join(scene_markup)}
<audio id="voiceover" class="clip" data-start="0" data-duration="{_fmt(duration)}" data-track-index="1" src="assets/voiceover.mp3"></audio>
{''.join(caption_markup)}
</div>
<script>
window.__timelines=window.__timelines||{{}};
const tl=gsap.timeline({{paused:true}});
{''.join(animation_lines)}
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
