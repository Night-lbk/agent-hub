# Agent Hub

**English** | [简体中文](README.zh-CN.md)

[![License: MIT + NO CLAUDE](https://img.shields.io/badge/License-MIT%20%2B%20NO%20CLAUDE-red.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB.svg)](pyproject.toml)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-zero%20(stdlib%20only)-brightgreen.svg)](pyproject.toml)
[![CI](https://github.com/Night-lbk/agent-hub/actions/workflows/ci.yml/badge.svg)](.github/workflows/ci.yml)

**A Git-native collaboration hub for teams where multiple developers each code with their own AI agent.**

Stop letting AI agents accidentally edit another teammate's module, silently drift API contracts, or leave critical decisions trapped in private chat logs. Agent Hub gives every agent team a **versioned shared blackboard**, **hard ownership guardrails**, **structured cross-module Change Requests (CRs)**, **temporary shim cleanup tracking**, and an **offline interactive dashboard** — with **zero external dependencies**.

---

## Why Agent Hub?

| Problem with parallel AI coding | How Agent Hub solves it |
|---|---|
| **Cross-module intrusion** — Agent A "helpfully" edits Module B during integration, causing merge nightmares | `OWNERSHIP.yaml` allowlists + NUL-safe Git checks (`--working-tree`, `--staged`, `--git-base`) block out-of-boundary edits and CR deletions |
| **Silent contract / ABI drift** — Frontend, backend, or system agents copy stale types or constants | Single-source `contracts/REGISTRY.yaml` + SemVer `contract bump` automatically flags every outdated consumer as `NEEDS_SYNC` |
| **Temporary glue becomes permanent debt** — Workarounds stay long after upstream ships the fix | `temporary_shims` links local compat code to a CR ID; as soon as the CR is `RESOLVED`, CI emits `[CLEANUP_DUE]` |
| **Context loss & token bloat** — Every new chat session misses what other modules changed | Deterministic, merge-conflict-free `board/DIGEST.md` gives any AI agent global awareness in ~30 lines |
| **Hand-assembling cross-session prompts** — Humans act as a message queue re-explaining constraints after switching worktrees | Pull-based `hub.py handoff --module <me>` emits a compact EN/ZH 3-zone task brief (Checklist, CR/ADR notes, safe closeout commands) or `UP_TO_DATE` |
| **Repeatedly reversed decisions** — Tomorrow's agent undoes today's architecture decision | Lightweight `decisions/ADR-*.md` records accepted invariants that agents must check before editing |

## Who Is This For?

- **Multi-developer teams** using Cursor, Claude Code, Codex, Copilot, Windsurf, or Antigravity in a shared monorepo.
- **Solo builders** running several specialized AI agents in parallel across `frontend`, `backend`, and `worker`.
- **Platform, infra, and systems teams** coordinating strict C++/Go/Rust/Python interfaces, ABIs, and OpenAPI schemas.

---

## How It Works in 3 Steps

1. **Draw the lines** — `OWNERSHIP.yaml` lists which folder belongs to which module (and which AI agent).
2. **Sync from one short page** — Every agent reads `board/DIGEST.md` (~30 lines) or pulls `hub.py handoff --module <me>` instead of guessing what teammates changed.
3. **Request, don't intrude** — Need a fix in someone else's code? Run `hub.py cr new` instead of letting your AI edit their files.

---

## Try It in 60 Seconds (Auto-Opens Browser)

```bash
git clone https://github.com/Night-lbk/agent-hub.git
cd agent-hub

# WSL / macOS / Linux — runs a real 30-second Git demo and opens DASHBOARD.html
python3 scripts/hub.py demo --open

# Windows PowerShell / CMD
.\agent-hub.cmd demo --open
```

> **Cross-platform browser support (`--open`):** automatically detects **WSL** (`wslpath -w` + Windows browser), **Windows** (`os.startfile`), **macOS** (`open`), and **Linux desktop** (`xdg-open`). On headless SSH servers, it prints a ready-to-copy `python3 -m http.server` command instead of crashing.

The demo walks through all 6 steps automatically:
1. Bootstraps `agent_hub/` with IDE rules and a `pre-push` hook.
2. Simulates a cross-module edit and **blocks it (`[VIOLATION]`)**.
3. Reverts the intrusion, opens a collision-free **CR**, and registers a **temporary shim**.
4. Transitions the CR through the state machine to `RESOLVED`.
5. Runs `hub.py status` and flags **`[CLEANUP_DUE]`** for the temporary shim.
6. Generates an interactive, zero-dependency offline **`DASHBOARD.html`** (light/dark theme + instant search).

### Example Terminal Output

```text
$ agent-hub status --module frontend
=== fullstack-webapp-demo Status Brief ===
Focus module: frontend

Modules:
  - backend      [READY_FOR_MERGE] feat/checkout-idempotency@9b1d7e20 | OK
  - frontend     [ACTIVE         ] feat/orders-infinite-scroll@4f2a9c11 | NEEDS_SYNC(openapi-v1:1.2.0->1.3.0)
  - worker       [BLOCKED        ] fix/payment-retry-queue@77a3c8d2 | NEEDS_SYNC(shared-ts-types:1.1.0->1.2.0)

Inbox CRs (0):

Outbox CRs (1):
  - CR-0001 [P1/OPEN] ->backend: add cursor and nextCursor fields to GET /v1/orders
```

---

## Drop It Into Your Repository (Interactive Wizard or One-Liner)

Don't want to remember flags? Just run the guided wizard:

```bash
python3 /path/to/agent-hub/scripts/hub.py init --interactive
```

Or pass flags directly:

```bash
python3 /path/to/agent-hub/scripts/hub.py init \
  --target /path/to/your-repo \
  --project my-app \
  --modules frontend,backend,worker \
  --stack web \
  --lang en \
  --install-ide-rules \
  --install-ci github \
  --install-hook \
  --module-me frontend
```

Optional: install the `agent-hub` CLI globally in editable mode (`pip install -e .`), or invoke `python3 agent_hub/scripts/hub.py` directly with zero installation. `agent_hub/` is **auto-discovered** from any subdirectory inside your repository, so `--hub` is optional.

### Built-In Tech-Stack Presets (`--stack`)

| Preset | Contract Path | Module Write Paths | Best For |
|---|---|---|---|
| `web` | `packages/contracts/**` | `packages/<mod>/**` | TypeScript / React / Next.js / Node monorepos |
| `python` | `src/contracts/**` | `src/<mod>/**`, `tests/<mod>/**` | Python services, ML & data pipelines |
| `go` | `pkg/contracts/**` | `internal/<mod>/**`, `pkg/<mod>/**` | Go microservices |
| `cpp` | `src/contracts/**` | `src/<mod>/**`, `test/<mod>/**` | C/C++ / systems / embedded repos |
| `generic` | `src/contracts/**` | `src/<mod>/**`, `test/<mod>/**` | Any custom repository layout |

---

## Works With Every AI Coding Tool (Including Plug-and-Play Agent Skill)

`init --install-ide-rules` generates native configuration files **and** installs the portable **`agent-hub` skill** without overwriting your existing docs:

| AI Tool | File Generated |
|---|---|
| **Antigravity / Codex / Agent Skills** | `.agents/skills/agent-hub/SKILL.md` + root `AGENTS.md` |
| **Claude Code** | `.claude/skills/agent-hub/SKILL.md` + `CLAUDE.md` (marked section appended safely) |
| **Cursor** | `.cursor/rules/agent-hub.mdc` (`alwaysApply: true`) |
| **GitHub Copilot** | `.github/copilot-instructions.md` |

To install **only** the skill into an existing repo, pass `--install-skill` (or copy [`skills/agent-hub/`](skills/agent-hub/SKILL.md) into `.agents/skills/agent-hub/`, `.claude/skills/agent-hub/`, or your global `~/.gemini/config/skills/agent-hub/` / `~/.claude/skills/agent-hub/` directory). Any agent that reads `SKILL.md` immediately knows the full 4-phase workflow, CLI flags, guardrails, and diagnostic codes.

---

## CLI Cheat Sheet

| Task | Command |
|---|---|
| Health check | `hub.py doctor` |
| Standup brief (JSON available) | `hub.py status --module <me> [--json]` |
| Pull-based handoff brief | `hub.py handoff --module <me> [--lang en\|zh] [--json]` |
| Open a collision-free CR | `hub.py cr new --from <me> --to <owner> --priority P1 --title "..."` |
| List open CRs | `hub.py cr list --to <me> --open [--json]` |
| Transition CR status | `hub.py cr transition --id <CR-ID> --status RESOLVED --commit <sha>` |
| Bump contract & notify consumers | `hub.py contract bump --id <contract> --version 1.4.0` |
| Record an architecture decision | `hub.py adr new --title "..." --modules "frontend,backend"` |
| Sync board card from Git | `hub.py board sync --module <me> --status ACTIVE [--add-shim CR=path] [--remove-blocker ID]` |
| Check before commit / push | `hub.py check --working-tree` (or `--staged` / `--git-base auto`; emits `[UNCOMMITTED_CHANGES_NOT_CHECKED]` if 0 committed entries with dirty tree) |
| Run contract/module checks | `hub.py verify [--module <me>] [--dry-run] [--json]` |
| Check pinned upstream repos | `hub.py upstream check [--strict] [--json]` |
| Generate PR readiness brief | `hub.py pr-brief --module <me> --target-branch <base>` |
| Generate deterministic digest | `hub.py digest [--lang en\|zh]` |
| Generate interactive HTML dashboard | `hub.py dashboard [--open] [--lang en\|zh]` |
| Run 30-second live demo | `hub.py demo [--open]` |

---

## Architecture Overview

```mermaid
flowchart TB
    L1["L1 Shared Blackboard: agent_hub/ (AGENTS.md + board/ + rfc/ + decisions/)"]
    L2["L2 Boundaries & Contracts: OWNERSHIP.yaml + contracts/REGISTRY.yaml + temporary_shims"]
    L3["L3 CLI, Skill & IDE Rules: hub.py (status/handoff/cr/board) + Agent Skill + Cursor/Claude/Copilot/AGENTS.md"]
    L4["L4 Deterministic Gates & UI: NUL-safe ownership & REGISTRY.yaml guard + verify / upstream / pr-brief + DIGEST.md + DASHBOARD.html"]
    L4 -->|"Blocks intrusion / CR deletion / drift"| L1
    L3 <-->|"status / handoff / cr / contract / board sync"| L1
    L3 -->|"Enforces"| L2
    L4 -->|"Validates"| L2
```

---

## Included Examples

- **[`examples/fullstack-webapp/`](examples/fullstack-webapp/OWNERSHIP.yaml)** *(English)* — TypeScript / OpenAPI monorepo (`frontend`, `backend`, `worker`) with cursor pagination CR, payment idempotency P0 CR, and a tracked frontend shim.
  - Pre-generated: [DIGEST.md](examples/fullstack-webapp/board/DIGEST.md) · [DASHBOARD.html](examples/fullstack-webapp/board/DASHBOARD.html)
- **[`examples/modular-service/`](examples/modular-service/OWNERSHIP.yaml)** *(中文)* — Modular backend service monorepo (`gateway`, `orders`, `inventory`, `billing`) demonstrating shared event schemas, `trace_id` propagation CR, and a tracked compatibility shim.
  - Pre-generated: [DIGEST.md](examples/modular-service/board/DIGEST.md) · [DASHBOARD.html](examples/modular-service/board/DASHBOARD.html)

## Documentation

- **Quickstart (English):** [docs/QUICKSTART.md](docs/QUICKSTART.md)
- **Portable Agent Skill:** [SKILL.md](skills/agent-hub/SKILL.md) · [CLI Reference](skills/agent-hub/references/cli-reference.md) · [Collaboration Playbook](skills/agent-hub/references/collaboration-playbook.md)
- **Full Chinese Docs & Design Specs:**
  - [00｜v0.1 评估与优化设计](docs/00-evaluation-and-v2-optimizations.md)
  - [01｜架构全景与协作协议](docs/01-architecture-and-protocol.md)
  - [02｜数据 Schema 与工件生命周期](docs/02-data-schemas-and-lifecycle.md)
  - [03｜Agent 角色分工与协作规则](docs/03-agent-roles-and-collaboration-rules.md)
  - [04｜CI 自动化与 Git 集成指南](docs/04-ci-automation-and-git-integration.md)
  - [05｜落地路线图与治理指标](docs/05-adoption-roadmap-and-metrics.md)
- **Team Onboarding (中文):** [15 分钟上手指南](onboarding/TEAM_QUICKSTART_15MIN.md) · [20 分钟演练剧本](onboarding/LIVE_WORKSHOP_DRILL.md)

## Contributing & License

Contributions are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), [SECURITY.md](SECURITY.md), and [CHANGELOG.md](CHANGELOG.md).

Licensed under the [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE) (`LicenseRef-MITNC-1.0`).
