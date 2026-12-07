from __future__ import annotations

import base64
import binascii
import hashlib
import json
import math
import re
import subprocess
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
        alignment_bytes = (json.dumps(metadata, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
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

    @staticmethod
    def _file_sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with Path(path).open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _probe_duration(path: Path, ffprobe_bin: str) -> float:
        try:
            result = subprocess.run(
                [ffprobe_bin, "-v", "error", "-show_entries", "format=duration",
                 "-of", "json", str(path)],
                check=True, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=45,
            )
            duration = float(json.loads(result.stdout).get("format", {}).get("duration") or 0)
        except (OSError, subprocess.SubprocessError, ValueError, json.JSONDecodeError) as exc:
            raise ProviderError(f"could not inspect audio duration for {path.name}: {exc}") from exc
        if not math.isfinite(duration) or duration <= 0:
            raise ProviderError(f"audio duration is invalid for {path.name}")
        return duration

    def synthesize_segments(
        self,
        scenes: list[dict[str, Any]],
        audio_path: Path,
        alignment_path: Path,
        output_format: str = "mp3_44100_128",
        overwrite: bool = False,
        pause_seconds: float = 0.12,
        ffmpeg_bin: str = "ffmpeg",
        ffprobe_bin: str = "ffprobe",
    ) -> dict[str, Any]:
        """Generate/cache one voice segment per scene and merge exact character timings."""
        if not scenes:
            raise ProviderError("storyboard must contain at least one scene")
        if not 0 <= pause_seconds <= 1:
            raise ProviderError("pause_seconds must be between zero and one")
        audio_path, alignment_path = Path(audio_path), Path(alignment_path)
        if audio_path.resolve() == alignment_path.resolve():
            raise ProviderError("audio and alignment outputs must be different files")
        if not self.api_key or not self.voice_id:
            raise ProviderError("ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID are required")

        scene_rows: list[tuple[str, str]] = []
        seen_ids: set[str] = set()
        for index, scene in enumerate(scenes, start=1):
            scene_id = str(scene.get("scene_id") or f"S{index:03d}")
            text = str(scene.get("narration", {}).get("spoken_text", ""))
            if not text.strip():
                raise ProviderError(f"scene {scene_id} has no narration")
            if len(text) > 4500:
                raise ProviderError(f"scene {scene_id} exceeds 4500 characters; split the storyboard scene")
            slug = re.sub(r"[^A-Za-z0-9_-]+", "-", scene_id).strip("-") or f"S{index:03d}"
            if slug in seen_ids:
                raise ProviderError(f"duplicate scene id for voice segment: {scene_id}")
            seen_ids.add(slug)
            scene_rows.append((slug, text))
        full_text = "\n".join(text for _, text in scene_rows)

        if audio_path.exists() or alignment_path.exists():
            if audio_path.is_file() and alignment_path.is_file():
                try:
                    existing = json.loads(alignment_path.read_text(encoding="utf-8"))
                    if (
                        existing.get("text") == full_text
                        and existing.get("voice_id") == self.voice_id
                        and existing.get("model_id") == self.model_id
                        and existing.get("audio_sha256") == self._file_sha256(audio_path)
                    ):
                        duration = self._probe_duration(audio_path, ffprobe_bin)
                        return {
                            "audio_path": str(audio_path), "alignment_path": str(alignment_path),
                            "audio_bytes": audio_path.stat().st_size,
                            "audio_sha256": existing["audio_sha256"],
                            "characters_aligned": len(existing["alignment"]["characters"]),
                            "duration_seconds": duration, "cached": True,
                        }
                except (OSError, KeyError, TypeError, json.JSONDecodeError, ProviderError):
                    pass
            if not overwrite:
                raise ProviderError("existing combined narration is stale or incomplete; use overwrite to rebuild")

        segment_dir = audio_path.parent / "08_旁白分段"
        segment_dir.mkdir(parents=True, exist_ok=True)
        segment_paths: list[Path] = []
        segment_meta: list[dict[str, Any]] = []
        segment_durations: list[float] = []
        for slug, text in scene_rows:
            segment_audio = segment_dir / f"{slug}.mp3"
            segment_alignment = segment_dir / f"{slug}.json"
            metadata: dict[str, Any] | None = None
            if segment_audio.is_file() and segment_alignment.is_file():
                try:
                    cached = json.loads(segment_alignment.read_text(encoding="utf-8"))
                    if (
                        cached.get("text") == text
                        and cached.get("voice_id") == self.voice_id
                        and cached.get("model_id") == self.model_id
                        and cached.get("audio_sha256") == self._file_sha256(segment_audio)
                    ):
                        metadata = cached
                except (OSError, KeyError, TypeError, json.JSONDecodeError):
                    metadata = None
            if metadata is None:
                if (segment_audio.exists() or segment_alignment.exists()) and not overwrite:
                    raise ProviderError(f"stale voice segment {slug}; rerun with overwrite")
                segment_audio.unlink(missing_ok=True)
                segment_alignment.unlink(missing_ok=True)
                self.synthesize(text, segment_audio, segment_alignment, output_format, overwrite=False)
                metadata = json.loads(segment_alignment.read_text(encoding="utf-8"))
            errors = validate_alignment_payload(metadata)
            if errors or "".join(metadata["alignment"]["characters"]) != text:
                raise ProviderError(f"invalid cached voice alignment for {slug}: {'; '.join(errors)}")
            duration = self._probe_duration(segment_audio, ffprobe_bin)
            segment_paths.append(segment_audio)
            segment_meta.append(metadata)
            segment_durations.append(duration)

        parts = output_format.split("_")
        try:
            sample_rate = int(parts[1]) if len(parts) > 1 else 44100
            bitrate = int(parts[2]) if len(parts) > 2 else 128
        except ValueError as exc:
            raise ProviderError(f"unsupported ElevenLabs output format: {output_format}") from exc
        if sample_rate not in {22050, 24000, 44100, 48000} or not 32 <= bitrate <= 320:
            raise ProviderError(f"unsupported ElevenLabs output format: {output_format}")

        audio_path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{audio_path.stem}.", suffix=audio_path.suffix or ".mp3", dir=audio_path.parent
        )
        os.close(descriptor)
        temporary_audio = Path(temporary_name)
        try:
            command = [ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-y"]
            filter_parts: list[str] = []
            concat_inputs: list[str] = []
            input_index = 0
            for index, segment_audio in enumerate(segment_paths):
                command.extend(["-i", str(segment_audio)])
                filter_parts.append(
                    f"[{input_index}:a]aresample={sample_rate},"
                    f"aformat=sample_fmts=fltp:channel_layouts=stereo[a{index}]"
                )
                concat_inputs.append(f"[a{index}]")
                input_index += 1
                if index < len(segment_paths) - 1 and pause_seconds:
                    command.extend([
                        "-f", "lavfi", "-t", f"{pause_seconds:.3f}",
                        "-i", f"anullsrc=r={sample_rate}:cl=stereo",
                    ])
                    filter_parts.append(
                        f"[{input_index}:a]atrim=duration={pause_seconds:.3f},"
                        f"asetpts=PTS-STARTPTS[s{index}]"
                    )
                    concat_inputs.append(f"[s{index}]")
                    input_index += 1
            filter_parts.append(
                "".join(concat_inputs) + f"concat=n={len(concat_inputs)}:v=0:a=1[out]"
            )
            command.extend([
                "-filter_complex", ";".join(filter_parts), "-map", "[out]",
                "-c:a", "libmp3lame", "-b:a", f"{bitrate}k",
                "-ar", str(sample_rate), "-ac", "2", str(temporary_audio),
            ])
            try:
                subprocess.run(command, check=True, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
            except (OSError, subprocess.SubprocessError) as exc:
                raise ProviderError(f"could not merge scene voice segments: {exc}") from exc
            final_duration = self._probe_duration(temporary_audio, ffprobe_bin)
            expected_duration = sum(segment_durations) + pause_seconds * max(0, len(segment_durations) - 1)
            if expected_duration <= 0:
                raise ProviderError("expected merged narration duration is invalid")
            time_scale = final_duration / expected_duration
            if not 0.98 <= time_scale <= 1.02:
                raise ProviderError(
                    f"merged narration duration drift is too large ({time_scale:.4f}); "
                    "check segment encodings and ffmpeg settings"
                )

            combined_characters: list[str] = []
            combined_starts: list[float] = []
            combined_ends: list[float] = []
            offsets: list[float] = []
            offset = 0.0
            for index, (metadata, duration) in enumerate(zip(segment_meta, segment_durations, strict=True)):
                offsets.append(offset * time_scale)
                alignment = metadata["alignment"]
                combined_characters.extend(alignment["characters"])
                combined_starts.extend((offset + float(value)) * time_scale for value in alignment["character_start_times_seconds"])
                combined_ends.extend((offset + float(value)) * time_scale for value in alignment["character_end_times_seconds"])
                offset += duration
                if index < len(segment_meta) - 1:
                    combined_characters.append("\n")
                    combined_starts.append(offset * time_scale)
                    combined_ends.append(offset * time_scale)
                    offset += pause_seconds

            combined_alignment = {
                "characters": combined_characters,
                "character_start_times_seconds": combined_starts,
                "character_end_times_seconds": combined_ends,
            }
            errors = validate_alignment_payload({
                "alignment": combined_alignment,
                "audio_duration_seconds": final_duration,
            })
            if errors:
                raise ProviderError("combined scene alignment is invalid: " + "; ".join(errors))
            audio_bytes = temporary_audio.read_bytes()
            digest = hashlib.sha256(audio_bytes).hexdigest()
            combined_metadata = {
                "schema_version": 1,
                "provider": "elevenlabs",
                "voice_id": self.voice_id,
                "model_id": self.model_id,
                "text": full_text,
                "alignment": combined_alignment,
                "normalized_alignment": None,
                "audio_duration_seconds": final_duration,
                "audio_sha256": digest,
                "segments": [
                    {
                        "scene_id": scene_rows[index][0],
                        "text_sha256": hashlib.sha256(scene_rows[index][1].encode("utf-8")).hexdigest(),
                        "audio_sha256": segment_meta[index]["audio_sha256"],
                        "duration_seconds": segment_durations[index],
                        "start_seconds": offsets[index],
                    }
                    for index in range(len(scene_rows))
                ],
                "pause_seconds": pause_seconds,
            }
            alignment_bytes = (
                json.dumps(combined_metadata, ensure_ascii=False, indent=2) + "\n"
            ).encode("utf-8")
            self._atomic_write_many([(audio_path, audio_bytes), (alignment_path, alignment_bytes)])
        except OSError as exc:
            raise ProviderError(f"could not persist merged narration: {exc}") from exc
        finally:
            temporary_audio.unlink(missing_ok=True)

        return {
            "audio_path": str(audio_path), "alignment_path": str(alignment_path),
            "audio_bytes": audio_path.stat().st_size, "audio_sha256": digest,
            "characters_aligned": len(combined_characters),
            "duration_seconds": final_duration, "cached": False,
        }

