# Contributing

Thanks for helping! The project is small on purpose: zero runtime dependencies, readable code.

## Setup

```bash
pip install -e ".[dev]"
pytest
ruff check .
```

## Good first contributions

- Detect another ecosystem in `src/agentsmd/detect.py` (Java/Gradle, .NET, PHP, Ruby).
- Add a lint rule in `src/agentsmd/lint.py`. Give it an ID, add it to `RULES`, and add a test that shows both a hit and a non-hit.
- Reduce a false positive. Add a failing test first, then fix the heuristic.

## Rules of thumb

- Prefer missing a problem over a false alarm; a noisy linter gets deleted.
- Never echo secret values in messages.
- Keep the public CLI stable: exit codes `0`, `1`, `2`.
- Every behaviour change needs a test.

## Pull requests

Keep them focused, describe what changed and why, and make sure `pytest` and `ruff check .` pass.
