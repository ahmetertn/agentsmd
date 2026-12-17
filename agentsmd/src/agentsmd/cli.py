"""Command line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .detect import detect
from .generate import render
from .lint import ERROR, INFO, RULES, WARNING, lint_file

ICON = {ERROR: "error  ", WARNING: "warning", INFO: "info   "}


def _cmd_init(args: argparse.Namespace) -> int:
    root = Path(args.path).resolve()
    if not root.is_dir():
        print(f"agentsmd: {root} is not a directory", file=sys.stderr)
        return 2
    text = render(detect(root))
    if args.stdout:
        sys.stdout.write(text)
        return 0
    target = root / args.output
    if target.exists() and not args.force:
        print(f"agentsmd: {target} already exists (use --force to overwrite)", file=sys.stderr)
        return 2
    target.write_text(text, encoding="utf-8")
    print(f"Wrote {target}")
    print("Next: fill in the TODO lines, then run `agentsmd check`.")
    return 0


def _resolve(path_arg: str, filename: str) -> tuple[Path, Path] | None:
    p = Path(path_arg).resolve()
    if p.is_file():
        return p, p.parent
    f = p / filename
    return (f, p) if f.is_file() else None


def _escape_annotation(value: str, *, prop: bool = False) -> str:
    value = value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return value.replace(":", "%3A").replace(",", "%2C") if prop else value


def _cmd_check(args: argparse.Namespace) -> int:
    found = _resolve(args.path, args.file)
    if not found:
        print(f"agentsmd: no {args.file} found in {Path(args.path).resolve()}", file=sys.stderr)
        print("Create one with `agentsmd init`.", file=sys.stderr)
        return 2
    file, root = found
    report = lint_file(file, root)
    if args.format == "json":
        print(json.dumps({
            "file": report.file,
            "score": report.score,
            "issues": [i.to_dict() for i in report.issues],
        }, indent=2))
    elif args.format == "github":
        workspace = Path.cwd().resolve()
        name = file.relative_to(workspace).as_posix() if file.is_relative_to(workspace) else report.file
        location = _escape_annotation(name, prop=True)
        for i in report.issues:
            level = {"error": "error", "warning": "warning", "info": "notice"}[i.severity]
            print(f"::{level} file={location},line={i.line},title={i.rule}::{_escape_annotation(i.message)}")
    else:
        for i in report.issues:
            print(f"{report.file}:{i.line}  {ICON[i.severity]}  {i.rule}  {i.message}")
        e, w, n = report.count(ERROR), report.count(WARNING), report.count(INFO)
        print(f"\nScore: {report.score}/100  ({e} errors, {w} warnings, {n} info)")
    if report.count(ERROR) or (args.strict and report.count(WARNING)):
        return 1
    return 0


def _cmd_rules(_args: argparse.Namespace) -> int:
    for rule, desc in sorted(RULES.items()):
        print(f"{rule}  {desc}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="agentsmd",
        description="Generate and lint AGENTS.md for AI coding agents.",
    )
    p.add_argument("--version", action="version", version=f"agentsmd {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init", help="generate an AGENTS.md draft from the repo")
    init.add_argument("path", nargs="?", default=".")
    init.add_argument("-o", "--output", default="AGENTS.md")
    init.add_argument("--force", action="store_true", help="overwrite an existing file")
    init.add_argument("--stdout", action="store_true", help="print instead of writing a file")
    init.set_defaults(func=_cmd_init)

    chk = sub.add_parser("check", help="lint AGENTS.md against the repo")
    chk.add_argument("path", nargs="?", default=".", help="repo directory or the file itself")
    chk.add_argument("--file", default="AGENTS.md", help="file name inside the repo")
    chk.add_argument("--format", choices=["text", "json", "github"], default="text")
    chk.add_argument("--strict", action="store_true", help="fail on warnings too")
    chk.set_defaults(func=_cmd_check)

    rules = sub.add_parser("rules", help="list all lint rules")
    rules.set_defaults(func=_cmd_rules)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except OSError as exc:
        print(f"agentsmd: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
