---
name: voice-producer
description: Generate narration audio and trustworthy alignment.
---
Use ElevenLabs only with configured credentials and voice. Persist audio and alignment separately. Prefer timestamp-enabled TTS; otherwise forced-align final audio. Validate monotonic timestamps within actual audio duration. Never infer word times from character count. Any narration edit invalidates audio, alignment, timeline, render and inspection.
