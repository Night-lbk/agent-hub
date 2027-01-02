# Changelog

All notable changes to Agent Hub are documented in this file.

## [Unreleased]

### Added
- **Zero-noise uncommitted-change hint in `check_ownership.py`**: when `--git-base` evaluates 0 committed entries while the working tree has uncommitted files, emits `[UNCOMMITTED_CHANGES_NOT_CHECKED]` pointing to `--working-tree` (silent when clean).
- **Surgical blocker removal (`board sync --remove-blocker <ID>`)**: symmetric with `--remove-shim` (supports repeated flags or comma-separated IDs); `hub.py handoff` emits `--remove-blocker` for resolved blockers when other unresolved blockers remain.
- **Pull-based `hub.py handoff` CLI** (`--module` / `--to`, `--repo .`, `--lang en|zh`, `--json`): generates a compact bilingual 3-zone actionable handoff brief (top scope/conflict-arbitration banner + prioritized `- [ ]` Checklist, middle EN/ZH CR & ADR upstream notes with `[NO_RESOLUTION_NOTE]` / `[TEMPLATE_AC]` gap alerts, bottom safe closeout commands omitting `--clear-blockers` when unresolved blockers remain), or a single-line `UP_TO_DATE` when clean.

### Fixed
- **Contract registry ownership deadlock (`P1-1`)**: `check_ownership.py` now classifies `{hub_root}/contracts/REGISTRY.yaml` as a contract file (`[CONTRACT_APPROVAL_REQUIRED]`) instead of rejecting `hub.py contract bump` updates as `unassigned/protected`.
- **Duplicate ADR ID guard (`P2-1`)**: `hub.py adr new --id` now rejects duplicate IDs (`exit 1`) and `load_hub_snapshot()` reports duplicate ADR IDs as integrity errors.
- **Strict ASCII SemVer (`P2-2`)**: `parse_semver()` rejects leading zeros, Arabic-Indic digits, and superscript digits without raising `ValueError`.
- **Dotfile & filename space preservation (`P2-3`)**: `_normalize()` and `glob_match()` now strip only `./` prefixes (not leading `.` in `.github`/`.env`) and preserve trailing spaces in NUL-safe git paths.
- **YAML roundtrip & strict syntax validation (`P2-4`, `P3-3`)**: lossless escaping/unescaping for newlines, tabs, quotes, and backslashes in keys/scalars; rejects unclosed quotes, unclosed inline lists, and trailing garbage with `HubParseError`.
- **`verify` unknown target check (`P3-1`)**: `hub.py verify --module` / `--contract` now exits `2` on unknown names instead of silently succeeding.
- **Cross-platform path traversal hardening (`P3-2`)**: `safe_resolve_under()` and `hub_root` validation now reject absolute paths, drive letters, and backslash `\` `..` segments on POSIX as well as Windows.
- **WSL `cmd.exe` escaping & Windows SPDX (`OBS-3`, `OBS-4`)**: escapes `cmd.exe` metacharacters in `open_in_browser()` and adds `SPDX-License-Identifier: LicenseRef-MITNC-1.0` to `agent-hub.cmd`.

### Changed
- **Documentation & templates refresh**: synchronized `README.md`, `README.zh-CN.md` (fixed duplicate section numbering and achieved parity with EN), `docs/QUICKSTART.md`, `docs/00`–`05`, `SECURITY.md`, `CONTRIBUTING.md`, `skills/agent-hub/`, `onboarding/`, and `templates/` (`AGENTS.md`, IDE rules, agent prompts) with `hub.py handoff`, `--remove-blocker`, `[UNCOMMITTED_CHANGES_NOT_CHECKED]`, `REGISTRY.yaml` `[CONTRACT_APPROVAL_REQUIRED]`, strict SemVer/YAML, and security hardening.
- **License**: adopted the **MIT + NO CLAUDE License (MITNC-1.0)** (`LicenseRef-MITNC-1.0`) across `LICENSE`, `pyproject.toml`, `README*.md`, `CONTRIBUTING.md`, and all SPDX script/test headers.

## [1.3.1] - 2026-12-29

### Added
- **Portable Agent Skill (`skills/agent-hub/`)**: added `SKILL.md` plus progressive-disclosure `references/cli-reference.md` and `references/collaboration-playbook.md` so any compatible AI agent can load the skill and run the full Agent Hub workflow out of the box.
- **Automatic skill installation**: `init_hub.py --install-skill` (and automatically with `--install-ide-rules`) installs the skill into `.agents/skills/agent-hub/` and `.claude/skills/agent-hub/`, rewriting `agent_hub/` references when using a custom `--hub-name`.
- **Skill check in `hub.py doctor`**: verifies whether `.agents/skills/agent-hub/SKILL.md` or `.claude/skills/agent-hub/SKILL.md` is installed.

## [1.3.0] - 2026-12-29

### Added
- **Target base branch guard (`default_base_branch`)** in `OWNERSHIP.yaml`, `init_hub.py --base-branch`, `--git-base auto`, `hub.py doctor`, and CI/hook templates.
- **Upstream sibling repo pin checks (`hub.py upstream check`)** via `upstream_repos` in `contracts/REGISTRY.yaml` to detect cross-repo baseline SHA drift before integration.
- **Declarative verification runner (`hub.py verify`)** executing contract `verify_cmd` and module `verify_cmds` with `--dry-run`, `--timeout`, and `--json`.
- **PR readiness brief generator (`hub.py pr-brief`)** verifying target base branch alignment, ownership/scope split, contract linked docs, stacked-PR `strip_before_merge` commits, shims, and verification evidence.
- **Stacked-PR & verification state tracking** in `hub.py board sync` (`--stacked-on`, `--add-strip-commit`, `--clear-strip-commits`, `--verify-profiles`, `--verify-status`) with `STRIP_REQUIRED` and `VERIFICATION_STALE` integrity warnings.
- **Contract bump & scope-split guards** in `check_ownership.py` (`[CONTRACT_BUMP_MISSING]`, `[SCOPE_SPLIT_SUGGESTED]`) and `linked_docs` reminders in `hub.py contract bump`.
- **ADR supersede automation**: `hub.py adr new --status ACCEPTED --supersedes <OLD_ID>` marks the replaced ADR as `SUPERSEDED`; `check_hub_integrity.py` warns on `ADR_SUPERSEDE_DRIFT`.

### Changed
- **Generalized examples & docs**: standardized showcase example as the universal backend service `examples/modular-service/` (`gateway`, `orders`, `inventory`, `billing`), and updated `run_demo.py`, templates, docs, and onboarding guides to stack-agnostic terminology.

### Fixed
- **Zero trailing whitespace** in generated `DIGEST.md` and `DASHBOARD.html` (fixes `pre-commit` `trailing-whitespace` hook failures).
- **Dynamic sequential section numbering** and **Recent Closed CRs** section in `generate_digest.py` (no skipped section numbers when no temporary shims exist).
- **Python bytecode noise isolation**: `init_hub.py` generates `agent_hub/.gitignore` (and root `.gitignore` block for `--stack python`), `check_ownership.py` ignores `__pycache__/**` / `*.py[cod]`, and hooks/launchers invoke Python with `-B`.
- **Windows launcher (`agent-hub.cmd`)** now prefers `py -3 -B` with fallback to `python -B`.
- **Demo isolation**: `run_demo.py` isolates the temp repo's `core.hooksPath` from host global git hooks.

## [1.2.0] - 2026-12-28

### Added
- **Cross-platform browser auto-open (`--open`)** in `hub.py dashboard --open`, `hub.py demo --open`, `generate_dashboard.py --open`, and `run_demo.py --open`: automatically detects **WSL** (`wslpath -w` + Windows browser), **Windows** (`os.startfile`), **macOS** (`open`), and **Linux desktop** (`xdg-open`), with graceful headless fallback.
- **Interactive setup wizard** (`hub.py init --interactive`, or `init` with no flags) so new users can configure a repo in seconds without memorizing flags.
- **Unified `hub.py demo` subcommand** and native Windows launcher **`agent-hub.cmd`**.
- Simplified beginner-friendly 3-step explanation across `README.md`, `README.zh-CN.md`, `docs/QUICKSTART.md`, and `onboarding/`.

## [1.1.0] - 2026-12-28

### Added
- **Multi-stack presets** in `init_hub.py`: `--stack generic|web|python|go|cpp`, `--lang en|zh`, and `--install-ci github|gitlab|both`.
- **Auto-discovery** of `agent_hub/` or `.agent_hub/` walking upward from the current working directory (`--hub` is now optional across all CLI commands).
- **NUL-safe Git parsing** (`-z`) in `check_ownership.py` for filenames containing spaces, quotes, or non-ASCII UTF-8 characters.
- **Interactive offline dashboard** with light/dark theme toggle, instant client-side search/filter, and EN/ZH localization.
- **Bilingual open-source docs**: English flagship `README.md`, `README.zh-CN.md`, and `docs/QUICKSTART.md`.
- **Second showcase example**: `examples/fullstack-webapp/` (English, TypeScript/OpenAPI monorepo) alongside `examples/modular-service/` (Chinese, modular backend service).
- **Developer ergonomics**: optional ANSI color output (`NO_COLOR` respected), `hub.py version`, `Makefile`, and PEP 621 `pyproject.toml`.

### Security
- Added `safe_resolve_under()` to reject `..` path traversal in `board_file` and `hub_root`.

## [1.0.0] - 2026-12-28

### Added
- Shared single-pass domain model (`scripts/_hub_model.py`) and zero-dependency YAML/frontmatter parser (`scripts/_hub_parser.py`).
- Unified in-process CLI (`scripts/hub.py` and `./agent-hub`): `init`, `doctor`, `status`, `cr new|list|transition`, `contract bump`, `adr new`, `board sync`, `check`, `digest`, and `dashboard`.
- Ownership boundary checker (`scripts/check_ownership.py`) supporting `--files`, `--git-base`, `--working-tree`, `--staged`, CR deletion blocking, governance/contract approval notices, and `--json`.
- Integrity validator (`scripts/check_hub_integrity.py`) detecting duplicate CR IDs, contract version drift (`NEEDS_SYNC`), and resolved temporary shims (`CLEANUP_DUE`).
- Deterministic `DIGEST.md` generator and single-file offline HTML dashboard generator.
- Multi-IDE rule templates (Cursor, Claude Code, GitHub Copilot, AGENTS.md) and 30-second live Git demo (`scripts/run_demo.py`).
- MIT license, SPDX headers, community governance docs, GitHub Actions CI, and GitLab CI configs.
