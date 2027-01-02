---
name: agent-hub
description: "Coordinates parallel multi-developer, multi-agent work inside Git repositories using Agent Hub (agent_hub/ or .agent_hub/). Use this skill whenever working in a repository that contains agent_hub/OWNERSHIP.yaml, checking module write boundaries, pulling actionable cross-session handoff briefs (hub.py handoff), filing or resolving cross-module Change Requests (CRs), bumping shared contract versions, recording Architecture Decision Records (ADRs), tracking temporary shims or stacked PR commits, verifying sibling upstream repository pins, or generating a PR readiness brief."
---

# Agent Hub Multi-Agent Collaboration Skill

Use Agent Hub as the single, Git-native source of truth for module boundaries,
shared contracts, Change Requests (CRs), Architecture Decision Records (ADRs),
and module status boards. Always prefer deterministic `hub.py` CLI commands
over editing YAML files by hand.

## 1. Environment & Identity Check

1. Pick the portable Python invocation:
   - POSIX / macOS / WSL: `python3 -B`
   - Windows (PowerShell/CMD): `py -3 -B` (or `python -B`)
2. Locate the hub directory (`agent_hub/` or `.agent_hub/`). `hub.py` auto-discovers
   it by walking upward from the current working directory.
3. If `agent_hub/OWNERSHIP.yaml` does **not** exist yet and the user wants to
   adopt Agent Hub, bootstrap it:
   ```bash
   python3 -B <path-to-agent-hub>/scripts/hub.py init \
     --target . \
     --project <project-name> \
     --modules <modA,modB> \
     --stack <generic|web|python|go|cpp> \
     --lang <en|zh> \
     --base-branch <main|develop> \
     --install-ide-rules \
     --install-hook \
     --module-me <your-module>
   ```
   *(Pass `--install-skill` alone to install only `.agents/skills/agent-hub/` and `.claude/skills/agent-hub/`.)*
4. Detect your assigned module identity:
   ```bash
   git config --get agent.module
   ```
   If unset, ask the user which module from `agent_hub/OWNERSHIP.yaml` you own
   and run `git config agent.module <module>` (or pass `--module <module>`).
5. Run a quick health check when entering an unfamiliar repo:
   ```bash
   python3 -B agent_hub/scripts/hub.py doctor
   ```

## 2. Non-Negotiable Guardrails

1. **Stay inside your module boundary**: Only edit files matched by your
   module's `write_paths` in `agent_hub/OWNERSHIP.yaml`, your own board card
   `agent_hub/board/<module>.yaml`, and CR files under `agent_hub/rfc/`.
2. **Never delete CR files**: Close unneeded CRs with
   `hub.py cr transition --id <CR-ID> --status REJECTED --note "<reason>"` or `DEFERRED`.
3. **Never hand-edit generated views**: Always regenerate `board/DIGEST.md` and
   `board/DASHBOARD.html` via `hub.py digest` / `hub.py dashboard` (or mutation commands).
4. **Never silently change contracts**: When editing any file under
   `contract_paths`, bump `contracts/REGISTRY.yaml` via `hub.py contract bump`
   and update every file listed in `linked_docs`.
5. **Pause for human sign-off** before:
   - modifying `OWNERSHIP.yaml`, `AGENTS.md`, or `agent_hub/scripts/**`;
   - making a `MAJOR` breaking contract change;
   - superseding an `ACCEPTED` ADR;
   - pushing or merging to a protected branch.

## 3. Standard 4-Phase Collaboration Loop

### Phase 1: Start of Session (Low-Token Sync)

Run these commands and read the minimum required context before writing code:

```bash
python3 -B agent_hub/scripts/hub.py status --module <me>
python3 -B agent_hub/scripts/hub.py handoff --module <me>
python3 -B agent_hub/scripts/hub.py upstream check   # if upstream_repos configured
```

When switching worktrees or sessions, `hub.py handoff --module <me>` (supports `--lang en|zh` and `--json`) returns either a single-line `UP_TO_DATE` or a compact 3-zone actionable brief:
- **Top**: scope & conflict-arbitration rule + prioritized `- [ ]` Checklist (do not skip cleanup items or final checks).
- **Middle**: upstream CR / ADR notes with `[NO_RESOLUTION_NOTE]` and `[TEMPLATE_AC]` gap alerts (inspect `git show --stat <sha>` when flagged).
- **Bottom**: safe closeout commands with exact arguments (using `--remove-blocker` instead of `--clear-blockers` when unresolved blockers remain).

Then read:
1. `agent_hub/board/DIGEST.md` (compact global summary — contracts, drifts, open CRs, shims, ADRs).
2. Any `OPEN` or `ACCEPTED` CR in `agent_hub/rfc/` where `to_module == <me>`.
3. Relevant `ACCEPTED` ADRs in `agent_hub/decisions/`.

If your module shows `NEEDS_SYNC` or `CLEANUP_DUE`, notify the user and address
or schedule that before starting new feature work.

### Phase 2: Cross-Module Changes & Incoming CRs

- **Found a bug/gap in another module?** Stop editing that module's files and file a CR:
  ```bash
  python3 -B agent_hub/scripts/hub.py cr new \
    --from <me> --to <target-module> \
    --priority <P0|P1|P2|P3> \
    --title "<concise summary>" \
    --files "<exact/path1,exact/path2>" \
    --contract "<optional-contract-id>"
  ```
  Fill in exact file/line evidence, minimal suggested diff, and acceptance tests in the created Markdown file.
- **Blocked waiting on an upstream CR?** Add a minimal compat adapter **inside your own module** and register it so cleanup is never forgotten:
  ```bash
  python3 -B agent_hub/scripts/hub.py board sync \
    --module <me> --status ACTIVE \
    --add-shim <CR-ID>=<local/shim/path>
  ```
  Once the linked CR becomes `RESOLVED`, `status` and `check` emit `[CLEANUP_DUE]`. Remove the shim and run `--remove-shim <CR-ID>`. To clear only specific resolved blockers while keeping others active, pass `--remove-blocker <CR-ID>` (repeatable or comma-separated).
- **Resolving an incoming CR assigned to `<me>`**:
  ```bash
  python3 -B agent_hub/scripts/hub.py cr transition --id <CR-ID> --status IMPLEMENTING --note "<plan>"
  # After implementing strictly in your write_paths and passing tests:
  python3 -B agent_hub/scripts/hub.py cr transition \
    --id <CR-ID> --status RESOLVED \
    --commit <short-sha> --note "<test result>"
  ```

### Phase 3: Contracts, ADRs & Stacked Branches

- **Bump a shared contract** (strictly increasing ASCII SemVer, broadcasts `NEEDS_SYNC` and `[SYNC_DOCS]`; `agent_hub/contracts/REGISTRY.yaml` emits `[CONTRACT_APPROVAL_REQUIRED]` rather than an ownership violation):
  ```bash
  python3 -B agent_hub/scripts/hub.py contract bump --id <contract-id> --version <X.Y.Z>
  ```
- **Record or supersede an architecture decision**:
  ```bash
  python3 -B agent_hub/scripts/hub.py adr new \
    --title "<decision title>" \
    --modules "<modA,modB>" \
    --status ACCEPTED \
    --supersedes <OLD-ADR-ID>   # auto-marks OLD-ADR-ID as SUPERSEDED
  ```
- **Working on a stacked branch with temporary baseline imports?** Track commits that must be stripped before merge:
  ```bash
  python3 -B agent_hub/scripts/hub.py board sync \
    --module <me> \
    --stacked-on <parent-branch> \
    --add-strip-commit <short-sha>="<reason to strip before merge>"
  ```
  Clear with `--clear-strip-commits` once rebased onto the real base branch.

### Phase 4: End of Session & Pre-PR Gate

1. Validate ownership boundaries, scope separation, contract bumps, and hub integrity:
   ```bash
   # Run --working-tree before committing to avoid [UNCOMMITTED_CHANGES_NOT_CHECKED] false greens:
   python3 -B agent_hub/scripts/hub.py check --module <me> --working-tree
   python3 -B agent_hub/scripts/hub.py check --module <me> --git-base auto
   ```
   Resolve any `[VIOLATION]`, `[SCOPE_SPLIT_SUGGESTED]`, `[CONTRACT_BUMP_MISSING]`,
   `STRIP_REQUIRED`, `ADR_SUPERSEDE_DRIFT`, or `VERIFICATION_STALE` warning before opening a PR.
   *(When bumping a contract, `[CONTRACT_APPROVAL_REQUIRED]` on `agent_hub/contracts/REGISTRY.yaml` is expected unless `--strict-contracts` is enforced.)*
2. Execute configured contract and module checks:
   ```bash
   python3 -B agent_hub/scripts/hub.py verify --module <me>
   ```
3. Sync your board card with branch, SHA, contract versions, and verification evidence:
   ```bash
   python3 -B agent_hub/scripts/hub.py board sync \
     --module <me> \
     --status <ACTIVE|BLOCKED|READY_FOR_MERGE> \
     --summary "<one-line status>" \
     --verify-profiles unit,integration \
     --verify-status PASS
   ```
4. Generate a PR readiness brief (double-checks target branch against `default_base_branch`):
   ```bash
   python3 -B agent_hub/scripts/hub.py pr-brief \
     --module <me> \
     --target-branch <target-branch>
   ```

## 4. Deep-Dive References

Read these only when you need detailed flags, exit codes, or step-by-step runbooks:

- [CLI Reference](./references/cli-reference.md) — Complete subcommand matrix, flags, exit codes, and warning codes.
- [Collaboration Playbook](./references/collaboration-playbook.md) — End-to-end recipes for bootstrapping, CR resolution, shims, contracts/ADRs, and stacked PRs.
