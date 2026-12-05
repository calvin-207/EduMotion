# Grade 4 curriculum package audit

Run:

```bash
python scripts/audit_curriculum.py --json-out build/curriculum-audit.json
```

The audit checks the course index against the 41-lesson candidate backlog, verifies every project path and planned scene/exercise count, and inspects required artifacts, JSON structures, scene narration/visual declarations, exercise answer indices, visual style IDs and approval metadata. It also rejects unsafe lesson paths and malformed entries instead of crashing.

A passing result means the packages are structurally complete and the index agrees with the candidate backlog. It does **not** mean their mathematics, textbook edition fit, pedagogical sequence, generated voice, visual quality or learning outcomes have been independently verified. The report preserves human review as a separate gate; no course is automatically approved or published.

The initial course is intentionally cross-edition and should be aligned to the learner's actual textbook and teacher expectations before release.
