# Provider integrations

## ElevenLabs
EduMotion calls the documented Text-to-Speech With Timestamps API. It sends `text` and `model_id`, receives `audio_base64` plus original-character `alignment`, writes MP3 and a JSON sidecar, and never stores the API key in project artifacts. Configure `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID`, and optionally `ELEVENLABS_MODEL_ID`.

## HyperFrames
HyperFrames is the canonical HTML-to-MP4 renderer. The CLI version is pinned in `HYPERFRAMES_CLI_VERSION`; the initial tested target is 0.10.13. The adapter runs lint, check and render as subprocesses without a shell. The local machine still needs Node.js 22.19+ and FFmpeg. Run the installed CLI's `--help` if its version differs.

## Lemo-Opuscar
Lemo-Opuscar is used as a style-guide/creative-direction source, not as a second renderer. The EduMotion adaptation step extracts style invariants and reimplements them in HyperFrames. Keep upstream attribution and respect the source repository's license and asset terms.

## Secrets and test boundaries
- Store secrets in environment variables or a local ignored `.env`; never commit them.
- Unit tests mock provider network/process boundaries.
- A passing mock test proves our adapter contract only, not that the user's account, voice ID, local Node/FFmpeg installation or paid quota works.
- A real provider smoke test requires the user's configured credentials and installed toolchain.
