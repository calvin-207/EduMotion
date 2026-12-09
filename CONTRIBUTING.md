# Contributing

Keep providers behind adapters. Update schemas with contract changes. Add happy-path, invalid-input and recovery tests. Never commit secrets, generated media or student personal data. Use Chinese commit messages. Run ruff and pytest before proposing changes.

Pipeline artifacts under `projects/` are hashed byte for byte in the project's `manifest.json`, approvals included. `.gitattributes` therefore disables line-ending conversion for that path: a checkout that rewrote CRLF/LF would make every recorded hash stop matching. Keep that rule, and never commit a project's `manifest.json` or generated media (both are ignored).
