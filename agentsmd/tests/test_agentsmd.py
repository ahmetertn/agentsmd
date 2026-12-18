import json
from pathlib import Path

from agentsmd.cli import main
from agentsmd.detect import detect, parse_makefile_targets
from agentsmd.generate import render
from agentsmd.lint import lint_text


def write(root: Path, name: str, content: str) -> None:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")


def rules(report):
    return {i.rule for i in report.issues}


# ---------- detect ----------

def test_detect_python_pytest_ruff(tmp_path):
    write(tmp_path, "pyproject.toml",
          '[project]\nname = "demo"\n[project.optional-dependencies]\ndev = ["pytest", "ruff"]\n')
    (tmp_path / "tests").mkdir()
    info = detect(tmp_path)
    assert info.languages == ["Python"]
    assert info.name == "demo"
    assert 'pip install -e ".[dev]"' in info.commands["setup"]
    assert "pytest" in info.commands["test"]
    assert "ruff check ." in info.commands["lint"]


def test_detect_python_uv_prefix(tmp_path):
    write(tmp_path, "pyproject.toml", '[project]\nname = "x"\n')
    write(tmp_path, "uv.lock", "")
    (tmp_path / "tests").mkdir()
    info = detect(tmp_path)
    assert info.commands["setup"] == ["uv sync"]
    assert info.commands["test"] == ["uv run pytest"]


def test_detect_node_scripts_and_pm(tmp_path):
    write(tmp_path, "package.json",
          json.dumps({"name": "web", "scripts": {"test": "vitest", "lint": "eslint .", "build": "vite build"}}))
    write(tmp_path, "pnpm-lock.yaml", "")
    write(tmp_path, "tsconfig.json", "{}")
    info = detect(tmp_path)
    assert info.languages == ["TypeScript"]
    assert info.commands["setup"] == ["pnpm install"]
    assert info.commands["test"] == ["pnpm test"]
    assert info.commands["lint"] == ["pnpm run lint"]
    assert info.commands["typecheck"] == ["npx tsc --noEmit"]


def test_detect_go_rust_and_makefile_fallback(tmp_path):
    write(tmp_path, "go.mod", "module example.com/foo\n")
    write(tmp_path, "Cargo.toml", "[package]\nname='x'\n")
    info = detect(tmp_path)
    assert "go test ./..." in info.commands["test"]
    assert "cargo test" in info.commands["test"]

    other = tmp_path / "other"
    other.mkdir()
    write(other, "Makefile", "test:\n\techo hi\nlint:\n\techo lint\n")
    info2 = detect(other)
    assert info2.commands["test"] == ["make test"]
    assert info2.commands["lint"] == ["make lint"]


def test_makefile_targets():
    targets = parse_makefile_targets("all: build\nbuild:\n\tx\nVAR := 1\n.PHONY: all\n")
    assert targets == {"all", "build"}  # variables and .PHONY are not targets


def test_layout_ignores_noise(tmp_path):
    for d in ("src", "tests", "node_modules", ".git", ".github", "__pycache__"):
        (tmp_path / d).mkdir()
    names = [n for n, _ in detect(tmp_path).layout]
    assert names == [".github", "src", "tests"]


# ---------- generate ----------

def test_generated_file_has_expected_sections_and_todos(tmp_path):
    write(tmp_path, "pyproject.toml", '[project]\nname = "demo"\n')
    (tmp_path / "tests").mkdir()
    text = render(detect(tmp_path))
    for heading in ("## Project overview", "## Commands", "## Code conventions", "## Boundaries"):
        assert heading in text
    assert "pytest" in text
    assert "TODO:" in text


def test_generated_file_passes_lint_except_todos(tmp_path):
    write(tmp_path, "pyproject.toml", '[project]\nname = "demo"\n')
    (tmp_path / "tests").mkdir()
    report = lint_text(render(detect(tmp_path)), tmp_path)
    assert not [i for i in report.issues if i.severity == "error"]
    assert "A206" in rules(report)


# ---------- lint ----------

GOOD = """# Demo

## Setup
```bash
pip install -e .
pytest
```

## Code style
- Keep functions small.
- Format with the repo formatter.

## Boundaries
- Never commit secrets.
- Do not edit generated files.
- Keep pull requests focused.
- Describe changes clearly.
"""


def test_good_file_is_clean(tmp_path):
    report = lint_text(GOOD, tmp_path)
    assert report.issues == []
    assert report.score == 100


def test_missing_test_command(tmp_path):
    text = GOOD.replace("pytest", "echo hi").replace("## Setup", "## Setup")
    assert "A101" in rules(lint_text(text, tmp_path))


def test_npm_script_that_does_not_exist(tmp_path):
    write(tmp_path, "package.json", json.dumps({"scripts": {"test": "jest"}}))
    text = GOOD + "\nRun `npm run lint` and `npm test`.\n"
    report = lint_text(text, tmp_path)
    msgs = [i.message for i in report.issues if i.rule == "A201"]
    assert len(msgs) == 1 and "lint" in msgs[0]


def test_make_target_missing_and_no_makefile(tmp_path):
    text = GOOD + "\nUse `make deploy`.\n"
    assert "A201" in rules(lint_text(text, tmp_path))  # no Makefile at all
    write(tmp_path, "Makefile", "test:\n\tpytest\n")
    assert "A201" in rules(lint_text(text, tmp_path))  # target missing
    assert "A201" not in rules(lint_text(GOOD + "\nUse `make test`.\n", tmp_path))


def test_missing_path_flagged_existing_path_ok(tmp_path):
    write(tmp_path, "src/app.py", "")
    text = GOOD + "\nEntry is `src/app.py`; config lives in `src/missing.py`.\n"
    msgs = [i.message for i in lint_text(text, tmp_path).issues if i.rule == "A202"]
    assert len(msgs) == 1 and "missing.py" in msgs[0]


def test_path_heuristics_avoid_false_positives(tmp_path):
    text = GOOD + "\nUse `and/or`, `npm/pnpm`, `.env`, `https://x.io/a.md`, `src/*.py`, `<dir>/x.py`.\n"
    assert "A202" not in rules(lint_text(text, tmp_path))


def test_secret_detected_and_not_echoed(tmp_path):
    secret = "ghp_" + "a" * 36
    report = lint_text(GOOD + f"\nToken: {secret}\n", tmp_path)
    errs = [i for i in report.issues if i.rule == "A205"]
    assert errs and secret not in errs[0].message


def test_vague_and_todo(tmp_path):
    report = lint_text(GOOD + "\nPlease write clean code.\nTODO: fill me\n", tmp_path)
    assert {"A203", "A206"} <= rules(report)


def test_short_and_headingless(tmp_path):
    report = lint_text("just do your best\n", tmp_path)
    assert {"A105", "A106"} <= rules(report)


def test_too_long(tmp_path):
    assert "A104" in rules(lint_text(GOOD + "\n".join(["- line"] * 320), tmp_path))


# ---------- cli ----------

def test_cli_init_then_check(tmp_path, capsys):
    write(tmp_path, "pyproject.toml", '[project]\nname = "demo"\n')
    (tmp_path / "tests").mkdir()
    assert main(["init", str(tmp_path)]) == 0
    assert (tmp_path / "AGENTS.md").exists()
    assert main(["init", str(tmp_path)]) == 2  # refuses to overwrite
    assert main(["init", str(tmp_path), "--force"]) == 0
    capsys.readouterr()
    assert main(["check", str(tmp_path)]) == 0  # warnings only
    assert main(["check", str(tmp_path), "--strict"]) == 1  # TODOs are warnings


def test_cli_check_missing_file(tmp_path):
    assert main(["check", str(tmp_path)]) == 2


def test_cli_json_and_github_formats(tmp_path, capsys):
    write(tmp_path, "AGENTS.md", "# T\n\nnothing useful\n")
    assert main(["check", str(tmp_path), "--format", "json"]) == 1
    data = json.loads(capsys.readouterr().out)
    assert data["file"] == "AGENTS.md" and data["issues"]
    main(["check", str(tmp_path), "--format", "github"])
    assert "::error file=AGENTS.md" in capsys.readouterr().out


def test_cli_rules_lists_everything(capsys):
    assert main(["rules"]) == 0
    assert "A201" in capsys.readouterr().out


def test_secret_in_invalid_command_or_path_is_never_printed(tmp_path, capsys):
    token = "ghp_" + "a" * 36
    write(tmp_path, "AGENTS.md", GOOD + f"\n`make deploy {token}`\n`src/{token}.py`\n")
    for fmt in ("text", "json", "github"):
        assert main(["check", str(tmp_path), "--format", fmt]) == 1
        output = capsys.readouterr().out
        assert token not in output
        assert output.count("A205") == 2


def test_test_heading_and_paths_are_not_commands(tmp_path):
    text = GOOD.replace("pytest", "pip install pytest") + "\n## Tests\n`tests/` and `test.py`"
    assert "A101" in rules(lint_text(text, tmp_path))
    for cmd in ("python -m unittest discover", "npm run test:unit", "go test ./...", "vitest"):
        assert "A101" not in rules(lint_text(text + f"\n`{cmd}`", tmp_path))


def test_test_names_in_arguments_are_not_commands(tmp_path):
    for cmd in (
        "ruff check tests", "cd tests", "ls tests", "test -f README.md",
        "npm install --save-dev vitest", "npm run lint -- tests",
        "uv add --dev pytest", "pytest.ini", "echo 'build && pytest'", "echo 'unfinished",
    ):
        assert "A101" in rules(lint_text(GOOD.replace("pytest", cmd), tmp_path)), cmd


def test_test_commands_with_wrappers_and_chains(tmp_path):
    for cmd in (
        "uv run pytest -q", "poetry run python -m pytest", "python3 -m unittest discover",
        "npm ci && npm run test:unit", "cd tests && ../.venv/bin/pytest",
        "CI=true npx vitest run", "pnpm exec jest", "yarn test", "bun test",
        "make integration-test", "cargo test", "./gradlew check", "node --test",
        "go test ./...", "pip install pytest && pytest", "npm run --silent test:unit",
    ):
        assert "A101" not in rules(lint_text(GOOD.replace("pytest", cmd), tmp_path)), cmd


def test_pnpm_checks_the_full_test_script_name(tmp_path):
    write(tmp_path, "package.json", json.dumps({"scripts": {"test:unit": "vitest"}}))
    assert "A201" not in rules(lint_text(GOOD.replace("pytest", "pnpm test:unit"), tmp_path))
    write(tmp_path, "package.json", json.dumps({"scripts": {"test": "vitest"}}))
    for cmd in ("pnpm test:unit", "pnpm test-e2e"):
        issues = lint_text(GOOD.replace("pytest", cmd), tmp_path).issues
        assert any(i.rule == "A201" and cmd.split()[1] in i.message for i in issues)


def test_missing_directory(tmp_path):
    text = GOOD + "\nRead `docs/`."
    assert "A202" in rules(lint_text(text, tmp_path))
    (tmp_path / "docs").mkdir()
    assert "A202" not in rules(lint_text(text, tmp_path))


def test_draft_with_setup_only_requests_test_instructions(tmp_path):
    write(tmp_path, "requirements.txt", "")
    draft = render(detect(tmp_path))
    assert "TODO: document the test command" in draft
    assert "A101" in rules(lint_text(draft, tmp_path))
    assert "A206" not in rules(lint_text(draft.replace("TODO:", "Done"), tmp_path))


def test_github_annotation_uses_escaped_relative_path(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    write(tmp_path, "sub,dir/AGENTS.md", GOOD + "\n`make missing %0A`\n")
    assert main(["check", "sub,dir", "--format", "github"]) == 1
    output = capsys.readouterr().out
    assert "file=sub%2Cdir/AGENTS.md," in output
    assert "%250A" in output


def test_output_directory_error_has_usage_exit_code(tmp_path, capsys):
    assert main(["init", str(tmp_path), "-o", "missing/new.md"]) == 2
    assert "agentsmd:" in capsys.readouterr().err
