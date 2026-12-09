import json
from pathlib import Path

import pytest

from edumotion.composition import CompositionError, HyperFramesCompositionBuilder, build_storyboard_preview

ROOT = Path(__file__).resolve().parents[1]


def test_builder_creates_seekable_hyperframes_project(tmp_path):
    audio = tmp_path / "voice.mp3"
    audio.write_bytes(b"fake mp3")
    storyboard = {
        "project_id": "MATH-G4-001",
        "scenes": [
            {
                "scene_id": "S001",
                "title": "一亿有多大",
                "learning_objective": "认识一亿",
                "narration": {"spoken_text": "一亿就是一万个一万。", "display_text": "一万个一万"},
                "visual": {"component": "PlaceValue", "props": {"focus": "100000000"}},
            }
        ],
    }
    timeline = {
        "fps": 30,
        "total_duration_seconds": 5.0,
        "scenes": [{"scene_id": "S001", "start_seconds": 0.0, "end_seconds": 5.0, "duration_seconds": 5.0}],
        "captions": [{"start_seconds": 0.0, "end_seconds": 2.0, "text": "一亿就是一万个一万。"}],
    }
    project = tmp_path / "10_hyperframes"
    index = HyperFramesCompositionBuilder().build(project, storyboard, timeline, audio)
    html = index.read_text(encoding="utf-8")
    package = json.loads((project / "package.json").read_text(encoding="utf-8"))
    assert 'data-composition-id="main"' in html
    assert 'data-duration="5"' in html
    assert 'class="clip scene-host"' in html
    assert 'data-composition-src="compositions/scene-comp-001.html"' in html
    assert 'data-start="0"' in html
    assert 'window.__timelines["main"]=tl' in html
    assert 'src="assets/voiceover.mp3"' in html
    assert "cdn." not in html
    assert package["dependencies"]["hyperframes"] == "0.10.13"
    assert (project / "assets" / "voiceover.mp3").read_bytes() == b"fake mp3"


def test_grade_four_large_number_visuals_are_mathematically_consistent():
    from edumotion.composition import _visual_markup

    place_value = _visual_markup({
        "visual": {"component": "PlaceValue", "props": {"focus": "100000000"}},
        "narration": {"display_text": "一亿"},
    })
    assert "亿级" in place_value
    assert "万级" in place_value
    assert "个级" in place_value
    assert "1 | 0000 | 0000 = 一亿" in place_value

    model = _visual_markup({
        "visual": {"component": "TenThousandGrid", "props": {}},
        "narration": {"display_text": "一万个一万"},
    })
    assert model.count('class="cluster"') == 100
    assert model.count('class="mini-dot"') == 100
    # Cells carry no inline label (a 14px "100万" repeated 100 times was
    # unreadable); the meaning lives in the caption line below the grid.
    assert model.count('<div class="cluster"></div>') == 100
    assert ">100万</div>" not in model
    assert "100组 × 100万 = 1亿" in model
    assert "每个大格代表100万，一共100个大格" in model
    assert "每个小点代表1万" in model

    calendar = _visual_markup({
        "visual": {"component": "DailyCountCalendar", "props": {"days": 10000, "years": 27.4}},
        "narration": {"display_text": "一万天"},
    })
    assert "10,000天 ≈ 27.4 年" in calendar
    assert "按一年365天估算，忽略闰年" in calendar

    clock = _visual_markup({
        "visual": {"component": "Clock", "props": {"seconds": 100000000, "years": 3.17}},
        "narration": {"display_text": "一亿秒"},
    })
    assert "100,000,000" in clock
    assert "3.17" in clock


def test_builder_adds_learning_paced_component_animations(tmp_path):
    audio = tmp_path / "voice.mp3"
    audio.write_bytes(b"fake mp3")
    storyboard = {
        "project_id": "MATH-G4-001",
        "scenes": [
            {
                "scene_id": "S001",
                "title": "数位分级",
                "learning_objective": "认识数位",
                "narration": {"spoken_text": "一亿", "display_text": "1 | 0000 | 0000"},
                "visual": {"component": "PlaceValue", "props": {"focus": "100000000"}},
            },
            {
                "scene_id": "S002",
                "title": "一万个一万",
                "learning_objective": "理解分组",
                "narration": {"spoken_text": "一万个一万", "display_text": "100组 × 100万 = 1亿"},
                "visual": {"component": "TenThousandGrid", "props": {}},
            },
        ],
    }
    timeline = {
        "fps": 30,
        "total_duration_seconds": 10.0,
        "scenes": [
            {"scene_id": "S001", "start_seconds": 0.0, "end_seconds": 5.0},
            {"scene_id": "S002", "start_seconds": 5.0, "end_seconds": 10.0},
        ],
        "captions": [],
    }
    index = HyperFramesCompositionBuilder().build(
        tmp_path / "10_hyperframes", storyboard, timeline, audio
    )
    html = index.read_text(encoding="utf-8")
    child_files = sorted((tmp_path / "10_hyperframes" / "compositions").glob("*.html"))
    assert len(child_files) == 2
    child_html = child_files[0].read_text(encoding="utf-8")
    second_html = child_files[1].read_text(encoding="utf-8")
    assert '.number-group' in html
    assert '.cluster' in html
    assert 'stagger:0.18' in child_html
    assert 'stagger:0.006' in second_html


def test_storyboard_preview_is_static_and_shows_visual_and_spoken_copy(tmp_path):
    storyboard = {
        "project_id": "MATH-G4-001",
        "scenes": [
            {
                "scene_id": "S001",
                "title": "认识一亿",
                "learning_objective": "理解一亿的数位分级",
                "narration": {"spoken_text": "一亿有多大？", "display_text": "1 | 0000 | 0000"},
                "visual": {"component": "PlaceValue", "props": {"focus": "100000000"}, "description": "展示亿级、万级、个级"},
            }
        ],
    }
    target = build_storyboard_preview(storyboard, tmp_path / "07_分镜预览.html")
    html = target.read_text(encoding="utf-8")
    assert "分镜视觉预览" in html
    assert "一亿有多大？" in html
    assert "亿级" in html
    assert "查看本幕旁白" in html
    assert "<script" not in html


def test_area_model_exposes_split_parts_for_animation():
    from edumotion.composition import _visual_markup

    markup = _visual_markup({
        "visual": {"component": "AreaModel", "props": {"length": 6, "width": 5, "split_at": 4}},
        "narration": {"display_text": "6 × 5 = (4 + 2) × 5"},
    })
    assert 'class="area-part area-part-left"' in markup
    assert 'class="area-part area-part-right"' in markup


def test_animation_event_duration_does_not_overwrite_root_timeline_duration(tmp_path):
    audio = tmp_path / "voice.mp3"
    audio.write_bytes(b"fake mp3")
    storyboard = {
        "project_id": "MATH-G4-TEST",
        "scenes": [{
            "scene_id": "S001",
            "title": "动画测试",
            "learning_objective": "验证根合成时长",
            "narration": {"spoken_text": "拆分", "display_text": "6 × 5"},
            "visual": {"component": "AreaModel", "props": {"length": 6, "width": 5, "split_at": 4}},
        }],
    }
    timeline = {
        "fps": 30,
        "total_duration_seconds": 12.0,
        "scenes": [{"scene_id": "S001", "start_seconds": 0.0, "end_seconds": 12.0}],
        "animation_events": [{
            "scene_id": "S001", "action": "split", "target": "area-parts",
            "start_seconds": 2.0, "duration_seconds": 0.5,
            "easing": "power2.out", "params": {"distance": 36},
        }],
        "captions": [],
    }
    project = tmp_path / "hyperframes"
    index = HyperFramesCompositionBuilder().build(project, storyboard, timeline, audio)
    html = index.read_text(encoding="utf-8")
    assert 'id="root" data-style-id="math-lab-v1" data-composition-id="main" data-start="0" data-duration="12"' in html
    child = (project / "compositions" / "scene-comp-001.html").read_text(encoding="utf-8")
    assert "duration:0.5" in child



def test_builder_keeps_root_gsap_timeline_alive_for_full_duration(tmp_path):
    audio = tmp_path / "voice.mp3"
    audio.write_bytes(b"fake mp3")
    storyboard = {
        "project_id": "MATH-G4-TEST",
        "scenes": [{
            "scene_id": "S001",
            "title": "完整时长",
            "learning_objective": "验证主时间轴不会被空动画截断",
            "narration": {"spoken_text": "完整时长", "display_text": "12秒"},
            "visual": {"component": "ConceptCard", "props": {}},
        }],
    }
    timeline = {
        "fps": 30,
        "total_duration_seconds": 12.0,
        "scenes": [{"scene_id": "S001", "start_seconds": 0.0, "end_seconds": 12.0}],
        "captions": [],
    }
    index = HyperFramesCompositionBuilder().build(
        tmp_path / "hyperframes", storyboard, timeline, audio
    )
    html = index.read_text(encoding="utf-8")
    assert 'data-duration="12"' in html
    assert 'const durationClock={value:0};tl.to(durationClock,{value:1,duration:12,ease:"none"},0);' in html
    # Marker groups are paper with a marker outline, driven by tokens (no
    # hard-coded hex, no !important: the style-scoped selector already wins).
    assert ('[data-style-id="marker-sketch-v1"] .number-group,[data-style-id="marker-sketch-v1"] .quiz-choice'
            '{background:var(--panel);border:2px solid var(--primary);') in html


def _single_scene_storyboard(**extra):
    scene = {
        "scene_id": "S001",
        "title": "样式测试",
        "learning_objective": "审核者看的元信息",
        "narration": {"spoken_text": "样式测试", "display_text": "样式测试"},
        "visual": {"component": "ConceptCard", "props": {}},
    }
    scene.update(extra)
    return {"project_id": "MATH-G4-TEST", "scenes": [scene]}


def _timeline(scenes, captions=(), events=(), duration=10.0):
    return {
        "fps": 30,
        "total_duration_seconds": duration,
        "scenes": scenes,
        "captions": list(captions),
        "animation_events": list(events),
    }


def _marker_tokens():
    return json.loads((ROOT / "styles" / "marker-sketch-v1" / "tokens.json").read_text(encoding="utf-8"))


def test_builder_keeps_decimal_radius_and_spaced_shadow_tokens(tmp_path):
    audio = tmp_path / "voice.mp3"
    audio.write_bytes(b"fake mp3")
    storyboard = _single_scene_storyboard()
    timeline = _timeline([{"scene_id": "S001", "start_seconds": 0.0, "end_seconds": 10.0}])
    tokens = {
        "style_id": "marker-sketch-v1",
        "layout": {"panel_radius": "0.8vw", "panel_shadow": "0 0.5vw 1.2vw rgba(55,45,25,.08)"},
    }
    project = tmp_path / "hyperframes"
    builder = HyperFramesCompositionBuilder()
    html = builder.build(project, storyboard, timeline, audio, style_tokens=tokens).read_text(encoding="utf-8")
    # Regression: a decimal radius and a spaced shadow used to fail validation
    # and silently fall back to the math-lab defaults (2.2vw corners).
    assert "--panel-radius:0.8vw;--panel-shadow:0 0.5vw 1.2vw rgba(55,45,25,.08);" in html

    tokens["layout"] = {"panel_radius": "1.2em", "panel_shadow": "0 0 8px red; color:blue"}
    html = builder.build(project, storyboard, timeline, audio, style_tokens=tokens).read_text(encoding="utf-8")
    assert "--panel-radius:2.2vw;--panel-shadow:0 1.2vw 3vw rgba(40,70,130,.10);" in html


def test_builder_holds_each_caption_until_the_next_one_starts(tmp_path):
    audio = tmp_path / "voice.mp3"
    audio.write_bytes(b"fake mp3")
    storyboard = _single_scene_storyboard()
    timeline = _timeline(
        [{"scene_id": "S001", "start_seconds": 0.0, "end_seconds": 10.0}],
        captions=[
            {"start_seconds": 0.5, "end_seconds": 1.0, "text": "所以，"},
            {"start_seconds": 1.3, "end_seconds": 2.5, "text": "一亿里面有一万个一万，"},
            {"start_seconds": 2.4, "end_seconds": 2.0, "text": "坏片段"},
            {"start_seconds": 3.0, "end_seconds": 4.0, "text": "最后一句。"},
        ],
    )
    html = HyperFramesCompositionBuilder().build(
        tmp_path / "hyperframes", storyboard, timeline, audio
    ).read_text(encoding="utf-8")
    # The first caption bridges the punctuation pause up to the next one; the
    # last one keeps its own end; the zero-length cue is dropped and ids stay
    # contiguous.
    assert ('id="caption-0001" class="clip caption" data-start="0.5" data-duration="0.8" data-track-index="2">'
            '<span class="caption-text">所以，</span></div>') in html
    assert 'id="caption-0002" class="clip caption" data-start="1.3" data-duration="1.7"' in html
    assert 'id="caption-0003" class="clip caption" data-start="3" data-duration="1"' in html
    assert 'id="caption-0004"' not in html
    # The clip only animates opacity; the slide sits on the child span.
    assert 'tl.fromTo("#caption-0001",{opacity:0},{opacity:1,duration:0.12,ease:"power1.out"},0.5);' in html
    assert 'tl.fromTo("#caption-0001 .caption-text",{y:12},{y:0,duration:0.12,ease:"power1.out"},0.5);' in html


def test_caption_hold_stops_at_the_end_of_its_scene(tmp_path):
    audio = tmp_path / "voice.mp3"
    audio.write_bytes(b"fake mp3")
    storyboard = {
        "project_id": "MATH-G4-TEST",
        "scenes": [_single_scene_storyboard()["scenes"][0],
                   dict(_single_scene_storyboard()["scenes"][0], scene_id="S002")],
    }
    timeline = _timeline(
        [{"scene_id": "S001", "start_seconds": 0.0, "end_seconds": 5.0},
         {"scene_id": "S002", "start_seconds": 5.0, "end_seconds": 10.0}],
        captions=[{"start_seconds": 0.5, "end_seconds": 1.0, "text": "甲。"},
                  {"start_seconds": 7.0, "end_seconds": 8.0, "text": "乙。"}],
    )
    html = HyperFramesCompositionBuilder().build(
        tmp_path / "hyperframes", storyboard, timeline, audio
    ).read_text(encoding="utf-8")
    # Next caption starts at 7 s, but scene one ends at 5 s: the hold stops there.
    assert 'id="caption-0001" class="clip caption" data-start="0.5" data-duration="4.5"' in html


def test_builder_keeps_learning_objective_off_screen_and_rejects_it_as_a_target(tmp_path):
    audio = tmp_path / "voice.mp3"
    audio.write_bytes(b"fake mp3")
    storyboard = _single_scene_storyboard()
    scenes = [{"scene_id": "S001", "start_seconds": 0.0, "end_seconds": 10.0}]
    project = tmp_path / "hyperframes"
    builder = HyperFramesCompositionBuilder()
    timeline = _timeline(scenes, events=[
        {"scene_id": "S001", "action": "reveal", "target": "objective",
         "start_seconds": 1.0, "duration_seconds": 0.5},
    ])
    with pytest.raises(CompositionError, match="unsupported target"):
        builder.build(project, storyboard, timeline, audio)

    html = builder.build(project, storyboard, _timeline(scenes), audio).read_text(encoding="utf-8")
    assert 'class="objective"' not in html
    assert ".objective" not in html
    child = (project / "compositions" / "scene-comp-001.html").read_text(encoding="utf-8")
    assert "objective" not in child and "审核者看的元信息" not in child
    # The preview page still shows it: reviewers need it.
    preview = build_storyboard_preview(storyboard, tmp_path / "preview.html").read_text(encoding="utf-8")
    assert '<p class="objective">审核者看的元信息</p>' in preview


def test_marker_sketch_film_uses_paper_caption_and_marker_outlined_components(tmp_path):
    audio = tmp_path / "voice.mp3"
    audio.write_bytes(b"fake mp3")
    storyboard = {
        "project_id": "MATH-G4-TEST",
        "scenes": [
            dict(_single_scene_storyboard()["scenes"][0]),
            dict(_single_scene_storyboard()["scenes"][0], scene_id="S002",
                 visual={"component": "TenThousandGrid", "props": {}}),
            dict(_single_scene_storyboard()["scenes"][0], scene_id="S003",
                 visual={"component": "DailyCountCalendar", "props": {"days": 10000, "years": 27.4}}),
        ],
    }
    timeline = _timeline(
        [{"scene_id": "S001", "start_seconds": 0.0, "end_seconds": 4.0},
         {"scene_id": "S002", "start_seconds": 4.0, "end_seconds": 7.0},
         {"scene_id": "S003", "start_seconds": 7.0, "end_seconds": 10.0}],
    )
    html = HyperFramesCompositionBuilder().build(
        tmp_path / "hyperframes", storyboard, timeline, audio, style_tokens=_marker_tokens()
    ).read_text(encoding="utf-8")
    assert 'data-style-id="marker-sketch-v1" data-composition-id="main"' in html
    # Caption: light paper note with a narrow amber bar, sized to its text.
    assert '.caption{position:absolute;left:12%;right:12%;bottom:8%;z-index:20;text-align:center;opacity:0}' in html
    assert '.caption-text{display:inline-block;max-width:100%;' in html
    assert ('[data-style-id="marker-sketch-v1"] .caption-text{background:var(--panel);color:var(--ink);'
            'border:2px solid var(--panel-border);border-left:.45vw solid var(--accent);') in html
    # Components share the marker outline language instead of blue gradients.
    assert '[data-style-id="marker-sketch-v1"] .cluster{background:var(--panel);border:2px solid var(--primary)' in html
    assert '[data-style-id="marker-sketch-v1"] .time-bars i{background:var(--panel);border:2px solid var(--primary)}' in html
    assert '[data-style-id="marker-sketch-v1"] .zoom-panel{border-color:var(--primary);' in html
    assert '[data-style-id="marker-sketch-v1"] .mini-grid{background:var(--panel);' in html
    assert "linear-gradient(145deg,#4779e8" not in html
    assert "linear-gradient(90deg,#356ae6" not in html
    # Dead rules that pointed at elements the film never renders are gone.
    assert ".scene-number" not in html
    assert ".spoken-text" not in html
    assert ".objective" not in html
    # The layout no longer relies on a fixed 54% stage height.
    assert ".visual-stage{width:88%;flex:1 1 0;min-height:0;" in html
    assert "height:54%" not in html


def test_storyboard_preview_marks_scene_pause_after_seconds(tmp_path):
    scene = dict(_single_scene_storyboard()["scenes"][0], pause_after_seconds=3)
    html = build_storyboard_preview({"project_id": "P", "scenes": [scene]}, tmp_path / "a.html").read_text(encoding="utf-8")
    assert '<span class="pause-badge">本幕后停顿 3 秒</span>' in html
    html = build_storyboard_preview(
        {"project_id": "P", "scenes": [dict(scene, pause_after_seconds=1.5)]}, tmp_path / "b.html"
    ).read_text(encoding="utf-8")
    assert '<span class="pause-badge">本幕后停顿 1.5 秒</span>' in html
    for absent in (None, 0, -1, "3", True):
        scene = dict(_single_scene_storyboard()["scenes"][0])
        if absent is not None:
            scene["pause_after_seconds"] = absent
        html = build_storyboard_preview({"project_id": "P", "scenes": [scene]}, tmp_path / "c.html").read_text(encoding="utf-8")
        assert "本幕后停顿" not in html


def test_storyboard_preview_lists_each_scene_animation_plan_in_plain_chinese(tmp_path):
    scene = _single_scene_storyboard(
        visual={"component": "PlaceValue", "props": {"focus": "100000000"}, "description": "分组"},
        animation_plan=[
            {"action": "reveal", "target": "visual-items", "offset_seconds": 0.35,
             "duration_seconds": 0.35, "params": {"distance": 32, "stagger": 0.18}},
            {"action": "highlight", "target": "visual-items", "trigger_text": "每四个数位分成一级",
             "duration_seconds": 0.6, "params": {"scale": 1.05, "stagger": 0.6, "color": "#E8B84B"}},
            {"action": "highlight", "target": "formula", "trigger_text": "表示一个亿", "duration_seconds": 0.6},
        ],
    )["scenes"][0]
    scene["narration"] = {"spoken_text": "读大数时，每四个数位分成一级。最左边的1在亿位，表示一个亿。", "display_text": "1亿"}
    # The plan may also sit on the visual, which the timeline builder reads second.
    drawn = dict(_single_scene_storyboard()["scenes"][0], scene_id="S002",
                 visual={"component": "AreaModel", "props": {"length": 6, "width": 5, "split_at": 4}, "animation_plan": [
                     {"action": "draw", "target": "svg-paths", "offset_seconds": 0.35, "duration_seconds": 0.7}]})
    html = build_storyboard_preview({"project_id": "P", "scenes": [scene, drawn]}, tmp_path / "a.html").read_text(encoding="utf-8")
    assert "<script" not in html
    assert html.count('<section class="animation-notes"><h3>本幕动画</h3><ul>') == 2
    # Trigger-bound events name the narration phrase; offset-bound ones name the delay.
    assert "<li>本幕开始0.35秒后 → 依次淡入 数位分组（每个约0.35秒，依次相隔0.18秒）</li>" in html
    assert "<li>旁白说到“每四个数位分成一级”时 → 依次高亮 数位分组（每个约0.6秒，依次相隔0.6秒）</li>" in html
    assert "<li>旁白说到“表示一个亿”时 → 高亮 图中的算式（约0.6秒）</li>" in html
    assert "<li>本幕开始0.35秒后 → 描画 图形线条（约0.7秒）</li>" in html
    # A planned scene gets no built-in entrance; the page says so instead of
    # describing both.
    assert html.count('<p class="plan-note">本幕已指定动画计划，替代组件的内置入场。</p>') == 2
    assert "（内置入场）" not in html


def test_storyboard_preview_describes_the_builtin_entrance_when_a_scene_has_no_plan(tmp_path):
    base = _single_scene_storyboard()["scenes"][0]
    storyboard = {"project_id": "P", "scenes": [
        dict(base, scene_id="S001", visual={"component": "PlaceValue", "props": {}}),
        dict(base, scene_id="S002", visual={"component": "TenThousandGrid", "props": {}}),
        dict(base, scene_id="S003", visual={"component": "BarChart", "props": {"values": [3, 5, 4]}}),
        dict(base, scene_id="S004", visual={"component": "ConceptCard", "props": {}}),
        # An empty plan is falsy for the composition builder, so the built-in
        # entrance still runs and the page must describe that, not "nothing".
        dict(base, scene_id="S005", animation_plan=[]),
    ]}
    html = build_storyboard_preview(storyboard, tmp_path / "a.html").read_text(encoding="utf-8")
    assert "<li>本幕开始0.35秒后，三个数位分组依次淡入（内置入场）</li>" in html
    assert "<li>本幕开始后，100个大格由浅到深依次亮起，随后放大图中的小点依次出现（内置入场）</li>" in html
    assert "<li>本幕开始0.35秒后，柱条依次淡入（内置入场）</li>" in html
    assert html.count("<li>本幕开始0.3秒后，图示区域淡入（内置入场）</li>") == 2
    assert '<p class="plan-note">' not in html
    assert "<script" not in html


def test_builder_highlight_holds_each_element_then_fades_the_halo_back(tmp_path):
    audio = tmp_path / "voice.mp3"
    audio.write_bytes(b"fake mp3")
    storyboard = _single_scene_storyboard(visual={"component": "PlaceValue", "props": {"focus": "100000000"}})
    timeline = _timeline(
        [{"scene_id": "S001", "start_seconds": 0.0, "end_seconds": 10.0}],
        events=[{"scene_id": "S001", "action": "highlight", "target": "visual-items",
                 "start_seconds": 2.0, "duration_seconds": 0.6, "easing": "power2.out",
                 "params": {"scale": 1.05, "stagger": 0.6, "color": "#E8B84B"}}],
    )
    HyperFramesCompositionBuilder().build(tmp_path / "hyperframes", storyboard, timeline, audio)
    child = (tmp_path / "hyperframes" / "compositions" / "scene-comp-001.html").read_text(encoding="utf-8")
    selector = "#scene-001-S001 .visual-stage .number-group"
    # The stagger runs through both tweens, so each group holds for the whole
    # duration and the next one takes over exactly when it starts back. The halo
    # fades to a zero drop-shadow: GSAP cannot tween a complex string to "none"
    # and would switch the glow off in one frame while the scale eased back.
    assert (f'tl.to("{selector}",{{scale:1.05,filter:"drop-shadow(0 0 14px #E8B84B)",'
            'duration:0.6,stagger:0.6,ease:"power2.out"},2);'
            f'tl.to("{selector}",{{scale:1,filter:"drop-shadow(0 0 0px rgba(0,0,0,0))",'
            'duration:0.2,stagger:0.6,ease:"power1.out"},2.6);') in child
    assert 'filter:"none"' not in child


def test_builder_rejects_an_animation_whose_target_the_scene_does_not_render(tmp_path):
    audio = tmp_path / "voice.mp3"
    audio.write_bytes(b"fake mp3")
    scenes = [{"scene_id": "S001", "start_seconds": 0.0, "end_seconds": 10.0}]
    project = tmp_path / "hyperframes"
    builder = HyperFramesCompositionBuilder()
    place_value = _single_scene_storyboard(visual={"component": "PlaceValue", "props": {"focus": "100000000"}})
    grid = _single_scene_storyboard(visual={"component": "TenThousandGrid", "props": {}})
    highlight_formula = {"scene_id": "S001", "action": "highlight", "target": "formula",
                         "start_seconds": 1.0, "duration_seconds": 0.6}
    pulse_grid = dict(highlight_formula, action="pulse", target="grid-items")
    split_parts = dict(highlight_formula, action="split", target="area-parts")
    # GSAP animates nothing when a selector matches no element and reports no
    # error: the storyboard would promise an animation the film never shows.
    with pytest.raises(CompositionError, match="target formula matches nothing in scene S001"):
        builder.build(project, place_value, _timeline(scenes, events=[highlight_formula]), audio)
    with pytest.raises(CompositionError, match="target grid-items matches nothing in scene S001"):
        builder.build(project, place_value, _timeline(scenes, events=[pulse_grid]), audio)
    with pytest.raises(CompositionError, match="target area-parts matches nothing in scene S001"):
        builder.build(project, grid, _timeline(scenes, events=[split_parts]), audio)
    builder.build(project, grid, _timeline(scenes, events=[highlight_formula, pulse_grid]), audio)
    child = (project / "compositions" / "scene-comp-001.html").read_text(encoding="utf-8")
    assert 'tl.fromTo("#scene-001-S001 .visual-stage .cluster",{scale:0.88,opacity:0.55},' in child
    assert 'tl.to("#scene-001-S001 .visual-stage .model-math, #scene-001-S001 .visual-stage .time-equation, #scene-001-S001 .visual-stage .clock-number",' in child


def test_sample_lesson_animation_plans_bind_and_reach_the_film(tmp_path):
    path = ROOT / "projects" / "MATH-G4-001" / "07_分镜.json"
    if not path.is_file():
        pytest.skip("production storyboard not present in this checkout")
    from edumotion.composition import _fmt
    from edumotion.timeline import _build_animation_events

    storyboard = json.loads(path.read_text(encoding="utf-8"))
    scenes = storyboard["scenes"]
    # Every plan except a leading entrance follows the narration: a text trigger,
    # never an offset, so the picture moves when the teacher says the words.
    planned = 0
    for scene in scenes:
        plan = scene.get("animation_plan", [])
        planned += len(plan)
        assert all(entry.get("trigger_text") for entry in plan[1:]), scene["scene_id"]
    assert planned >= 8
    # The real resolver binds the triggers; the real builder checks that every
    # target exists in the scene it animates and emits GSAP for it.
    starts: list[float] = []
    timed_scenes = []
    for scene in scenes:
        timed_scenes.append({
            "scene_id": scene["scene_id"], "start_seconds": float(len(starts)),
            "end_seconds": float(len(starts) + 100), "alignment_start_index": len(starts),
        })
        starts.extend(0.1 * index for index in range(len(scene["narration"]["spoken_text"])))
    events = _build_animation_events(scenes, timed_scenes, starts)
    assert [event["event_id"] for event in events] == [
        "S002-A01", "S002-A02", "S004-A01", "S004-A02", "S005-A01", "S005-A02", "S006-A01", "S006-A02",
    ]
    assert all(event["trigger_text"] for event in events if event["event_id"].endswith("A02"))
    audio = tmp_path / "voice.mp3"
    audio.write_bytes(b"fake mp3")
    project = tmp_path / "hyperframes"
    HyperFramesCompositionBuilder().build(project, storyboard, {
        "fps": 30, "total_duration_seconds": timed_scenes[-1]["end_seconds"],
        "scenes": timed_scenes, "captions": [], "animation_events": events,
    }, audio)
    compositions = {path.name: path.read_text(encoding="utf-8") for path in (project / "compositions").glob("*.html")}
    # Planned scenes lost their built-in entrance, so the entrance must be in
    # the plan: S002 re-creates it, S004 enters with the grid waiting to be lit.
    assert 'tl.fromTo("#scene-002-S002 .visual-stage .number-group",{opacity:0,y:16},' in compositions["scene-comp-002.html"]
    assert 'tl.fromTo("#scene-004-S004 .visual-stage .cluster",{scale:0.88,opacity:0.55},' in compositions["scene-comp-004.html"]
    # The stagger must reach the GSAP: without it all 100 cells light up at once.
    pulse = next(event for event in events if event["event_id"] == "S004-A01")
    local = _fmt(pulse["start_seconds"] - timed_scenes[3]["start_seconds"])
    assert (f'{{scale:1,opacity:1,duration:0.3,stagger:0.025,ease:"back.out(1.2)"}},{local});'
            in compositions["scene-comp-004.html"])
    assert ".mini-dot" not in compositions["scene-comp-004.html"]
    assert 'tl.fromTo("#scene-005-S005 .visual-stage .time-bars i",{opacity:0,y:0},' in compositions["scene-comp-005.html"]
    assert 'tl.fromTo("#scene-006-S006 .visual-stage .time-bars i",{opacity:0,y:0},' in compositions["scene-comp-006.html"]
    # Unplanned scenes keep their built-in entrances.
    assert 'tl.fromTo("#scene-003-S003 .mini-dot",{opacity:0,scale:0},' in compositions["scene-comp-003.html"]
    assert 'scaleX:0,transformOrigin:"left center"' not in compositions["scene-comp-005.html"]
