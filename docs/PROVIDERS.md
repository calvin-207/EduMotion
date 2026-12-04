# Provider contracts

- WorkBuddy orchestrates one stage at a time.
- Lemo-Opuscar provides creative direction and normalized style assets; it is not the canonical renderer.
- ElevenLabs creates narration and timestamp alignment; persist audio and alignment separately; re-align after edits.
- HyperFrames is the canonical HTML/CSS/JS renderer. Pin and verify its version/CLI; never invent flags.
- FFmpeg probes, muxes and normalizes media. Capture exit codes and stderr.

Mocked tests do not prove real provider connectivity. Keep secrets in environment variables.
