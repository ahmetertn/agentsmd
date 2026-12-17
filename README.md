# agentsmd

Generate an `AGENTS.md` draft from a repository and check it for stale commands, missing paths and possible secrets. Requires Python 3.9 or newer and has no runtime dependencies.

[Usage and lint rules](agentsmd/README.md) · [Türkçe](agentsmd/README.tr.md) · [Contributing](agentsmd/CONTRIBUTING.md) · [Changelog](agentsmd/CHANGELOG.md)

## Install and check a project

```bash
python -m pip install git+https://github.com/ahmetertn/agentsmd
agentsmd init --stdout
agentsmd check --strict
```

Use `agentsmd init` to write a draft if the project has no instructions yet. Review the draft and complete the placeholders before running the check.

## Develop from the repository root

```bash
python -m pip install -e ".[dev]"
ruff check .
pytest
agentsmd check --strict
```

The root build uses [the existing Python package](agentsmd/src/agentsmd) and [test suite](agentsmd/tests). The [GitHub Action](action.yml) is available as `ahmetertn/agentsmd@main`.

## License

[MIT](LICENSE)
