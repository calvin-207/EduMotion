import json

from edumotion.composition import HyperFramesCompositionBuilder, build_storyboard_preview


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
    assert "100组 × 100万 = 1亿" in model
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


def test_marker_paper_embeds_open_handwriting_fonts_and_sheet_layout(tmp_path):
    audio = tmp_path / "voice.mp3"
    audio.write_bytes(b"fake mp3")
    cjk = tmp_path / "LXGWMarkerGothic-Regular.ttf"
    latin = tmp_path / "Kalam-Regular.ttf"
    latin_bold = tmp_path / "Kalam-Bold.ttf"
    for path in (cjk, latin, latin_bold):
        path.write_bytes(b"font-fixture")
    storyboard = {
        "project_id": "MARKER-TEST",
        "scenes": [{
            "scene_id": "S001",
            "title": "一亿有多大？",
            "learning_objective": "认识一亿",
            "narration": {"spoken_text": "一亿就是一万个一万。", "display_text": "一亿"},
            "visual": {"component": "PlaceValue", "props": {"focus": "100000000"}},
        }],
    }
    timeline = {
        "fps": 30,
        "total_duration_seconds": 5.0,
        "scenes": [{"scene_id": "S001", "start_seconds": 0.0, "end_seconds": 5.0}],
        "captions": [],
    }
    project = tmp_path / "hyperframes"
    index = HyperFramesCompositionBuilder().build(
        project, storyboard, timeline, audio,
        style_tokens={"style_id": "marker-sketch-v1", "colors": {"background": "#FAF9F5", "given": "#2456D6"}},
        font_file=cjk, latin_font_file=latin, latin_bold_font_file=latin_bold,
    )
    html = index.read_text(encoding="utf-8")
    child = (project / "compositions" / "scene-comp-001.html").read_text(encoding="utf-8")
    assert "LXGWMarkerGothic-Regular.ttf" in html
    assert "Kalam-Regular.ttf" in html
    assert "Kalam-Bold.ttf" in html
    assert 'class="scene-page-number"' in child
    assert 'class="sheet-question"' in child
    assert "marker-ink" in html
    assert "var(--given)" in html
    assert (project / "assets" / "fonts" / cjk.name).is_file()
