import json
from pathlib import Path

from edumotion.timeline import build_timeline, normalize_alignment, render_srt


def fixture():
    text = "你好，我们开始。"
    characters = list(text)
    starts = [index * 0.2 for index in range(len(characters))]
    ends = [value + 0.15 for value in starts]
    alignment = {
        "schema_version": 1,
        "provider": "elevenlabs",
        "voice_id": "test-voice",
        "model_id": "test-model",
        "text": text,
        "audio_sha256": "a" * 64,
        "audio_duration_seconds": 3.0,
        "alignment": {
            "characters": characters,
            "character_start_times_seconds": starts,
            "character_end_times_seconds": ends,
        },
    }
    storyboard = {
        "project_id": "TEST",
        "scenes": [
            {"scene_id": "S1", "title": "问候", "learning_objective": "测试", "narration": {"spoken_text": "你好，", "display_text": "你好"}},
            {"scene_id": "S2", "title": "开始", "learning_objective": "测试", "narration": {"spoken_text": "我们开始。", "display_text": "开始"}},
        ],
    }
    return storyboard, alignment


def test_build_timeline_maps_scene_text_to_real_character_times():
    storyboard, alignment = fixture()
    timeline, srt = build_timeline(storyboard, alignment)
    assert timeline["scenes"][0]["start_seconds"] == 0
    assert timeline["scenes"][1]["start_seconds"] == 0.8
    assert timeline["total_duration_seconds"] == 3.0
    assert "你好，" in srt
    assert "我们开始。" in srt
    assert "00:00:00,000" in srt


def test_normalize_alignment_attaches_measured_audio_duration(tmp_path):
    _, alignment = fixture()
    source = tmp_path / "raw.json"
    target = tmp_path / "normalized.json"
    source.write_text(json.dumps(alignment, ensure_ascii=False), encoding="utf-8")
    result = normalize_alignment(source, target, 3.0)
    assert result["audio_duration_seconds"] == 3.0
    assert json.loads(target.read_text(encoding="utf-8"))["provider"] == "elevenlabs"


def test_render_srt_is_empty_for_no_cues():
    assert render_srt([]) == ""
