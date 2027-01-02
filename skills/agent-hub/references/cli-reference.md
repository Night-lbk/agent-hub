# Agent Hub CLI & Governance Reference

All commands run via `python3 -B agent_hub/scripts/hub.py <command>` (Windows: `py -3 -B agent_hub\scripts\hub.py <command>`), or `agent-hub <command>` if installed with `pip install -e .`. The `--hub` flag is optional when `agent_hub/` or `.agent_hub/` is discoverable in the current directory or an ancestor.

## 1. Subcommand Matrix

| Command | Key Flags | Purpose |
|---|---|---|
| `version` | — | Print installed Agent Hub version |
| `init` | `--target`, `--project`, `--modules`, `--stack`, `--lang en\|zh`, `--base-branch`, `--install-ide-rules`, `--install-skill`, `--install-ci github\|gitlab\|both`, `--install-hook`, `--module-me`, `--interactive`, `--force` | Bootstrap `agent_hub/` (and optionally IDE rules, Agent Skill, CI workflows, and `pre-push` hook) |
| `doctor` | `--repo .`, `--json` | Check Python, `OWNERSHIP.yaml`, `.gitignore`, `agent.module`, `pre-push` hook, `agent_skill`, `default_base_branch`, `upstream_repos`, and integrity |
| `status` | `--module <me>`, `--json` | One-screen brief: module statuses, drifts, inbox/outbox CRs, and `CLEANUP_DUE` shims |
| `handoff` | `--module` / `--to`, `--repo .`, `--lang en\|zh`, `--json` | Generate a compact bilingual 3-zone actionable handoff brief (Checklist, CR/ADR notes, safe closeout commands) or `UP_TO_DATE` |
| `cr new` | `--from`, `--to`, `--priority P0\|P1\|P2\|P3`, `--title`, `--files`, `--contract`, `--id` | Create collision-free `CR-<YYYYMMDD>-<from>-<NN>-*.md` and refresh `DIGEST.md` |
| `cr list` | `--to`, `--from`, `--open`, `--json` | Filter and list CR records |
| `cr transition` | `--id`, `--status`, `--commit`, `--note` | Transition CR state following the state machine (`RESOLVED` requires `--commit`) |
| `contract bump` | `--id`, `--version X.Y.Z`, `--allow-same` | Increment contract SemVer (blocks downgrades), broadcast `NEEDS_SYNC`, and print `[SYNC_DOCS]` |
| `adr new` | `--title`, `--modules`, `--owners`, `--status`, `--supersedes`, `--id` | Create numbered `ADR-XXXX-*.md` (rejects duplicate `--id` with `exit 1`); with `--status ACCEPTED --supersedes <OLD>` auto-marks `<OLD>` as `SUPERSEDED` |
| `board sync` | `--module`, `--repo .`, `--status`, `--summary`, `--contract ID=VER`, `--add-blocker`, `--remove-blocker`, `--clear-blockers`, `--add-shim CR=PATH`, `--remove-shim CR`, `--stacked-on`, `--add-strip-commit SHA=REASON`, `--clear-strip-commits`, `--verify-profiles`, `--verify-status PASS\|FAIL` | Update `board/<module>.yaml` with Git branch/HEAD SHA and regenerate `DIGEST.md` (`--remove-blocker` accepts repeated flags or comma-separated IDs) |
| `check` | `--module`, `--repo .`, `--files`, `--working-tree`, `--staged`, `--git-base <ref\|auto>`, `--strict`, `--strict-contracts`, `--strict-governance`, `--json` | Run ownership boundary check and hub integrity validation |
| `verify` | `--repo .`, `--contract`, `--module`, `--dry-run`, `--timeout`, `--json` | Execute configured contract `verify_cmd` and module `verify_cmds` (unknown `--module` / `--contract` exits `2`) |
| `upstream check` | `--repo .`, `--strict`, `--json` | Compare sibling repo HEADs against `upstream_repos.*.pinned_sha` in `REGISTRY.yaml` |
| `pr-brief` | `--module`, `--repo .`, `--git-base`, `--target-branch`, `--out` | Generate Markdown PR description auditing target base branch, ownership, contracts, shims, `strip_before_merge`, and verification evidence |
| `digest` | `--out`, `--lang en\|zh`, `--with-timestamp` | Regenerate deterministic `board/DIGEST.md` (zero trailing whitespace, sequential numbering) |
| `dashboard` | `--out`, `--lang en\|zh`, `--open` | Generate zero-dependency offline HTML dashboard (auto-opens across WSL/Windows/macOS/Linux with `--open`) |
| `demo` | `--keep`, `--open` | Run a 30-second self-contained real Git collaboration walkthrough |

## 2. Exit Codes

| Exit Code | Meaning |
|---:|---|
| `0` | Success / gate passed |
| `1` | Policy violation, integrity error, failing `verify` command, `UPSTREAM_DRIFT`, illegal CR transition, or `--strict*` warning |
| `2` | Usage / configuration error (missing required flag, unknown module/contract, missing `--commit` on `RESOLVED`) |

## 3. Diagnostic & Warning Codes

| Code | Source | Meaning & Required Action |
|---|---|---|
| `[VIOLATION]` | `check_ownership.py` | Edited file outside `write_paths` or deleted a `CR-*.md` file. Revert and file a CR instead. |
| `[CONTRACT_APPROVAL_REQUIRED]` | `check_ownership.py` | Touched a file under `contract_paths` or `agent_hub/contracts/REGISTRY.yaml`. Requires Contract Architect + Consumer sign-off (blocked only under `--strict-contracts`). |
| `[CONTRACT_BUMP_MISSING]` | `check_ownership.py` | Changed `contract_paths` without updating `contracts/REGISTRY.yaml`. Run `hub.py contract bump`. |
| `[SCOPE_SPLIT_SUGGESTED]` | `check_ownership.py` | Diff mixes your module with another module's files. Split unrelated fixes into a separate branch/PR. |
| `[GOVERNANCE_APPROVAL_REQUIRED]` | `check_ownership.py` | Modified `OWNERSHIP.yaml`, `AGENTS.md`, or `scripts/**`. Requires human architect approval. |
| `NEEDS_SYNC` | `check_hub_integrity.py` | Module's `consumed_contracts` version is older than `REGISTRY.yaml`. Adapt and run `board sync --contract <id>=<ver>`. |
| `CLEANUP_DUE` | `check_hub_integrity.py` | A `temporary_shims` entry references a `RESOLVED` CR. Delete the shim and run `board sync --remove-shim <CR-ID>`. |
| `ADR_SUPERSEDE_DRIFT` | `check_hub_integrity.py` | An `ACCEPTED` ADR declares `supersedes` for another ADR that is still `ACCEPTED`. Mark the old one `SUPERSEDED`. |
| `STRIP_REQUIRED` | `check_hub_integrity.py` | Module is `READY_FOR_MERGE` while `strip_before_merge` is non-empty. Rebase `--onto` to remove temporary baseline commits, then `--clear-strip-commits`. |
| `VERIFICATION_STALE` | `check_hub_integrity.py` | Module is `READY_FOR_MERGE` with `verification.status != PASS` or `verification.sha != head_sha`. Re-run tests and sync verification evidence. |
| `UPSTREAM_DRIFT` | `hub.py upstream check` | Local sibling repo HEAD moved away from `pinned_sha`. Review upstream contract changes and update pin deliberately. |
| `TARGET BRANCH MISMATCH` | `hub.py pr-brief` | `--target-branch` differs from `OWNERSHIP.yaml`'s `default_base_branch`. Retarget the PR to the right base branch. |
| `[NO_RESOLUTION_NOTE]` | `hub.py handoff` | A `RESOLVED` CR has an empty or trivial resolution note (e.g. `done`). Inspect `git show --stat <sha>` before adapting. |
| `[TEMPLATE_AC]` | `hub.py handoff` | CR Acceptance Criteria still contains only the default template placeholder. Inspect the CR file or resolution commit directly. |
| `[UNCOMMITTED_CHANGES_NOT_CHECKED]` | `check_ownership.py` | `--git-base` found 0 committed entries while the working tree has uncommitted edits. Run `hub.py check --module <mod> --working-tree` before committing. |

## 4. CR State Machine

Valid transitions:

- `DRAFT` → `OPEN`, `REJECTED`, `DEFERRED`
- `OPEN` → `ACCEPTED`, `IMPLEMENTING`, `REJECTED`, `DEFERRED`
- `ACCEPTED` → `IMPLEMENTING`, `VERIFIED`, `REJECTED`, `DEFERRED`
- `IMPLEMENTING` → `VERIFIED`, `RESOLVED`, `DEFERRED`, `REJECTED`
- `VERIFIED` → `RESOLVED`, `IMPLEMENTING`
- `DEFERRED` → `OPEN`, `ACCEPTED`, `REJECTED`
- `RESOLVED`, `REJECTED` → *(terminal)*
