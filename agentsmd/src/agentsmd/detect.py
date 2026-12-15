"""Detect how a repository is built, tested and organised."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

IGNORED_DIRS = {
    "node_modules", "venv", ".venv", "env", "__pycache__", "dist", "build", "target",
    "vendor", "site-packages", "coverage", "htmlcov", "out", "tmp",
}

DIR_DESCRIPTIONS = {
    "src": "Main source code",
    "lib": "Library source code",
    "app": "Application code",
    "apps": "Applications (monorepo)",
    "packages": "Packages (monorepo)",
    "tests": "Test suite",
    "test": "Test suite",
    "spec": "Test suite",
    "docs": "Documentation",
    "doc": "Documentation",
    "scripts": "Helper scripts",
    "examples": "Usage examples",
    "bin": "Executables and entry points",
    "cmd": "Entry points (Go)",
    "pkg": "Importable packages (Go)",
    "internal": "Private packages",
    "assets": "Static assets",
    "public": "Static files served as-is",
    "config": "Configuration",
    "migrations": "Database migrations",
    "benchmarks": "Benchmarks",
    ".github": "GitHub configuration and CI workflows",
}

COMMAND_KEYS = ("setup", "build", "test", "lint", "format", "typecheck")


@dataclass
class ProjectInfo:
    root: Path
    name: str
    languages: list[str] = field(default_factory=list)
    commands: dict[str, list[str]] = field(default_factory=lambda: {k: [] for k in COMMAND_KEYS})
    layout: list[tuple[str, str]] = field(default_factory=list)
    ci_workflows: list[str] = field(default_factory=list)
    makefile_targets: set[str] = field(default_factory=set)
    package_scripts: dict[str, str] = field(default_factory=dict)
    has_package_json: bool = False
    has_makefile: bool = False


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _add(info: ProjectInfo, key: str, cmd: str) -> None:
    if cmd not in info.commands[key]:
        info.commands[key].append(cmd)


def _detect_python(root: Path, info: ProjectInfo) -> None:
    pyproject, req, setup_py = root / "pyproject.toml", root / "requirements.txt", root / "setup.py"
    if not any(p.exists() for p in (pyproject, req, setup_py)):
        return
    info.languages.append("Python")
    blob = _read(pyproject) + "\n" + _read(req)

    m = re.search(r'^name\s*=\s*"([^"]+)"', _read(pyproject), re.MULTILINE)
    if m:
        info.name = m.group(1)

    prefix = ""
    if (root / "uv.lock").exists():
        prefix = "uv run "
        _add(info, "setup", "uv sync")
    elif (root / "poetry.lock").exists():
        prefix = "poetry run "
        _add(info, "setup", "poetry install")
    elif pyproject.exists() or setup_py.exists():
        extras = "[dev]" if re.search(r"^dev\s*=", blob, re.MULTILINE) else ""
        _add(info, "setup", f'pip install -e ".{extras}"')
    else:
        _add(info, "setup", "pip install -r requirements.txt")

    if "pytest" in blob or (root / "tests").is_dir():
        _add(info, "test", f"{prefix}pytest")
    if "ruff" in blob or (root / "ruff.toml").exists():
        _add(info, "lint", f"{prefix}ruff check .")
        _add(info, "format", f"{prefix}ruff format .")
    else:
        if "flake8" in blob:
            _add(info, "lint", f"{prefix}flake8")
        if re.search(r"\bblack\b", blob):
            _add(info, "format", f"{prefix}black .")
    if "mypy" in blob:
        _add(info, "typecheck", f"{prefix}mypy .")


def _script_cmd(pm: str, name: str) -> str:
    if name in ("test", "start") and pm in ("npm", "pnpm", "yarn"):
        return f"{pm} {name}"
    if pm == "yarn":
        return f"yarn {name}"
    return f"{pm} run {name}"


def _detect_node(root: Path, info: ProjectInfo) -> None:
    pkg = root / "package.json"
    if not pkg.exists():
        return
    info.has_package_json = True
    try:
        data = json.loads(_read(pkg))
    except json.JSONDecodeError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    scripts = data.get("scripts") if isinstance(data.get("scripts"), dict) else {}
    info.package_scripts = {str(k): str(v) for k, v in scripts.items()}
    info.languages.append("TypeScript" if (root / "tsconfig.json").exists() else "JavaScript")
    if isinstance(data.get("name"), str) and not info.languages[:-1]:
        info.name = data["name"]

    if (root / "pnpm-lock.yaml").exists():
        pm = "pnpm"
    elif (root / "yarn.lock").exists():
        pm = "yarn"
    elif (root / "bun.lockb").exists() or (root / "bun.lock").exists():
        pm = "bun"
    else:
        pm = "npm"
    _add(info, "setup", f"{pm} install")

    mapping = {
        "build": ("build",),
        "test": ("test",),
        "lint": ("lint",),
        "format": ("format", "fmt", "prettier"),
        "typecheck": ("typecheck", "type-check", "tsc"),
    }
    for key, names in mapping.items():
        for n in names:
            if n in info.package_scripts:
                _add(info, key, _script_cmd(pm, n))
                break
    if not info.commands["typecheck"] and (root / "tsconfig.json").exists():
        _add(info, "typecheck", "npx tsc --noEmit")


def _detect_go(root: Path, info: ProjectInfo) -> None:
    if not (root / "go.mod").exists():
        return
    info.languages.append("Go")
    m = re.search(r"^module\s+(\S+)", _read(root / "go.mod"), re.MULTILINE)
    if m and not info.languages[:-1]:
        info.name = m.group(1).rsplit("/", 1)[-1]
    _add(info, "build", "go build ./...")
    _add(info, "test", "go test ./...")
    _add(info, "lint", "go vet ./...")
    _add(info, "format", "gofmt -w .")


def _detect_rust(root: Path, info: ProjectInfo) -> None:
    if not (root / "Cargo.toml").exists():
        return
    info.languages.append("Rust")
    _add(info, "build", "cargo build")
    _add(info, "test", "cargo test")
    _add(info, "lint", "cargo clippy --all-targets -- -D warnings")
    _add(info, "format", "cargo fmt")


def parse_makefile_targets(text: str) -> set[str]:
    return set(re.findall(r"^([A-Za-z0-9_][A-Za-z0-9_.-]*)\s*:(?!=)", text, re.MULTILINE))


def detect(root: Path) -> ProjectInfo:
    root = Path(root).resolve()
    info = ProjectInfo(root=root, name=root.name)

    mk = root / "Makefile"
    if mk.exists():
        info.has_makefile = True
        info.makefile_targets = parse_makefile_targets(_read(mk))

    _detect_python(root, info)
    _detect_node(root, info)
    _detect_go(root, info)
    _detect_rust(root, info)

    for key in ("build", "test", "lint", "format", "typecheck"):
        if not info.commands[key] and key in info.makefile_targets:
            _add(info, key, f"make {key}")

    for child in sorted(root.iterdir()):
        if not child.is_dir() or child.name in IGNORED_DIRS:
            continue
        if child.name.startswith(".") and child.name != ".github":
            continue
        info.layout.append((child.name, DIR_DESCRIPTIONS.get(child.name, "")))
        if len(info.layout) >= 14:
            break

    wf = root / ".github" / "workflows"
    if wf.is_dir():
        info.ci_workflows = sorted(p.name for p in wf.iterdir() if p.suffix in (".yml", ".yaml"))

    return info
