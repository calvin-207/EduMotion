import base64
import json
from pathlib import Path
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
