import base64
import hashlib
import json
from pathlib import Path
from subprocess import CompletedProcess
from urllib.error import HTTPError
from io import BytesIO

import pytest

from edumotion.providers.elevenlabs import ElevenLabsTTS, ProviderError
from edumotion.validators import validate_alignment_payload


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.payload


def payload_for(text="你好"):
    return {
        "audio_base64": base64.b64encode(b"fake-mp3-bytes").decode("ascii"),
        "alignment": {
            "characters": list(text),
            "character_start_times_seconds": [index * 0.2 for index in range(len(text))],
            "character_end_times_seconds": [index * 0.2 + 0.15 for index in range(len(text))],
        },
        "normalized_alignment": None,
    }


def test_elevenlabs_writes_audio_and_original_character_alignment(tmp_path):
    response = FakeResponse(json.dumps(payload_for()).encode("utf-8"))
    calls = []

    def opener(request, timeout):
        calls.append((request, timeout))
        return response

    audio = tmp_path / "voice.mp3"
    alignment = tmp_path / "alignment.json"
    provider = ElevenLabsTTS(api_key="test-key", voice_id="test-voice", opener=opener)
    result = provider.synthesize("你好", audio, alignment)
    assert audio.read_bytes() == b"fake-mp3-bytes"
    saved = json.loads(alignment.read_text(encoding="utf-8"))
    assert saved["text"] == "你好"
    assert saved["alignment"]["characters"] == ["你", "好"]
    assert result["characters_aligned"] == 2
    assert len(calls) == 1
    assert "with-timestamps" in calls[0][0].full_url


def test_elevenlabs_requires_credentials_and_refuses_overwrite(tmp_path):
    with pytest.raises(ProviderError, match="API_KEY"):
        ElevenLabsTTS(voice_id="voice").synthesize("你好", tmp_path / "a.mp3", tmp_path / "a.json")
    audio = tmp_path / "voice.mp3"
    audio.write_bytes(b"existing")
    provider = ElevenLabsTTS(api_key="key", voice_id="voice")
    with pytest.raises(ProviderError, match="overwrite"):
        provider.synthesize("你好", audio, tmp_path / "alignment.json")


def test_elevenlabs_rejects_alignment_that_does_not_match_text(tmp_path):
    response = FakeResponse(json.dumps(payload_for("错误")).encode("utf-8"))
    provider = ElevenLabsTTS(
        api_key="key",
        voice_id="voice",
        opener=lambda request, timeout: response,
    )
    with pytest.raises(ProviderError, match="does not match"):
        provider.synthesize("你好", tmp_path / "voice.mp3", tmp_path / "alignment.json")
    assert not (tmp_path / "voice.mp3").exists()


def test_elevenlabs_sanitizes_http_errors(tmp_path):
    def opener(request, timeout):
        raise HTTPError(request.full_url, 401, "Unauthorized", {}, BytesIO(b"secret diagnostic"))

    provider = ElevenLabsTTS(api_key="key", voice_id="voice", opener=opener)
    with pytest.raises(ProviderError, match="HTTP 401"):
        provider.synthesize("你好", tmp_path / "voice.mp3", tmp_path / "alignment.json")


def test_scene_voice_segments_merge_alignment_and_cache(monkeypatch, tmp_path):
    import hashlib
    from pathlib import Path
    from subprocess import CompletedProcess
    import edumotion.providers.elevenlabs as elevenlabs_module

    calls = []

    class FakeSegmentProvider(ElevenLabsTTS):
        def synthesize(self, text, audio_path, alignment_path, output_format="mp3_44100_128", overwrite=False):
            calls.append(text)
            audio_bytes = f"segment:{text}".encode("utf-8")
            audio_path.parent.mkdir(parents=True, exist_ok=True)
            audio_path.write_bytes(audio_bytes)
            alignment = payload_for(text)["alignment"]
            alignment_path.write_text(json.dumps({
                "schema_version": 1, "provider": "elevenlabs", "voice_id": self.voice_id,
                "model_id": self.model_id, "text": text, "alignment": alignment,
                "audio_sha256": hashlib.sha256(audio_bytes).hexdigest(),
            }), encoding="utf-8")
            return {"audio_path": str(audio_path), "alignment_path": str(alignment_path)}

    def fake_run(command, **kwargs):
        if command[0] == "ffprobe":
            target = Path(command[-1])
            duration = 2.12 if target.name.startswith(".08_旁白.") else 1.0
            return CompletedProcess(command, 0, stdout=json.dumps({"format": {"duration": str(duration)}}), stderr="")
        output = Path(command[-1])
        output.write_bytes(b"merged-audio")
        return CompletedProcess(command, 0, stdout="", stderr="")

    monkeypatch.setattr(elevenlabs_module.subprocess, "run", fake_run)
    provider = FakeSegmentProvider(api_key="test-key", voice_id="test-voice")
    scenes = [
        {"scene_id": "S001", "narration": {"spoken_text": "你好"}},
        {"scene_id": "S002", "narration": {"spoken_text": "世界"}},
    ]
    audio = tmp_path / "08_旁白.mp3"
    alignment_path = tmp_path / "08_旁白原始对齐.json"

    result = provider.synthesize_segments(scenes, audio, alignment_path, pause_seconds=0.12)
    assert result["duration_seconds"] == 2.12
    assert calls == ["你好", "世界"]
    saved = json.loads(alignment_path.read_text(encoding="utf-8"))
    assert saved["text"] == "你好\n世界"
    assert saved["alignment"]["characters"] == ["你", "好", "\n", "世", "界"]
    assert saved["segments"][1]["start_seconds"] == 1.12

    cached = provider.synthesize_segments(scenes, audio, alignment_path, pause_seconds=0.12)
    assert cached["cached"] is True
    assert calls == ["你好", "世界"]


def test_scene_voice_segments_reject_oversized_scene(tmp_path):
    provider = ElevenLabsTTS(api_key="key", voice_id="voice")
    scenes = [{"scene_id": "S001", "narration": {"spoken_text": "字" * 4501}}]
    with pytest.raises(ProviderError, match="exceeds 4500"):
        provider.synthesize_segments(scenes, tmp_path / "voice.mp3", tmp_path / "alignment.json")


class _SegmentRig:
    """A free stand-in for the paid per-scene synth plus a fake ffmpeg/ffprobe merge.

    ``calls`` records every text that would have been billed. The fake ffmpeg writes a merged
    file; the fake ffprobe derives the merged duration from that command line, so time_scale is 1.
    """

    def __init__(self, monkeypatch, segment_duration=1.0, merged_duration=None):
        import edumotion.providers.elevenlabs as elevenlabs_module

        self.calls: list[str] = []
        self.ffmpeg_commands: list[list[str]] = []
        self.segment_duration = segment_duration
        self.merged_duration = merged_duration
        rig = self

        class FakeSegmentProvider(ElevenLabsTTS):
            def synthesize(self, text, audio_path, alignment_path, output_format="mp3_44100_128", overwrite=False):
                rig.calls.append(text)
                audio_bytes = f"segment:{text}".encode("utf-8")
                audio_path.parent.mkdir(parents=True, exist_ok=True)
                audio_path.write_bytes(audio_bytes)
                alignment_path.write_text(json.dumps({
                    "schema_version": 1, "provider": "elevenlabs", "voice_id": self.voice_id,
                    "model_id": self.model_id, "text": text, "alignment": payload_for(text)["alignment"],
                    "audio_sha256": hashlib.sha256(audio_bytes).hexdigest(),
                }), encoding="utf-8")
                return {"audio_path": str(audio_path), "alignment_path": str(alignment_path)}

        def fake_run(command, **kwargs):
            if command[0] == "ffprobe":
                target = Path(command[-1])
                if target.parent.name == "08_旁白分段":
                    duration = rig.segment_duration
                else:
                    last = rig.ffmpeg_commands[-1]
                    segments = sum(1 for index, part in enumerate(last) if part == "-i" and "anullsrc" not in last[index + 1])
                    silence = sum(float(last[index + 1]) for index, part in enumerate(last) if part == "-t")
                    duration = rig.merged_duration if rig.merged_duration is not None else segments * rig.segment_duration + silence
                return CompletedProcess(command, 0, stdout=json.dumps({"format": {"duration": str(duration)}}), stderr="")
            rig.ffmpeg_commands.append(list(command))
            Path(command[-1]).write_bytes(b"merged-audio")
            return CompletedProcess(command, 0, stdout="", stderr="")

        monkeypatch.setattr(elevenlabs_module.subprocess, "run", fake_run)
        self.provider = FakeSegmentProvider(api_key="test-key", voice_id="test-voice")
        self.audio = None
        self.alignment_path = None

    def run(self, scenes, audio, alignment_path, **kwargs):
        self.audio, self.alignment_path = audio, alignment_path
        return self.provider.synthesize_segments(scenes, audio, alignment_path, **kwargs)

    def saved(self):
        return json.loads(self.alignment_path.read_text(encoding="utf-8"))

    def silence_inputs(self):
        """Durations of the anullsrc inputs in the last ffmpeg command, in order."""
        command = self.ffmpeg_commands[-1]
        return [float(command[index + 1]) for index, part in enumerate(command) if part == "-t"]


def test_scene_voice_segments_apply_per_scene_pauses_and_keep_alignment_legal(monkeypatch, tmp_path):
    rig = _SegmentRig(monkeypatch)
    scenes = [
        {"scene_id": "S001", "narration": {"spoken_text": "你好"}, "pause_after_seconds": 1},
        {"scene_id": "S002", "narration": {"spoken_text": "世界"}, "pause_after_seconds": 3},
        {"scene_id": "S003", "narration": {"spoken_text": "再见"}, "pause_after_seconds": 5},
    ]
    audio, alignment_path = tmp_path / "08_旁白.mp3", tmp_path / "08_旁白原始对齐.json"

    result = rig.run(scenes, audio, alignment_path)
    # 1 + pause 1 + 1 + pause 3 + 1: the last scene's pause is never inserted.
    assert result["duration_seconds"] == 7.0
    assert result["cached"] is False
    assert rig.silence_inputs() == [1.0, 3.0]
    assert rig.calls == ["你好", "世界", "再见"]

    saved = rig.saved()
    assert saved["text"] == "你好\n世界\n再见"
    assert saved["pause_seconds"] == 0.12
    assert [segment["pause_after_seconds"] for segment in saved["segments"]] == [1.0, 3.0, None]
    assert [segment["start_seconds"] for segment in saved["segments"]] == [0.0, 2.0, 6.0]
    assert (saved["output_format"], saved["sample_rate"], saved["bitrate_kbps"]) == ("mp3_44100_128", 44100, 128)

    alignment = saved["alignment"]
    assert "".join(alignment["characters"]) == "你好\n世界\n再见"
    assert validate_alignment_payload(saved) == []
    starts, ends = alignment["character_start_times_seconds"], alignment["character_end_times_seconds"]
    assert starts == sorted(starts) and ends == sorted(ends)
    # Scene separators are zero-length and sit at the end of each pause, where the next scene starts.
    for separator_index, expected in ((2, 2.0), (5, 6.0)):
        assert alignment["characters"][separator_index] == "\n"
        assert starts[separator_index] == ends[separator_index] == expected
    # Per-scene character timestamps are only offset by the merged position; never rescaled.
    assert starts[3] == 2.0 and ends[3] == 2.15

    cached = rig.run(scenes, audio, alignment_path)
    assert cached["cached"] is True
    assert rig.calls == ["你好", "世界", "再见"]


def test_scene_voice_segments_single_scene_inserts_no_pause(monkeypatch, tmp_path):
    rig = _SegmentRig(monkeypatch)
    audio, alignment_path = tmp_path / "08_旁白.mp3", tmp_path / "08_旁白原始对齐.json"
    result = rig.run([{"scene_id": "S001", "narration": {"spoken_text": "你好"}, "pause_after_seconds": 8}], audio, alignment_path)
    assert result["duration_seconds"] == 1.0
    assert rig.silence_inputs() == []
    saved = rig.saved()
    assert saved["alignment"]["characters"] == ["你", "好"]
    assert saved["segments"][0]["pause_after_seconds"] is None


@pytest.mark.parametrize("bad_value", [True, False, None, "1", float("nan"), float("inf"), -0.1, 8.5, [1]])
def test_scene_voice_segments_reject_invalid_pause_after_seconds_before_paying(monkeypatch, tmp_path, bad_value):
    rig = _SegmentRig(monkeypatch)
    scenes = [
        {"scene_id": "S001", "narration": {"spoken_text": "你好"}},
        {"scene_id": "S002", "narration": {"spoken_text": "世界"}, "pause_after_seconds": bad_value},
    ]
    with pytest.raises(ProviderError, match=r"S002.*pause_after_seconds"):
        rig.run(scenes, tmp_path / "08_旁白.mp3", tmp_path / "08_旁白原始对齐.json")
    assert rig.calls == []
    assert rig.ffmpeg_commands == []
    assert not (tmp_path / "08_旁白分段").exists()


@pytest.mark.parametrize("bad_pause", [float("nan"), float("inf"), -0.5, 1.5, "0.12", True])
def test_scene_voice_segments_reject_invalid_default_pause(monkeypatch, tmp_path, bad_pause):
    rig = _SegmentRig(monkeypatch)
    with pytest.raises(ProviderError, match="pause_seconds"):
        rig.run([{"scene_id": "S001", "narration": {"spoken_text": "你好"}}], tmp_path / "a.mp3", tmp_path / "a.json", pause_seconds=bad_pause)
    assert rig.calls == []


@pytest.mark.parametrize("bad_format", ["mp3_99999_128", "mp3_44100_999", "mp3_44100_8", "mp3_abc_128", None])
def test_unsupported_output_format_fails_before_any_paid_call(monkeypatch, tmp_path, bad_format):
    rig = _SegmentRig(monkeypatch)
    scenes = [{"scene_id": "S001", "narration": {"spoken_text": "你好"}}]
    with pytest.raises(ProviderError, match="output format"):
        rig.run(scenes, tmp_path / "08_旁白.mp3", tmp_path / "08_旁白原始对齐.json", output_format=bad_format)
    assert rig.calls == []


def test_merged_narration_cache_tracks_pause_plan_and_output_format(monkeypatch, tmp_path):
    rig = _SegmentRig(monkeypatch)
    audio, alignment_path = tmp_path / "08_旁白.mp3", tmp_path / "08_旁白原始对齐.json"
    scenes = [
        {"scene_id": "S001", "narration": {"spoken_text": "你好"}},
        {"scene_id": "S002", "narration": {"spoken_text": "世界"}},
    ]
    assert rig.run(scenes, audio, alignment_path)["cached"] is False
    assert rig.run(scenes, audio, alignment_path)["cached"] is True
    assert rig.calls == ["你好", "世界"]

    # A changed pause plan must not silently reuse the old merge, nor re-bill any scene.
    scenes[0]["pause_after_seconds"] = 0.5
    with pytest.raises(ProviderError, match="pause plan"):
        rig.run(scenes, audio, alignment_path)
    rebuilt = rig.run(scenes, audio, alignment_path, overwrite=True)
    assert rebuilt["cached"] is False and rebuilt["duration_seconds"] == 2.5
    assert [segment["pause_after_seconds"] for segment in rig.saved()["segments"]] == [0.5, None]
    assert rig.calls == ["你好", "世界"]

    # Same for a changed output format (and its sample-rate/bitrate derivation).
    with pytest.raises(ProviderError, match="output format"):
        rig.run(scenes, audio, alignment_path, output_format="mp3_44100_192")
    rebuilt = rig.run(scenes, audio, alignment_path, overwrite=True, output_format="mp3_44100_192")
    assert rebuilt["cached"] is False
    assert (rig.saved()["output_format"], rig.saved()["bitrate_kbps"]) == ("mp3_44100_192", 192)
    assert rig.ffmpeg_commands[-1][rig.ffmpeg_commands[-1].index("-b:a") + 1] == "192k"
    assert rig.run(scenes, audio, alignment_path, output_format="mp3_44100_192")["cached"] is True
    assert rig.calls == ["你好", "世界"]

    # Metadata merged before pauses/formats were recorded is stale, never silently reused.
    legacy = rig.saved()
    for key in ("output_format", "sample_rate", "bitrate_kbps"):
        legacy.pop(key)
    for segment in legacy["segments"]:
        segment.pop("pause_after_seconds")
    alignment_path.write_text(json.dumps(legacy, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ProviderError, match="overwrite"):
        rig.run(scenes, audio, alignment_path, output_format="mp3_44100_192")
    assert rig.run(scenes, audio, alignment_path, overwrite=True, output_format="mp3_44100_192")["cached"] is False
    assert rig.calls == ["你好", "世界"]
