# Changelog

## Unreleased

- Distinguish test invocations from path arguments and package installs, including chained commands.
- Check the full pnpm script name for commands such as `pnpm test:unit`.
- Enable installation, tests and GitHub Action usage from the repository root.
- Redact sensitive lines before generating diagnostics and correct nested GitHub annotations.
- Detect missing directory references and distinguish test commands from headings and paths.
- Prompt for missing test instructions in drafts and handle file errors with exit code 2.

## 0.1.0

- `agentsmd init`: draft AGENTS.md from detected Python, Node/TypeScript, Go, Rust and Makefile projects.
- `agentsmd check`: lint AGENTS.md against the repo (12 rules), text / JSON / GitHub annotation output.
- GitHub Action (`action.yml`) for CI.
