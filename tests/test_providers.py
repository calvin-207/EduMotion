import base64
import json
from urllib.error import HTTPError
from io import BytesIO

import pytest

from edumotion.providers.elevenlabs import ElevenLabsTTS, ProviderError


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
