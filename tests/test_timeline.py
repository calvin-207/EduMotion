import json

import pytest

from edumotion.pipeline import PipelineError
from edumotion.timeline import build_timeline, normalize_alignment, render_srt
from edumotion.validators import validate_alignment_payload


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
    assert round(timeline["scenes"][1]["start_seconds"], 6) == 0.6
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


def paused_fixture(scene_starts=(("你好，世界。", 0.05), ("我们开始。", 4.2)), audio_duration=6.0):
    """Scenes whose first spoken character starts where stated; 0.2 s per character, 0.15 s long.

    The separator between scenes is zero-length at the start of the next scene, like the merged
    narration produced by ``synthesize_segments`` after an explicit pause.
    """
    characters, starts, ends = [], [], []
    for index, (text, first_start) in enumerate(scene_starts):
        if index:
            characters.append("\n")
            starts.append(first_start)
            ends.append(first_start)
        for offset, character in enumerate(text):
            starts.append(round(first_start + 0.2 * offset, 6))
            ends.append(round(first_start + 0.2 * offset + 0.15, 6))
            characters.append(character)
    alignment = {
        "schema_version": 1, "provider": "elevenlabs", "voice_id": "test-voice", "model_id": "test-model",
        "text": "".join(characters), "audio_sha256": "a" * 64, "audio_duration_seconds": audio_duration,
        "alignment": {
            "characters": characters,
            "character_start_times_seconds": starts,
            "character_end_times_seconds": ends,
        },
    }
    storyboard = {
        "project_id": "TEST",
        "scenes": [
            {"scene_id": f"S{index:03d}", "title": text, "learning_objective": "测试",
             "narration": {"spoken_text": text, "display_text": text}}
            for index, (text, _) in enumerate(scene_starts, start=1)
        ],
    }
    return storyboard, alignment


def test_build_timeline_starts_at_zero_and_holds_every_picture_to_the_next_scene():
    storyboard, alignment = paused_fixture()
    timeline, srt = build_timeline(storyboard, alignment)
    first, second = timeline["scenes"]
    # The first picture covers the provider's leading silence...
    assert first["start_seconds"] == 0.0
    assert first["end_seconds"] == second["start_seconds"] == 4.2
    assert first["duration_seconds"] == 4.2
    # ...and the first picture spans the whole 3 s pause after its speech ends.
    assert first["speech_end_seconds"] == 1.2
    assert second["end_seconds"] == second["speech_end_seconds"] + 0.6 == 5.75
    assert timeline["total_duration_seconds"] == 6.0
    # Character and caption timestamps keep the provider's values; nothing is shifted to zero.
    # "你好，世界。" is one packed line (the separator after it ends the line for good).
    assert [(cue["text"], cue["start_seconds"], cue["end_seconds"]) for cue in timeline["captions"]] == [
        ("你好，世界。", 0.05, 1.2),
        ("我们开始。", 4.2, 5.15),
    ]
    assert "00:00:00,050 --> 00:00:01,200\n你好，世界。" in srt


def test_build_timeline_keeps_pictures_contiguous_across_several_pauses():
    storyboard, alignment = paused_fixture((("你好。", 0.05), ("世界。", 4.2), ("再见。", 8.0)), audio_duration=9.0)
    timeline, _ = build_timeline(storyboard, alignment)
    scenes = timeline["scenes"]
    assert [scene["start_seconds"] for scene in scenes] == [0.0, 4.2, 8.0]
    assert [scene["end_seconds"] for scene in scenes] == [4.2, 8.0, 9.0]
    for picture, following in zip(scenes, scenes[1:]):
        assert picture["end_seconds"] == following["start_seconds"]
    middle = scenes[1]
    assert middle["speech_end_seconds"] == 4.75 and middle["duration_seconds"] == 3.8


@pytest.mark.parametrize("hold_seconds, expected_end", [(0.0, 5.15), (0.6, 5.75), (2.0, 6.0), (3.0, 6.0)])
def test_build_timeline_last_picture_holds_then_stops_at_the_audio_end(hold_seconds, expected_end):
    storyboard, alignment = paused_fixture()
    timeline, _ = build_timeline(storyboard, alignment, hold_seconds=hold_seconds)
    last = timeline["scenes"][-1]
    assert last["speech_end_seconds"] == 5.15
    assert last["end_seconds"] == min(5.15 + hold_seconds, 6.0) == expected_end
    assert last["end_seconds"] <= timeline["total_duration_seconds"] == 6.0


@pytest.mark.parametrize("bad_hold", [-0.1, 3.5, float("nan"), float("inf"), True, "0.6"])
def test_build_timeline_rejects_invalid_hold_seconds(bad_hold):
    storyboard, alignment = paused_fixture()
    with pytest.raises(PipelineError, match="hold_seconds"):
        build_timeline(storyboard, alignment, hold_seconds=bad_hold)


def test_build_timeline_fails_closed_on_a_zero_length_picture():
    storyboard, alignment = paused_fixture((("你", 0.0), ("好", 0.2), ("啊", 0.2)))
    # Make the last two scenes zero-length speech so the middle picture cannot occupy any time.
    starts = alignment["alignment"]["character_start_times_seconds"]
    ends = alignment["alignment"]["character_end_times_seconds"]
    for index in range(2, len(ends)):
        ends[index] = starts[index]
    assert validate_alignment_payload(alignment) == []
    with pytest.raises(PipelineError, match="S002.*zero-length"):
        build_timeline(storyboard, alignment)


def test_animation_offset_may_land_inside_a_scene_pause():
    storyboard, alignment = paused_fixture()
    storyboard["scenes"][0]["animation_plan"] = [
        {"action": "pulse", "target": "visual", "offset_seconds": 3.0, "duration_seconds": 0.5},
    ]
    timeline, _ = build_timeline(storyboard, alignment)
    event = timeline["animation_events"][0]
    assert (event["scene_id"], event["start_seconds"], event["duration_seconds"]) == ("S001", 3.0, 0.5)
    # trigger_text keeps resolving to the untouched provider timestamp.
    storyboard["scenes"][0]["animation_plan"] = [{"action": "reveal", "target": "visual", "trigger_text": "世界"}]
    timeline, _ = build_timeline(storyboard, alignment)
    assert timeline["animation_events"][0]["start_seconds"] == 0.65


def caption_fixture(scene_texts, char_seconds=0.2, clause_pause=0.3, sentence_pause=0.5, separator="\n"):
    """One scene per text, joined by ``separator`` like the merged narration.

    Every character lasts ``char_seconds``; clause punctuation (，、：) is followed by
    ``clause_pause`` of silence and sentence punctuation (。！？!?) by ``sentence_pause``.
    The first character starts at 0.0.
    """
    characters, starts, ends = [], [], []
    clock = 0.0
    for index, text in enumerate(scene_texts):
        if index:
            characters.append(separator)
            starts.append(round(clock, 6))
            ends.append(round(clock, 6))
        for character in text:
            starts.append(round(clock, 6))
            ends.append(round(clock + char_seconds, 6))
            characters.append(character)
            clock += char_seconds
            if character in "。！？!?":
                clock += sentence_pause
            elif character in "，、：":
                clock += clause_pause
    alignment = {
        "schema_version": 1, "provider": "elevenlabs", "voice_id": "test-voice", "model_id": "test-model",
        "text": "".join(characters), "audio_sha256": "a" * 64, "audio_duration_seconds": round(clock + 1.0, 6),
        "alignment": {
            "characters": characters,
            "character_start_times_seconds": starts,
            "character_end_times_seconds": ends,
        },
    }
    storyboard = {
        "project_id": "TEST",
        "scenes": [
            {"scene_id": f"S{index:03d}", "title": text, "learning_objective": "测试",
             "narration": {"spoken_text": text, "display_text": text}}
            for index, text in enumerate(scene_texts, start=1)
        ],
    }
    return storyboard, alignment


def cues_of(storyboard, alignment):
    timeline, _ = build_timeline(storyboard, alignment)
    return [(cue["text"], cue["start_seconds"], cue["end_seconds"]) for cue in timeline["captions"]]


def test_caption_packs_clauses_onto_one_line_and_renders_the_packed_srt():
    storyboard, alignment = caption_fixture(["你觉得，一亿粒米有多少呢？答案是三年多！"])
    timeline, srt = build_timeline(storyboard, alignment)
    # The clause "你觉得，" joins the question that follows; the sentence end closes the line
    # for good, so the exclamation stands alone. Times are the first and last character's.
    assert cues_of(storyboard, alignment) == [
        ("你觉得，一亿粒米有多少呢？", 0.0, 2.9),
        ("答案是三年多！", 3.4, 4.8),
    ]
    assert srt == (
        "1\n00:00:00,000 --> 00:00:02,900\n你觉得，一亿粒米有多少呢？\n\n"
        "2\n00:00:03,400 --> 00:00:04,800\n答案是三年多！\n"
    )


def test_caption_packs_while_both_limits_hold_and_stops_at_either():
    storyboard, alignment = caption_fixture(["所以，一亿里面有一万个一万，也就是10000乘10000，等于100000000。"])
    assert [text for text, _, _ in cues_of(storyboard, alignment)] == [
        "所以，一亿里面有一万个一万，", "也就是10000乘10000，", "等于100000000。",
    ]
    # 18 characters is the most one line may hold...
    assert [text for text, _, _ in cues_of(*caption_fixture(["一二三四五六七八九十，一二三四五六七八九十。"]))] == [
        "一二三四五六七八九十，", "一二三四五六七八九十。",
    ]
    assert cues_of(*caption_fixture(["一二三四五六七八，九十。"])) == [("一二三四五六七八，九十。", 0.0, 2.7)]
    # ...and a pause that would stretch the line past 4.5 s also ends it.
    assert cues_of(*caption_fixture(["你好，世界。"], clause_pause=5.0)) == [("你好，", 0.0, 0.6), ("世界。", 5.6, 6.2)]
    assert cues_of(*caption_fixture(["你好，世界。"])) == [("你好，世界。", 0.0, 1.5)]


@pytest.mark.parametrize("text, expected", [
    ("好。是。", ["好。", "是。"]),
    ("真的吗？！", ["真的吗？！"]),
    ("一二三四五六七八九十12345678，好。", ["一二三四五六七八九十12345678，", "好。"]),
])
def test_caption_always_ends_at_sentence_punctuation(text, expected):
    assert [cue[0] for cue in cues_of(*caption_fixture([text]))] == expected


@pytest.mark.parametrize("text, expected", [
    ("145天大约是0.4年，所以一万天大约是27.4年。", ["145天大约是0.4年，", "所以一万天大约是27.4年。"]),
    ("大约1,000天，也就是三年。", ["大约1,000天，也就是三年。"]),
    # A limit cut is positional; were ":" a boundary the pieces would be different.
    ("一二三四五六七八九十12:30一二三四五六七八九十。", ["一二三四五六七八九十12:30一二三", "四五六七八九十。"]),
    ("Pi is about 3.14, ok.", ["Pi is about 3.14,", "ok."]),
])
def test_caption_never_breaks_inside_a_number(text, expected):
    assert [cue[0] for cue in cues_of(*caption_fixture([text]))] == expected


def test_caption_cuts_a_run_without_punctuation_at_the_limits():
    # 18 characters fill 3.6 s: the character limit cuts first.
    assert cues_of(*caption_fixture(["数" * 30])) == [("数" * 18, 0.0, 3.6), ("数" * 12, 3.6, 6.0)]
    # At 0.4 s per character 11 characters fill 4.4 s and the twelfth would pass 4.5 s:
    # the time limit cuts first.
    assert cues_of(*caption_fixture(["数" * 30], char_seconds=0.4)) == [
        ("数" * 11, 0.0, 4.4), ("数" * 11, 4.4, 8.8), ("数" * 8, 8.8, 12.0),
    ]


@pytest.mark.parametrize("separator", ["\n", "\r"])
def test_caption_never_packs_across_a_scene_separator(separator):
    assert cues_of(*caption_fixture(["你好，", "世界。"], separator=separator)) == [
        ("你好，", 0.0, 0.6), ("世界。", 0.9, 1.5),
    ]


def test_caption_times_are_the_provider_timestamps_in_speech_order():
    text = "答案是三年多！一亿秒大约是三点一七年，这是假设每秒数一个数，而且一秒也不停。"
    storyboard, alignment = caption_fixture([text])
    timeline, _ = build_timeline(storyboard, alignment)
    cues = timeline["captions"]
    starts = alignment["alignment"]["character_start_times_seconds"]
    ends = alignment["alignment"]["character_end_times_seconds"]
    position = 0
    for cue in cues:
        length = len(cue["text"])
        # No shifting, no estimation: the provider's own first and last character times.
        assert (cue["start_seconds"], cue["end_seconds"]) == (starts[position], ends[position + length - 1])
        assert cue["end_seconds"] > cue["start_seconds"]
        position += length
    assert position == len(text)
    assert all(earlier["end_seconds"] <= later["start_seconds"] for earlier, later in zip(cues, cues[1:]))


def test_animation_plan_cannot_target_the_learning_objective():
    # The film renders no learning objective; such a plan is rejected before compose time.
    storyboard, alignment = paused_fixture()
    storyboard["scenes"][0]["animation_plan"] = [{"action": "reveal", "target": "objective"}]
    with pytest.raises(PipelineError, match="unsupported animation target: objective"):
        build_timeline(storyboard, alignment)
