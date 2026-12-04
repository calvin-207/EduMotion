# Provider contracts
- WorkBuddy reads task/manifest and invokes one stage at a time.
- Lemo-Opuscar is for creative exploration/style guidance; normalize approved output into styles/. It is not the canonical renderer.
- ElevenLabs uses timestamp-enabled TTS where available; persist audio and alignment separately. Re-align after edits. Keep keys in environment variables.
- HyperFrames is canonical HTML/CSS/JS renderer. Pin and verify its version and invocation; never invent CLI flags.
- FFmpeg probes/muxes/normalizes media. Capture exit code and stderr; do not shell-interpolate untrusted strings.

A mocked adapter test does not prove a real provider integration.
