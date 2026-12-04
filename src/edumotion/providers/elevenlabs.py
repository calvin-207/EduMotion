from __future__ import annotations

import base64
import binascii
import hashlib
import json
import os
from pathlib import Path
import tempfile
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from ..validators import validate_alignment_payload


class ProviderError(RuntimeError):
    """A provider call failed or returned an invalid contract."""


class ElevenLabsTTS:
    """Synthesize speech and original-text character timings via ElevenLabs."""

    def __init__(
        self,
        api_key: str | None = None,
        voice_id: str | None = None,
        model_id: str | None = None,
        base_url: str = "https://api.elevenlabs.io",
        timeout: float = 90.0,
        opener: Callable[..., Any] = urlopen,
    ) -> None:
        self.api_key = api_key or os.getenv("ELEVENLABS_API_KEY")
        self.voice_id = voice_id or os.getenv("ELEVENLABS_VOICE_ID")
        self.model_id = model_id or os.getenv("ELEVENLABS_MODEL_ID") or "eleven_multilingual_v2"
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.opener = opener

    @staticmethod
    def _atomic_write_many(outputs: list[tuple[Path, bytes]]) -> None:
        temporary_files: dict[Path, Path] = {}
        backups: dict[Path, Path] = {}
        replaced: list[Path] = []
        try:
            for target, payload in outputs:
                target.parent.mkdir(parents=True, exist_ok=True)
                descriptor, temporary = tempfile.mkstemp(
                    prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
                )
                temporary_path = Path(temporary)
                temporary_files[target] = temporary_path
                with os.fdopen(descriptor, "wb") as handle:
                    handle.write(payload)
                    handle.flush()
                    os.fsync(handle.fileno())
            for target, _ in outputs:
                if target.exists():
                    descriptor, backup = tempfile.mkstemp(
                        prefix=f".{target.name}.", suffix=".bak", dir=target.parent
                    )
                    os.close(descriptor)
                    backup_path = Path(backup)
                    backup_path.unlink(missing_ok=True)
                    os.replace(target, backup_path)
                    backups[target] = backup_path
            for target, _ in outputs:
                os.replace(temporary_files[target], target)
                replaced.append(target)
        except OSError:
            for target in replaced:
                target.unlink(missing_ok=True)
            for target, backup in backups.items():
                if backup.exists():
                    os.replace(backup, target)
            raise
        finally:
            for temporary in temporary_files.values():
                temporary.unlink(missing_ok=True)
            for backup in backups.values():
                backup.unlink(missing_ok=True)

    def synthesize(
        self,
        text: str,
        audio_path: Path,
        alignment_path: Path,
        output_format: str = "mp3_44100_128",
        overwrite: bool = False,
    ) -> dict[str, Any]:
        if not isinstance(text, str) or not text.strip():
            raise ProviderError("speech text must not be empty")
        if not self.api_key:
            raise ProviderError("ELEVENLABS_API_KEY is not configured")
        if not self.voice_id:
            raise ProviderError("ELEVENLABS_VOICE_ID is not configured")
        audio_path, alignment_path = Path(audio_path), Path(alignment_path)
        if audio_path.resolve() == alignment_path.resolve():
            raise ProviderError("audio and alignment outputs must be different files")
        if not overwrite and (audio_path.exists() or alignment_path.exists()):
            raise ProviderError("refusing to overwrite existing TTS artifacts")

        endpoint = (
            f"{self.base_url}/v1/text-to-speech/{quote(self.voice_id, safe='')}"
            f"/with-timestamps?output_format={quote(output_format, safe='')}"
        )
        body = json.dumps({"text": text, "model_id": self.model_id}, ensure_ascii=False).encode("utf-8")
        request = Request(
            endpoint,
            data=body,
            headers={
                "xi-api-key": self.api_key,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with self.opener(request, timeout=self.timeout) as response:
                response_body = response.read()
        except HTTPError as exc:
            raise ProviderError(f"ElevenLabs returned HTTP {exc.code}") from exc
        except URLError as exc:
            raise ProviderError(f"ElevenLabs connection failed: {exc.reason}") from exc
        except TimeoutError as exc:
            raise ProviderError("ElevenLabs request timed out") from exc

        try:
            result = json.loads(response_body.decode("utf-8"))
            audio_bytes = base64.b64decode(result["audio_base64"], validate=True)
            alignment = result["alignment"]
        except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError, binascii.Error) as exc:
            raise ProviderError("ElevenLabs response is missing valid audio_base64 or alignment data") from exc
        if not audio_bytes:
            raise ProviderError("ElevenLabs returned an empty audio file")
        if not isinstance(alignment, dict):
            raise ProviderError("ElevenLabs did not return original-text character alignment")
        if "".join(alignment.get("characters", [])) != text:
            raise ProviderError("ElevenLabs alignment text does not match the submitted narration")
        alignment_errors = validate_alignment_payload({"alignment": alignment})
        if alignment_errors:
            raise ProviderError("invalid ElevenLabs alignment: " + "; ".join(alignment_errors))

        metadata = {
            "schema_version": 1,
            "provider": "elevenlabs",
            "voice_id": self.voice_id,
            "model_id": self.model_id,
            "text": text,
            "alignment": alignment,
            "normalized_alignment": result.get("normalized_alignment"),
            "audio_sha256": hashlib.sha256(audio_bytes).hexdigest(),
        }
        alignment_bytes = (json.dumps(metadata, ensure_ascii=False, indent=2) + "\\n").encode("utf-8")
        try:
            self._atomic_write_many([
                (audio_path, audio_bytes),
                (alignment_path, alignment_bytes),
            ])
        except OSError as exc:
            raise ProviderError(f"could not persist TTS artifacts: {exc}") from exc
        return {
            "audio_path": str(audio_path),
            "alignment_path": str(alignment_path),
            "audio_bytes": len(audio_bytes),
            "audio_sha256": metadata["audio_sha256"],
            "characters_aligned": len(alignment["characters"]),
        }
