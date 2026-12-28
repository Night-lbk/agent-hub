# Changelog

All notable changes to Agent Hub are documented in this file.

## [1.0.0] - 2026-12-28

### Added
- Shared single-pass domain model (`scripts/_hub_model.py`) and zero-dependency YAML/frontmatter parser (`scripts/_hub_parser.py`).
- Unified in-process CLI (`scripts/hub.py` and `./agent-hub`): `init`, `doctor`, `status`, `cr new|list|transition`, `contract bump`, `adr new`, `board sync`, `check`, `digest`, and `dashboard`.
- Ownership boundary checker (`scripts/check_ownership.py`) supporting `--files`, `--git-base`, `--working-tree`, `--staged`, CR deletion blocking, governance/contract approval notices, and `--json`.
- Integrity validator (`scripts/check_hub_integrity.py`) detecting duplicate CR IDs, contract version drift (`NEEDS_SYNC`), and resolved temporary shims (`CLEANUP_DUE`).
- Deterministic `DIGEST.md` generator and single-file offline HTML dashboard generator.
- Multi-IDE rule templates (Cursor, Claude Code, GitHub Copilot, AGENTS.md) and 30-second live Git demo (`scripts/run_demo.py`).
- Generic `examples/distributed-rpc/` showcase and 14 stdlib unit tests (`tests/test_agent_hub.py`).
- MIT license, SPDX headers, community governance docs, GitHub Actions CI, and GitLab CI configs.
