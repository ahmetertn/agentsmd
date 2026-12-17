# agentsmd

> Instructions for AI coding agents (Codex, Claude Code, Cursor, Copilot, ...).

## Project overview

`agentsmd` is a zero-dependency Python CLI that drafts an `AGENTS.md` from a repository (`init`)
and lints an existing one against that repository (`check`). Users are developers who want their
agent instructions to stay true as the repo changes.

## Commands

```bash
pip install -e ".[dev]"      # Install
pytest                       # Test
ruff check .                 # Lint
```

Run the test command before declaring a task finished. Run `agentsmd check --strict`
from both the project directory and the repository root.

## Repository layout

- `src/agentsmd/detect.py` - find languages, commands and layout of a repo
- `src/agentsmd/generate.py` - render the AGENTS.md draft
- `src/agentsmd/lint.py` - lint rules (A1xx structure, A2xx correctness)
- `src/agentsmd/cli.py` - argparse entry point
- `tests/` - pytest suite
- `action.yml` - composite GitHub Action

## Code conventions

- No runtime dependencies; standard library only. Python 3.9 compatible.
- New lint rules get an ID in `RULES`, plus a test with a hit and a non-hit.
- Prefer missing a problem over a false alarm.
- Never echo secret values in messages.

## Boundaries

- Never commit secrets, tokens or `.env` files.
- Do not change CLI exit codes (0 ok, 1 lint failures, 2 usage error).
- Ask before adding a dependency.
- Do not delete or rewrite tests to make them pass.

## Pull requests

The main.yml workflow at the repository root must pass. Describe what changed and how you verified it.
