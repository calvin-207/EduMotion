# Animation event contract

Each storyboard scene may contain an `animation_plan` array. Every plan is resolved against ElevenLabs original character alignment by exact `trigger_text`, or by a scene-relative `offset_seconds`.

Supported actions: `reveal`, `highlight`, `pulse`, `draw`, `split`, `merge`.

Supported targets: `scene`, `visual`, `title`, `display`, `visual-items`, `grid-items`, `bar-items`, `choice-items`, `list-items`, `formula`, `svg-paths`, `area-parts`, `chart-bars`. The film renders no learning objective, so `objective` is not a target; a plan that uses it fails at the timeline stage with `unsupported animation target`.

Example:

```json
{
  "animation_plan": [
    {"trigger_text":"拆分","action":"split","target":"area-parts","duration_seconds":0.6,"params":{"distance":42}},
    {"trigger_text":"合并","action":"merge","target":"area-parts","duration_seconds":0.45}
  ]
}
```

The timeline builder rejects unknown actions, selectors, easing values, invalid colours, missing trigger phrases and invalid durations. JavaScript is generated from a strict whitelist; arbitrary code and arbitrary CSS selectors are not accepted. If no plan is supplied, SVG-based maths models receive a draw-on event and chart-based models receive a staggered reveal. Existing specialist number-grid and quiz animations remain in place.
