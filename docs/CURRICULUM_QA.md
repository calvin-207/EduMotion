# Grade 4 curriculum package audit

Run:

```bash
python scripts/audit_curriculum.py --json-out build/curriculum-audit.json
```

The audit checks the 41 entries in `curriculum/grade4/course_index.json` against their package files, JSON structures, scene and exercise counts, non-empty narration/visual component declarations, exercise answer indices, visual style IDs and approval metadata.

A passing result means the packages are structurally complete. It does **not** mean their mathematics, textbook edition fit, pedagogical sequence, generated voice, visual quality or learning outcomes have been independently verified. The report preserves human review as a separate gate; no course is automatically approved or published.

The initial course is intentionally cross-edition and should be aligned to the learner's actual textbook and teacher expectations before release.
