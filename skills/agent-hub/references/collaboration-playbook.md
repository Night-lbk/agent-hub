# Agent Hub Collaboration Playbook

Concrete end-to-end recipes for the six most common multi-agent workflows.

## Recipe 1: Bootstrap a New Repository

```bash
python3 -B <path-to-agent-hub>/scripts/hub.py init \
  --target . \
  --project my-service \
  --modules gateway,orders,inventory,billing \
  --stack python \
  --lang en \
  --base-branch main \
  --install-ide-rules \
  --install-ci github \
  --install-hook \
  --module-me gateway

python3 -B agent_hub/scripts/hub.py doctor
```

Notes:
- `--install-ide-rules` also installs `.agents/skills/agent-hub/` and `.claude/skills/agent-hub/`.
- Customize `write_paths`, `verify_cmds`, and `contract_paths` in `agent_hub/OWNERSHIP.yaml` right after bootstrap, then run `hub.py check --strict`.

## Recipe 2: Resolve an Incoming CR Cleanly

1. Read `agent_hub/board/DIGEST.md` and the CR file under `agent_hub/rfc/`.
2. Transition to `IMPLEMENTING`:
   ```bash
   python3 -B agent_hub/scripts/hub.py cr transition \
     --id CR-0001 --status IMPLEMENTING --note "Aligning constant and adding contract test"
   ```
3. Edit **only** files inside your module's `write_paths` and run tests:
   ```bash
   python3 -B agent_hub/scripts/hub.py verify --module billing
   python3 -B agent_hub/scripts/hub.py check --module billing --working-tree
   python3 -B agent_hub/scripts/hub.py check --module billing --git-base auto
   ```
4. Commit your fix, record the short SHA, and close the CR:
   ```bash
   python3 -B agent_hub/scripts/hub.py cr transition \
     --id CR-0001 --status RESOLVED --commit <short-sha> --note "All unit and contract tests pass"
   python3 -B agent_hub/scripts/hub.py board sync \
     --module billing --status READY_FOR_MERGE --contract event-schema=1.1.0 \
     --verify-profiles unit,integration --verify-status PASS
   ```

## Recipe 3: Stay Unblocked with a Temporary Shim & Clean It Up

When another module owns the fix you need:

```bash
# 1. File the CR instead of touching their files
python3 -B agent_hub/scripts/hub.py cr new \
  --from gateway --to inventory --priority P1 \
  --title "propagate trace_id in InventoryService::Reserve" \
  --files src/inventory/service.py \
  --contract service-api-contract

# 2. Add a minimal local adapter inside src/gateway/ and track it
python3 -B agent_hub/scripts/hub.py board sync \
  --module gateway --status ACTIVE \
  --add-shim <CR-ID>=src/gateway/compat/inventory_adapter.py
```

Later, once `inventory` marks `<CR-ID>` as `RESOLVED`:

1. `hub.py status --module gateway` prints `[CLEANUP_DUE] gateway: src/gateway/compat/inventory_adapter.py`.
2. Delete the adapter, switch to the real interface, re-run tests, and clear the shim:
   ```bash
   python3 -B agent_hub/scripts/hub.py board sync \
     --module gateway --remove-shim <CR-ID> --contract service-api-contract=1.2.0
   ```

## Recipe 4: Evolve a Shared Contract & Supersede an ADR

1. Draft and obtain human approval for the ADR (automatically marks the old one `SUPERSEDED`):
   ```bash
   python3 -B agent_hub/scripts/hub.py adr new \
     --title "Switch event pagination to cursor tokens" \
     --modules "orders,inventory,billing" \
     --status ACCEPTED \
     --supersedes ADR-0001
   ```
2. Update the contract file(s) under `contract_paths` and bump SemVer:
   ```bash
   python3 -B agent_hub/scripts/hub.py contract bump \
     --id event-schema --version 2.0.0
   ```
3. Check the printed `[NEEDS_SYNC]` consumers and `[SYNC_DOCS]` documentation files, update the docs, and file follow-up CRs if needed.

## Recipe 5: Prepare a Stacked PR Safely

When developing on top of another unmerged branch:

```bash
# During stacked development: record temporary baseline commits
python3 -B agent_hub/scripts/hub.py board sync \
  --module orders --status ACTIVE \
  --stacked-on feat/base-contract \
  --add-strip-commit a1b2c3d4="temporary upstream baseline import"

# Before opening the PR against main/develop:
# 1. Rebase --onto to remove temporary commits, then clear them
python3 -B agent_hub/scripts/hub.py board sync --module orders --clear-strip-commits

# 2. Check ownership, verify, record fresh verification evidence, and generate PR brief
python3 -B agent_hub/scripts/hub.py check --module orders --git-base auto
python3 -B agent_hub/scripts/hub.py verify --module orders
python3 -B agent_hub/scripts/hub.py board sync \
  --module orders --status READY_FOR_MERGE \
  --verify-profiles unit,integration --verify-status PASS
python3 -B agent_hub/scripts/hub.py pr-brief \
  --module orders --target-branch main --out pr_brief.md
```

## Recipe 6: Pull-Based Handoff Across Sessions or Worktrees

When resuming a downstream module after an upstream CR resolves or a contract bumps:

```bash
# 1. Pull the compact EN/ZH 3-zone handoff brief (or UP_TO_DATE if clean)
python3 -B agent_hub/scripts/hub.py handoff --module gateway --lang en
```

2. Follow the **top Checklist** first (respecting the conflict-arbitration rule: pause and ask the human if a verbal preference conflicts with a Checklist item).
3. If the middle section flags `[NO_RESOLUTION_NOTE]` or `[TEMPLATE_AC]`, inspect the upstream change directly before adapting:
   ```bash
   git show --stat <resolution-commit>
   ```
4. Delete any `CLEANUP_DUE` temporary shim, adapt to the updated contract, run tests, check boundaries (`--working-tree` before commit), and run the **bottom safe closeout commands** (using `--remove-blocker <CR-ID>` — repeatable or comma-separated — when other unresolved blockers remain, instead of `--clear-blockers`).
5. Confirm `hub.py status --module gateway` and `hub.py handoff --module gateway` show clean / `UP_TO_DATE`.
