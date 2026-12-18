"""Lint an AGENTS.md file against the repository it describes."""

from __future__ import annotations

import re
import shlex
from dataclasses import asdict, dataclass
from pathlib import Path

from .detect import ProjectInfo, detect

ERROR, WARNING, INFO = "error", "warning", "info"
PENALTY = {ERROR: 20, WARNING: 8, INFO: 3}

RULES = {
    "A101": "No test command documented",
    "A102": "No install/build instructions",
    "A103": "No code-conventions section",
    "A104": "File is very long (agents pay for every line in context)",
    "A105": "File is nearly empty",
    "A106": "No headings (agents cannot navigate a wall of text)",
    "A201": "Documented command does not exist in this repo",
    "A202": "Referenced path does not exist",
    "A203": "Vague instruction that an agent cannot act on",
    "A205": "Possible secret committed in AGENTS.md",
    "A206": "Unfilled TODO placeholder",
    "A207": "No boundaries section (what the agent must not do)",
}

MAX_LINES = 300
MIN_NONEMPTY = 10

VAGUE = [
    "write clean code", "follow best practices", "be careful", "write good code",
    "high quality code", "high-quality code", "use common sense", "make sure it works",
]

SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)\b(api[_-]?key|secret|token|password)\b\s*[:=]\s*['\"]?[A-Za-z0-9_\-/+]{16,}"),
]

YARN_BUILTINS = {
    "install", "add", "remove", "init", "upgrade", "link", "unlink", "publish", "cache",
    "config", "global", "info", "list", "why", "workspace", "workspaces", "dlx", "set", "up",
}

PATH_EXTS = {
    "py", "js", "ts", "tsx", "jsx", "json", "toml", "yml", "yaml", "md", "txt", "go", "rs",
    "sh", "cfg", "ini", "lock", "mod", "sum", "html", "css", "java", "kt", "rb", "php", "c", "h",
}


@dataclass
class Issue:
    rule: str
    severity: str
    message: str
    line: int

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Report:
    file: str
    issues: list[Issue]

    @property
    def score(self) -> int:
        return max(0, 100 - sum(PENALTY[i.severity] for i in self.issues))

    def count(self, severity: str) -> int:
        return sum(1 for i in self.issues if i.severity == severity)


def _code_spans(lines: list[str]) -> list[tuple[int, str, str]]:
    """Return (line_number, text, kind) for fenced-block lines and inline code spans."""
    spans: list[tuple[int, str, str]] = []
    in_fence = False
    for no, raw in enumerate(lines, 1):
        if raw.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            text = raw.split("#", 1)[0].strip() if " #" in raw else raw.strip()
            if text:
                spans.append((no, text.lstrip("$ ").strip(), "block"))
        else:
            for m in re.finditer(r"`([^`\n]+)`", raw):
                spans.append((no, m.group(1).strip(), "inline"))
    return spans


def _headings(lines: list[str]) -> list[tuple[int, str]]:
    out, in_fence = [], False
    for no, raw in enumerate(lines, 1):
        if raw.lstrip().startswith("```"):
            in_fence = not in_fence
        elif not in_fence and re.match(r"#{1,6}\s+\S", raw):
            out.append((no, raw.lstrip("#").strip().lower()))
    return out


TEST_RUNNER = re.compile(
    r"pytest|py\.test|vitest|unittest|gotest|ctest|jest|mocha|ava|tox|nose2|rspec|"
    r"behave|phpunit|prove|bats|[.\w-]+[-_]tests?",
    re.IGNORECASE,
)
TEST_TASK = re.compile(r"tests?(?:[:._-][\w:.-]+)?|[\w.-]+[-_:]tests?", re.IGNORECASE)
TASK_TOOLS = {
    "make", "npm", "pnpm", "yarn", "bun", "cargo", "go", "gradle", "gradlew",
    "sbt", "mvn", "mvnw", "dotnet", "rake", "mix", "deno",
}


def _runs_tests(words: list[str]) -> bool:
    """Look at the executable or task, not arbitrary arguments such as 'ruff check tests'."""
    tokens = iter(words)
    for word in tokens:
        exe = word.rsplit("/", 1)[-1]
        if re.match(r"^[A-Za-z_]\w*=", word) or exe in {"npx", "bunx", "env", "sudo"}:
            continue
        if TEST_RUNNER.fullmatch(exe) or exe in {"test.sh", "tests.sh"}:
            return True
        if exe in {"uv", "poetry", "pipenv", "bundle"}:
            if next(tokens, "") not in {"run", "exec"}:
                return False
            continue
        if re.fullmatch(r"python[\d.]*|py", exe):
            return next(tokens, "") == "-m" and bool(TEST_RUNNER.fullmatch(next(tokens, "")))
        if exe == "node":
            return next(tokens, "") == "--test"
        if exe not in TASK_TOOLS:
            return False
        args = (arg for arg in tokens if not arg.startswith("-"))
        task = next(args, "")
        if exe in {"npm", "pnpm", "yarn", "bun"} and task in {"run", "exec"}:
            task = next(args, "")
        if exe in {"gradle", "gradlew"} and task == "check":
            return True
        return bool(TEST_TASK.fullmatch(task) or TEST_RUNNER.fullmatch(task))
    return False


def _has_test_command(span: str) -> bool:
    """Check each command in a shell chain without splitting quoted arguments."""
    lexer = shlex.shlex(span, posix=True, punctuation_chars=";&|")
    lexer.whitespace_split = True
    words: list[str] = []
    try:
        for token in lexer:
            if token in {"&&", "||", ";", "|", "&"}:
                if _runs_tests(words):
                    return True
                words = []
            else:
                words.append(token)
    except ValueError:
        return False  # Incomplete shell quoting in a Markdown snippet.
    return _runs_tests(words)


def _check_command(text: str, info: ProjectInfo) -> str | None:
    m = re.match(r"(?:npm|pnpm|bun)\s+run\s+(?:-\S+\s+)*([\w:.\-]+)", text)
    if m and info.has_package_json and m.group(1) not in info.package_scripts:
        return f"`{text}`: script '{m.group(1)}' is not defined in package.json"
    m = re.match(r"npm\s+(test|start|stop|restart)(?=\s|$)", text)
    if not m:
        m = re.match(r"pnpm\s+((?:test|start|stop|restart)(?:[:.\-][\w:.\-]+)?)(?=\s|$)", text)
    if m and info.has_package_json and m.group(1) not in info.package_scripts:
        return f"`{text}`: script '{m.group(1)}' is not defined in package.json"
    m = re.match(r"yarn\s+(?:run\s+)?([\w:.\-]+)", text)
    if (
        m
        and info.has_package_json
        and m.group(1) not in YARN_BUILTINS
        and m.group(1) not in info.package_scripts
    ):
        return f"`{text}`: script '{m.group(1)}' is not defined in package.json"
    m = re.match(r"make\s+([A-Za-z0-9_][\w.\-]*)", text)
    if m:
        if not info.has_makefile:
            return f"`{text}`: this repo has no Makefile"
        if m.group(1) not in info.makefile_targets:
            return f"`{text}`: Makefile has no target '{m.group(1)}'"
    return None


def _check_path(token: str, root: Path) -> str | None:
    if token.startswith(("http:", "https:", "-", "~", "/")) or any(c in token for c in "<>*$ {}|"):
        return None
    if not re.fullmatch(r"[\w./-]+", token):
        return None
    clean = token.removeprefix("./")
    if clean.startswith(".") and "/" not in clean:
        return None  # `.env`, `.py` and friends: not a project path
    directory = clean.endswith("/")
    clean = clean.rstrip("/")
    if not clean or ".." in clean.split("/") or clean.startswith("/"):
        return None
    ext = clean.rsplit(".", 1)[-1].lower() if "." in clean.rsplit("/", 1)[-1] else ""
    first = clean.split("/", 1)[0]
    looks_like_path = ("/" in clean and (ext in PATH_EXTS or (root / first).exists())) or (
        "/" not in clean and ext in PATH_EXTS and not clean.startswith(".")
    )
    if not (directory or looks_like_path):
        return None
    path = root / clean
    if (path.is_dir() if directory else path.exists()):
        return None
    return f"`{token}` does not exist in the repository"


def lint_text(text: str, root: Path, filename: str = "AGENTS.md") -> Report:
    root = Path(root).resolve()
    info = detect(root)
    issues: list[Issue] = []
    lines = text.splitlines()
    # Redact before constructing diagnostics, including command and path errors.
    for no, raw in enumerate(lines, 1):
        if any(pat.search(raw) for pat in SECRET_PATTERNS):
            lines[no - 1] = "[redacted]"
            message = "possible secret detected (value hidden); remove and rotate it"
            issues.append(Issue("A205", ERROR, message, no))

    def add(rule: str, sev: str, msg: str, line: int = 1) -> None:
        issues.append(Issue(rule, sev, msg, line))

    nonempty = [ln for ln in lines if ln.strip()]
    heads = _headings(lines)
    spans = _code_spans(lines)
    head_text = " ".join(h for _, h in heads)

    if len(lines) > MAX_LINES:
        add("A104", WARNING, f"{len(lines)} lines (> {MAX_LINES}); move detail to docs/ and link it")
    if len(nonempty) < MIN_NONEMPTY:
        add("A105", WARNING, f"only {len(nonempty)} non-empty lines; agents need concrete guidance")
    if not heads:
        add("A106", WARNING, "no markdown headings found")

    block_text = " ".join(t for _, t, _k in spans)
    if not any(_has_test_command(span) for _, span, _ in spans):
        add("A101", ERROR, "no test command found; agents need to know how to verify their work")
    if not (re.search(r"install|setup|set up|getting started|build|development", head_text)
            or re.search(r"\b(install|sync|build|setup)\b", block_text.lower())):
        add("A102", WARNING, "no install or build instructions found")
    if not re.search(r"convention|style|guideline|standard|format", head_text):
        add("A103", WARNING, "no code-conventions section (naming, formatting, architecture rules)")
    if not re.search(r"boundar|do not|don't|never|avoid|restrict|safety|rules", head_text + " " + text.lower()):
        add("A207", INFO, "no boundaries found (what must the agent never touch?)")

    seen_cmd: set[tuple[int, str]] = set()
    seen_path: set[str] = set()
    for no, span, kind in spans:
        problem = _check_command(span, info)
        if problem and (no, span) not in seen_cmd:
            seen_cmd.add((no, span))
            add("A201", ERROR, problem, no)
        if kind == "inline":
            p = _check_path(span, root)
            if p and span not in seen_path:
                seen_path.add(span)
                add("A202", WARNING, p, no)

    for no, raw in enumerate(lines, 1):
        low = raw.lower()
        for phrase in VAGUE:
            if phrase in low:
                add("A203", INFO, f"vague instruction '{phrase}'; say what concretely to do", no)
        if re.search(r"\bTODO\b\s*:", raw):
            add("A206", WARNING, "unfilled TODO placeholder", no)

    issues.sort(key=lambda i: (i.line, i.rule))
    return Report(file=filename, issues=issues)


def lint_file(path: Path, root: Path | None = None) -> Report:
    path = Path(path)
    root = Path(root) if root else path.parent
    return lint_text(path.read_text(encoding="utf-8", errors="replace"), root, path.name)
