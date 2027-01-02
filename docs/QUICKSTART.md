# 5-Minute Quickstart

[Back to README](../README.md) | [中文快速上手](../onboarding/TEAM_QUICKSTART_15MIN.md)

## 1. Initialize in Any Git Repository

```bash
python3 /path/to/agent-hub/scripts/hub.py init \
  --target . \
  --project my-monorepo \
  --modules frontend,backend,worker \
  --stack web \
  --lang en \
  --install-ide-rules \
  --install-ci github \
  --install-hook \
  --module-me frontend
```

This creates:
- `agent_hub/` — `OWNERSHIP.yaml`, `contracts/REGISTRY.yaml`, `board/*.yaml`, `rfc/`, `decisions/`, and standalone scripts.
- Portable Agent Skill: `.agents/skills/agent-hub/SKILL.md` and `.claude/skills/agent-hub/SKILL.md` (use `--install-skill` alone to install only the skill).
- Native AI tool rules: `AGENTS.md`, `.cursor/rules/agent-hub.mdc`, `CLAUDE.md`, `.github/copilot-instructions.md`.
- `.github/workflows/agent-hub.yml` and an executable `.git/hooks/pre-push` guard.

## 2. Daily Workflow

```bash
# 1. Start your day or switch worktrees (auto-discovers agent_hub/ from any subdirectory)
python3 -B agent_hub/scripts/hub.py status --module frontend
python3 -B agent_hub/scripts/hub.py handoff --module frontend

# 2. Need a change in another module? File a CR instead of editing their code
python3 -B agent_hub/scripts/hub.py cr new \
  --from frontend --to backend --priority P1 \
  --title "Add nextCursor to GET /v1/orders" \
  --files packages/backend/src/routes/orders.ts

# 3. Unblocked by a local compat shim? Register it so CI reminds you to remove it
python3 -B agent_hub/scripts/hub.py board sync \
  --module frontend --status ACTIVE \
  --add-shim CR-20261228-frontend-01=packages/frontend/src/compat/cursorShim.ts
# Clear individual blockers or resolved shims cleanly:
# python3 -B agent_hub/scripts/hub.py board sync --module frontend --remove-shim <CR-ID> --remove-blocker <CR-ID>

# 4. Before committing: verify no out-of-boundary or untracked edits exist
python3 -B agent_hub/scripts/hub.py check --working-tree
# Note: running --git-base auto with 0 committed entries and a dirty tree prints [UNCOMMITTED_CHANGES_NOT_CHECKED].

# 5. Generate and auto-open the interactive offline dashboard (WSL/Windows/macOS/Linux)
python3 -B agent_hub/scripts/hub.py dashboard --open
```

Prefer guided setup? Run `python3 -B /path/to/agent-hub/scripts/hub.py init --interactive` instead of passing flags manually.

## 3. Machine-Readable Mode for AI Agents & CI

Append `--json` to `status`, `handoff`, `doctor`, `cr list`, `check`, `verify`, or `upstream check` to emit strict JSON:

```bash
python3 -B agent_hub/scripts/hub.py status --module frontend --json
python3 -B agent_hub/scripts/hub.py handoff --module frontend --json
python3 -B agent_hub/scripts/hub.py check --working-tree --json
```

## 4. Contract Evolution

When updating shared contracts under `contract_paths`, bump the SemVer and let Agent Hub broadcast `NEEDS_SYNC` automatically (changes to `agent_hub/contracts/REGISTRY.yaml` are classified as `[CONTRACT_APPROVAL_REQUIRED]`):

```bash
python3 -B agent_hub/scripts/hub.py contract bump --id openapi-v1 --version 1.4.0
```

## 5. Pre-PR Verification

Before opening a pull request, run configured checks, verify any pinned sibling repos, and generate a PR readiness brief:

```bash
python3 -B agent_hub/scripts/hub.py verify --module frontend
python3 -B agent_hub/scripts/hub.py upstream check
python3 -B agent_hub/scripts/hub.py pr-brief --module frontend --target-branch main
```
