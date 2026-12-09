# Contributing / 开发规范

1. Create an issue with objective, scope, expected outputs and acceptance checks.
2. Start from updated `main`, branch `feature/<topic>` or `fix/<topic>`.
3. Use `python -m pip install -e ".[dev]"`; run `python -m pytest`. Hardware tests must never run in CI.
4. Keep one conceptual change per PR. Include sample input/output or reproducible steps, compatibility notes, actual test results and hardware impact assessment.
5. Human review and CI are required before merge. For experimental behavior changes, also require separate lab review. Suggested commit prefixes: feat:, fix:, docs:, test:, refactor:.

No real measurement data or private wiring in PRs. New dependencies require justification. Python API migration may use compatibility wrappers; do not change scientific algorithms in a pure refactoring PR.
