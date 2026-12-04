# Testing and acceptance

## Automated CI
GitHub Actions runs on Python 3.11, 3.12 and 3.13. It installs the package, builds a wheel, checks Ruff rules and runs pytest. The wheel test verifies runtime config, schemas, demo assets and style tokens are included.

## Test layers
- State machine: dependency gates, approval gates, invalid transitions, input/output hashes, invalidation and path safety.
- Contracts: task, review, storyboard, alignment, timeline and quality JSON Schemas.
- Provider adapters: ElevenLabs HTTP and HyperFrames subprocess boundaries with mocks.
- Deterministic media logic: timestamp-to-scene mapping, SRT generation, composition HTML, FFprobe result handling and delivery bundles.
- End-to-end simulation: all 14 stages from task creation through final delivery approval, with provider/media boundaries mocked.

## Real-world acceptance
A mocked test is not proof of a real ElevenLabs account, paid quota, voice ID, local font, Node.js, HyperFrames/Chrome or FFmpeg installation. Before production use:
1. Run edumotion doctor on the target machine.
2. Perform one small real ElevenLabs TTS smoke test with the configured voice.
3. Generate one real HyperFrames composition and inspect lint/check/snapshots.
4. Render one real MP4 and verify it with FFprobe.
5. Have a human inspect every scene for mathematical correctness, font fallback, clipping, contrast, subtitle timing and pacing.

Do not report skipped real-provider checks as passed. Automated checks cannot certify pedagogy or visual quality.
