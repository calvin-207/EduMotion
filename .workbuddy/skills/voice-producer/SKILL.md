---
name: voice-producer
description: Generate ElevenLabs narration and original-character timestamps for EduMotion.
---
# Voice Producer

Use the ElevenLabs Text-to-Speech With Timestamps endpoint through the EduMotion provider adapter. Read spoken_text from every storyboard scene and join scene texts with a newline in storyboard order.

Produce:
- 08_旁白.mp3
- 08_旁白原始对齐.json

The adapter validates that provider-returned original characters exactly match submitted text and that timestamp arrays are complete, finite and monotonic. Probe the audio with FFprobe. Never fabricate timings or replace them with character-count estimates. Then run the alignment stage to create 08_旁白对齐.json with measured audio duration. Any narration change invalidates voice, alignment, timeline, animation, render, inspection and delivery.
