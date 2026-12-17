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

Run the test command before declaring a task finished. CI also runs `agentsmd check --strict`
on this very file, so keep it free of TODOs and dead references.

## Repository layout

- `agentsmd/src/agentsmd/detect.py` - find languages, commands and layout of a repo
- `agentsmd/src/agentsmd/generate.py` - render the AGENTS.md draft
- `agentsmd/src/agentsmd/lint.py` - lint rules (A1xx structure, A2xx correctness)
- `agentsmd/src/agentsmd/cli.py` - argparse entry point
- `agentsmd/tests/` - pytest suite
- `action.yml` - composite GitHub Action
- `agentsmd/AGENTS.md` - instructions when working inside the package directory
- `pyproject.toml` - root packaging and test configuration

Keep the root and package metadata consistent when updating the version or dependencies.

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

CI runs from `.github/workflows/main.yml` and must pass. Describe what changed and how you verified it.
