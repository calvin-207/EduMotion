# Testing and acceptance
Core tests: dependency graph rejects cycles/unknown dependencies; missing artifacts block completion; upstream changes invalidate transitive downstream stages; math evaluator rejects unsafe expressions; task/storyboard schemas validate; CLI dry-run works without credentials.

Configured media acceptance: ffprobe confirms streams, dimensions, fps, duration and A/V drift; inspect frames for clipping, CJK font fallback, formula readability, geometry and pacing. Automated checks cannot certify pedagogy; require human review. Report skipped tests honestly.
