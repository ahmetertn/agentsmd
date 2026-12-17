# agentsmd

**Your `AGENTS.md` is lying to your AI agent. `agentsmd` catches it.**

[Codex, Claude Code, Cursor, Copilot and friends](https://agents.md) read `AGENTS.md` before they touch your code. But the file rots: scripts get renamed, folders move, Makefile targets disappear, and the agent keeps running `npm run lint` against a script that no longer exists.

`agentsmd` does two things, with **zero dependencies**:

1. `agentsmd init` — reads your repo (Python, Node/TS, Go, Rust, Makefile) and drafts an `AGENTS.md` using the *real* commands it finds.
2. `agentsmd check` — lints your `AGENTS.md` **against the repo**: dead commands, missing paths, leaked secrets, vague advice, missing test command.

```console
$ agentsmd check
AGENTS.md:14  error    A201  `npm run lint`: script 'lint' is not defined in package.json
AGENTS.md:22  warning  A202  `src/server.py` does not exist in the repository
AGENTS.md:31  info     A203  vague instruction 'write clean code'; say what concretely to do
AGENTS.md:40  error    A205  possible secret detected (value hidden); remove and rotate it

Score: 49/100  (2 errors, 1 warnings, 1 info)
```

## Install

```bash
pip install git+https://github.com/ahmetertn/agentsmd
# or, once published:  pip install agentsmd
```

Python 3.9+. No runtime dependencies.

## Usage

```bash
agentsmd init            # write a draft AGENTS.md (refuses to overwrite; use --force)
agentsmd init --stdout   # just print it
agentsmd check           # lint ./AGENTS.md against the repo
agentsmd check --strict  # fail on warnings too
agentsmd check --format json
agentsmd rules           # list every rule
```

Exit codes: `0` ok, `1` lint failures, `2` usage error / file missing.

## Use it in CI (GitHub Actions)

```yaml
- uses: actions/checkout@v4
- uses: ahmetertn/agentsmd@main
  with:
    strict: "false"
```

Findings show up as inline annotations on the pull request.

## Rules

|Rule|Severity|What it catches|
|-|-|-|
|A101|error|No test command documented|
|A102|warning|No install/build instructions|
|A103|warning|No code-conventions section|
|A104|warning|File over 300 lines (every line costs agent context)|
|A105|warning|File nearly empty|
|A106|warning|No headings|
|A201|error|`npm run x` / `pnpm` / `yarn x` / `make x` that doesn't exist in this repo|
|A202|warning|Backticked path that doesn't exist|
|A203|info|Vague advice ("follow best practices")|
|A205|error|Possible API key / token / private key (never echoed back)|
|A206|warning|Leftover `TODO:` placeholder from `init`|
|A207|info|No boundaries ("never touch X")|

Detection is deliberately conservative: it would rather miss a problem than cry wolf. Paths with globs, URLs and placeholders like `<dir>/x.py` are ignored.

## Why a linter and not just a template?

A template is correct on day one. A linter is correct on day 300. The commands in `AGENTS.md` are executable claims about your repo, so they can be checked like any other claim.

## Contributing

Ideas welcome: new ecosystems (Java/Gradle, .NET, PHP), new rules, better heuristics. See [CONTRIBUTING.md](CONTRIBUTING.md).

```bash
pip install -e ".[dev]"
pytest
ruff check .
```

## License

[MIT](LICENSE). Türkçe özet için: [README.tr.md](README.tr.md).
