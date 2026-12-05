# Visual style profiles

Use `edumotion compose PROJECT --style-id marker-sketch-v1` to override the task's `style_id`. Supported profiles:

- `math-lab-v1`: clean blue-and-white teaching lab
- `marker-sketch-v1`: warm paper and marker palette
- `math-visualization-v1`: dark, high-contrast mathematical visualisation
- `children-illustration-v1`: rounded, warm children's science palette
- `chalkboard-v1`: green chalkboard palette

Each profile is versioned JSON under `styles/<style-id>/tokens.json` and packaged under `src/edumotion/data/styles/<style-id>/tokens.json`. Tokens control canvas, panel, typography scale, caption treatment, panel radius/shadow and motion cadence. Mathematical SVGs remain data-driven and use semantic colours; expanding every SVG to consume all style tokens is a later refinement.

For reliable Chinese typography in cloud renders, provide a licensed CJK font file, preferably WOFF2:

```bash
edumotion compose projects/MATH-G4-001 --font-file ./fonts/NotoSansSC-Regular.woff2
```

A local OS fallback is not assumed to exist in cloud rendering. Without a supplied font, the composition uses the generic sans-serif family and does not claim guaranteed Chinese glyph appearance.
