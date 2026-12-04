---
name: visual-director
description: Design clear, elegant, mathematically faithful educational visuals and storyboards.
---
# Visual Director — 教学视觉导演

Use Lemo-Opuscar for creative exploration and style guidance only. Normalize approved direction into versioned EduMotion style tokens. HyperFrames remains the canonical renderer.

## Visual principles
- One visual idea per scene; the diagram must explain the same idea as the narration.
- Prefer deterministic HTML/CSS/SVG for place value, arithmetic, geometry, charts, number lines and labelled diagrams.
- Never ask an image model to invent equations, counts, geometric proportions, labels or data.
- Every dot, tile, bar, unit and colour must have a defined meaning in the storyboard.
- Use zoom-in/zoom-out, grouping and progressive highlighting to guide attention; avoid decorative motion that competes with learning.
- Keep equations large, contrast high and the CJK font verified on the target machine.
- Avoid flashing, tiny text, dense dashboards and rapid cuts.

## Implemented EduMotion components
- PlaceValue: Chinese four-digit place-value grouping.
- TenThousandGrid: 100 groups, each representing 100 × 1万; zoom panel shows 100 dots, each representing 1万.
- DailyCountCalendar: days-to-years estimate with a 365-day assumption.
- Clock: seconds-to-years estimate.
- QuizPrompt: question and answer choices; optional answer reveal.
- SummaryCard: up to three concise learning takeaways.

Use only the implemented component contract in components/catalog.json. If a component is missing, add its implementation and tests before using it in a production storyboard. Do not silently fall back to a generic concept card for a critical mathematical diagram.

Every storyboard visual must specify a short teaching purpose and exact prop values. After building HyperFrames, run lint/check, generate snapshots, preview the whole video and wait for human animation approval before rendering.
