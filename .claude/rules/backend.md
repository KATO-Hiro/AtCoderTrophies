---
globs: backend/**
---

# Backend Rules

- Format and lint with ruff; type check with ty (`error-on-warning` enabled)
- Missing type annotations are caught by ruff's `ANN` rules (ty has no `disallow_untyped_defs`)
- Tests use pytest with VCR cassettes (`tests/cassettes/`) to record and replay HTTP interactions
- Cassettes are recorded once and replayed in CI
