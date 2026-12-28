#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Unified in-process CLI for Agent Hub multi-agent collaboration space."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import List

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from _hub_model import HUB_VERSION, load_hub_snapshot, open_in_browser, resolve_hub_dir, style, to_windows_path  # noqa: E402
from _hub_parser import (  # noqa: E402
    CR_ALLOWED_TRANSITIONS,
    HubParseError,
    VALID_ADR_STATUS,
    VALID_BOARD_STATUS,
    VALID_CR_STATUS,
    VALID_PRIORITIES,
    load_frontmatter,
    load_yaml_file,
    parse_semver,
    save_yaml_file,
    write_frontmatter,
)
from check_hub_integrity import print_integrity_report, run_integrity_check  # noqa: E402
from check_ownership import print_ownership_report, run_ownership_check  # noqa: E402
from generate_dashboard import generate_dashboard  # noqa: E402
from generate_digest import generate_digest  # noqa: E402


def _slugify(title: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", title.lower()).strip("-")
    return (s[:40] or "change").strip("-")


def _git_output(repo: Path, cmd: List[str]) -> str:
    proc = subprocess.run(["git", "-C", str(repo)] + cmd, capture_output=True, text=True)
    return proc.stdout.strip() if proc.returncode == 0 else ""


def _next_cr_id(rfc_dir: Path, from_mod: str) -> str:
    today_compact = date.today().strftime("%Y%m%d")
    prefix = f"CR-{today_compact}-{from_mod}-"
    existing_nums: List[int] = []
    if rfc_dir.is_dir():
        for cp in rfc_dir.glob("CR-*.md"):
            try:
                fm, _ = load_frontmatter(cp)
            except HubParseError:
                continue
            cid = str(fm.get("id", ""))
            if cid.startswith(prefix):
                tail = cid[len(prefix) :]
                if tail.isdigit():
                    existing_nums.append(int(tail))
    return f"{prefix}{max(existing_nums, default=0) + 1:02d}"


def _next_adr_id(adr_dir: Path) -> str:
    nums: List[int] = []
    if adr_dir.is_dir():
        for ap in adr_dir.glob("ADR-*.md"):
            m = re.match(r"ADR-(\d+)", ap.name)
            if m:
                nums.append(int(m.group(1)))
    return f"ADR-{max(nums, default=0) + 1:04d}"


def _find_cr_file(rfc_dir: Path, cr_id: str) -> Path | None:
    if not rfc_dir.is_dir():
        return None
    for cp in sorted(rfc_dir.glob("CR-*.md")):
        try:
            fm, _ = load_frontmatter(cp)
        except HubParseError:
            continue
        if str(fm.get("id", "")) == cr_id:
            return cp
    return None


def cmd_doctor(args: argparse.Namespace) -> int:
    hub_dir = resolve_hub_dir(args.hub)
    repo_dir = Path(args.repo).resolve()
    checks: List[dict] = []
    issues = 0

    checks.append({"name": "python", "status": "OK", "detail": sys.version.split()[0]})
    own_ok = (hub_dir / "OWNERSHIP.yaml").is_file()
    checks.append({"name": "ownership_file", "status": "OK" if own_ok else "FAIL", "detail": str(hub_dir / "OWNERSHIP.yaml")})
    if not own_ok:
        issues += 1

    if (repo_dir / ".git").is_dir():
        mod = _git_output(repo_dir, ["config", "--get", "agent.module"])
        checks.append(
            {
                "name": "git_agent_module",
                "status": "OK" if mod else "WARN",
                "detail": mod or "unset (run: git config agent.module <module>)",
            }
        )
        hook = repo_dir / ".git" / "hooks" / "pre-push"
        checks.append(
            {
                "name": "pre_push_hook",
                "status": "OK" if hook.is_file() else "WARN",
                "detail": str(hook) if hook.is_file() else "not installed (init --install-hook)",
            }
        )
    else:
        checks.append({"name": "git_repo", "status": "WARN", "detail": f"{repo_dir} is not a git repo"})

    rc, snap = run_integrity_check(hub_dir, strict=False)
    overall = 1 if (issues > 0 or rc != 0) else 0
    if args.json:
        print(json.dumps({"status": "PASS" if overall == 0 else "FAIL", "checks": checks, "integrity": snap.to_dict()}, ensure_ascii=False, indent=2))
        return overall

    print(style(f"=== Agent Hub Doctor: {hub_dir} ===", "bold"))
    for item in checks:
        color = "green" if item["status"] == "OK" else ("yellow" if item["status"] == "WARN" else "red")
        print(f"{style('[' + item['status'] + ']', color)} {item['name']}: {item['detail']}")
    print_integrity_report(snap, strict=False)
    return overall


def cmd_status(args: argparse.Namespace) -> int:
    hub_dir = resolve_hub_dir(args.hub)
    snap = load_hub_snapshot(hub_dir)
    if snap.errors and not snap.modules:
        if args.json:
            print(json.dumps(snap.to_dict(), ensure_ascii=False, indent=2))
        else:
            for e in snap.errors:
                print(f"{style('[ERROR]', 'red')} {e}", file=sys.stderr)
        return 2

    focus = args.module
    inbox = [c for c in snap.open_crs if not focus or c.to_module == focus]
    outbox = [c for c in snap.open_crs if focus and c.from_module == focus]

    if args.json:
        payload = snap.to_dict()
        payload["focus_module"] = focus
        payload["inbox_crs"] = [asdict(c) for c in inbox]
        payload["outbox_crs"] = [asdict(c) for c in outbox]
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    print(style(f"=== {snap.project} Status Brief ===", "bold"))
    if focus:
        print(f"Focus module: {style(focus, 'cyan')}")
    print("\nModules:")
    for mod_name, msnap in sorted(snap.modules.items()):
        if msnap.drifts:
            sync = style(
                f"NEEDS_SYNC({','.join(f'{d.contract_id}:{d.adapted_version}->{d.current_version}' for d in msnap.drifts)})",
                "yellow",
            )
        else:
            sync = style("OK", "green")
        print(f"  - {mod_name:12s} [{msnap.status:15s}] {msnap.branch}@{msnap.head_sha} | {sync}")

    print(f"\nInbox CRs ({len(inbox)}):")
    for c in inbox:
        pr_col = "red" if c.priority == "P0" else ("yellow" if c.priority == "P1" else "cyan")
        print(f"  - {c.id} [{style(c.priority, pr_col)}/{c.status}] {c.from_module}->{c.to_module}: {c.title}")
    if focus:
        print(f"\nOutbox CRs ({len(outbox)}):")
        for c in outbox:
            print(f"  - {c.id} [{c.priority}/{c.status}] ->{c.to_module}: {c.title}")
    if snap.cleanup_due_shims:
        print("\nShims Ready for Cleanup:")
        for s in snap.cleanup_due_shims:
            print(f"  - {style('[CLEANUP_DUE]', 'yellow')} {s.module}: {s.shim_path} ({s.cr_id} RESOLVED)")
    return 0


def cmd_cr_new(args: argparse.Namespace) -> int:
    hub_dir = resolve_hub_dir(args.hub)
    ownership = load_yaml_file(hub_dir / "OWNERSHIP.yaml")
    modules = ownership.get("modules", {})
    if args.from_module not in modules or args.to_module not in modules:
        print(f"[ERROR] Invalid module name. Known: {', '.join(sorted(modules.keys()))}", file=sys.stderr)
        return 2
    if args.priority not in VALID_PRIORITIES:
        print(f"[ERROR] Invalid priority '{args.priority}'", file=sys.stderr)
        return 2

    rfc_dir = hub_dir / "rfc"
    rfc_dir.mkdir(parents=True, exist_ok=True)
    cr_id = args.id or _next_cr_id(rfc_dir, args.from_module)
    if _find_cr_file(rfc_dir, cr_id) is not None:
        print(f"[ERROR] CR id '{cr_id}' already exists.", file=sys.stderr)
        return 1

    today = date.today().isoformat()
    target_files = [x.strip() for x in (args.files or "").split(",") if x.strip()]
    fm = {
        "id": cr_id,
        "title": args.title,
        "status": "OPEN",
        "priority": args.priority,
        "from_module": args.from_module,
        "to_module": args.to_module,
        "target_files": target_files,
        "related_contract": args.contract or "",
        "created_at": today,
        "updated_at": today,
        "resolution_commit": "",
    }
    body = (
        f"# {cr_id} | {args.title}\n\n"
        "## 1. Context & Evidence\n"
        f"- From: `{args.from_module}` -> To: `{args.to_module}`\n"
        "- Add exact file paths, line numbers, and reproduction logs.\n\n"
        "## 2. Impact & Risk\n"
        f"- Priority: `{args.priority}`\n\n"
        "## 3. Minimal Proposed Diff\n"
        "```diff\n"
        "# Paste minimal suggested diff here (no unrelated refactors)\n"
        "```\n\n"
        "## 4. Acceptance Criteria & Tests\n"
        "- [ ] Target module tests and `check_hub_integrity.py` pass.\n\n"
        "## 5. Alternatives Considered\n"
        "- None\n\n"
        "## 6. Resolution Log\n"
    )
    out_file = rfc_dir / f"{cr_id}-{_slugify(args.title)}.md"
    write_frontmatter(out_file, fm, body)

    board_path = hub_dir / str(modules[args.from_module].get("board_file", f"board/{args.from_module}.yaml"))
    if board_path.is_file():
        board = load_yaml_file(board_path)
        related = list(board.get("related_crs", []))
        if cr_id not in related:
            related.append(cr_id)
            board["related_crs"] = related
            board["updated_at"] = today
            save_yaml_file(board_path, board)

    digest_path = generate_digest(hub_dir)
    print(f"[OK] Generated {digest_path}")
    print(f"[OK] Created {out_file} ({cr_id})")
    return 0


def cmd_cr_list(args: argparse.Namespace) -> int:
    snap = load_hub_snapshot(resolve_hub_dir(args.hub))
    items = snap.crs
    if args.open:
        items = [c for c in items if c.status not in {"RESOLVED", "REJECTED"}]
    if args.to_module:
        items = [c for c in items if c.to_module == args.to_module]
    if args.from_module:
        items = [c for c in items if c.from_module == args.from_module]
    if args.json:
        print(json.dumps([asdict(c) for c in items], ensure_ascii=False, indent=2))
        return 0
    for c in items:
        print(f"{c.id} [{c.priority}/{c.status}] {c.from_module}->{c.to_module}: {c.title}")
    return 0


def cmd_cr_transition(args: argparse.Namespace) -> int:
    hub_dir = resolve_hub_dir(args.hub)
    target_status = args.status.upper()
    if target_status not in VALID_CR_STATUS:
        print(f"[ERROR] Invalid status '{target_status}'. Valid: {sorted(VALID_CR_STATUS)}", file=sys.stderr)
        return 2
    cr_file = _find_cr_file(hub_dir / "rfc", args.id)
    if cr_file is None:
        print(f"[ERROR] CR '{args.id}' not found under {hub_dir / 'rfc'}", file=sys.stderr)
        return 1
    fm, body = load_frontmatter(cr_file)
    cur_status = str(fm.get("status", ""))
    if target_status != cur_status:
        allowed = CR_ALLOWED_TRANSITIONS.get(cur_status, set())
        if target_status not in allowed:
            print(
                f"[ERROR] Illegal transition for {args.id}: {cur_status} -> {target_status} "
                f"(allowed: {sorted(allowed)})",
                file=sys.stderr,
            )
            return 1
    if target_status == "RESOLVED" and not (args.commit or str(fm.get("resolution_commit", "")).strip()):
        print("[ERROR] Transitioning to RESOLVED requires --commit <sha>.", file=sys.stderr)
        return 2

    today = date.today().isoformat()
    fm["status"] = target_status
    fm["updated_at"] = today
    if args.commit:
        fm["resolution_commit"] = args.commit
    note = f"- `{today}` status changed to `{target_status}`"
    if args.commit:
        note += f" (commit: `{args.commit}`)"
    if args.note:
        note += f": {args.note}"
    body = body.rstrip() + "\n" + note + "\n"
    write_frontmatter(cr_file, fm, body)
    generate_digest(hub_dir)
    print(f"[OK] {args.id}: {cur_status} -> {target_status}")
    return 0


def cmd_contract_bump(args: argparse.Namespace) -> int:
    hub_dir = resolve_hub_dir(args.hub)
    reg_path = hub_dir / "contracts" / "REGISTRY.yaml"
    try:
        reg = load_yaml_file(reg_path)
    except HubParseError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2
    contracts = reg.get("contracts", {})
    if not isinstance(contracts, dict) or args.id not in contracts:
        print(f"[ERROR] Unknown contract '{args.id}'.", file=sys.stderr)
        return 2
    new_ver = args.version.strip()
    p_new = parse_semver(new_ver)
    if p_new is None:
        print(f"[ERROR] Invalid SemVer '{new_ver}'. Expected X.Y.Z.", file=sys.stderr)
        return 2
    old_ver = str(contracts[args.id].get("current_version", "0.0.0"))
    p_old = parse_semver(old_ver)
    if p_old is not None and (p_new < p_old or (p_new == p_old and not args.allow_same)):
        print(f"[ERROR] New version '{new_ver}' must be greater than current '{old_ver}'.", file=sys.stderr)
        return 1

    contracts[args.id]["current_version"] = new_ver
    contracts[args.id]["updated_at"] = date.today().isoformat()
    reg["contracts"] = contracts
    save_yaml_file(reg_path, reg)
    generate_digest(hub_dir)
    snap = load_hub_snapshot(hub_dir)
    affected = [d.module for d in snap.drifts if d.contract_id == args.id]
    print(f"[OK] Bumped contract '{args.id}': {old_ver} -> {new_ver}")
    if affected:
        print(f"[NEEDS_SYNC] Downstream modules requiring adaptation: {', '.join(sorted(affected))}")
    return 0


def cmd_adr_new(args: argparse.Namespace) -> int:
    hub_dir = resolve_hub_dir(args.hub)
    status = args.status.upper()
    if status not in VALID_ADR_STATUS:
        print(f"[ERROR] Invalid ADR status '{status}'. Valid: {sorted(VALID_ADR_STATUS)}", file=sys.stderr)
        return 2
    adr_dir = hub_dir / "decisions"
    adr_dir.mkdir(parents=True, exist_ok=True)
    adr_id = args.id or _next_adr_id(adr_dir)
    today = date.today().isoformat()
    owners = [x.strip() for x in (args.owners or "@architect").split(",") if x.strip()]
    mods = [x.strip() for x in (args.modules or "").split(",") if x.strip()]
    fm = {
        "id": adr_id,
        "title": args.title,
        "status": status,
        "owners": owners,
        "affected_modules": mods,
        "supersedes": args.supersedes or "",
        "created_at": today,
        "updated_at": today,
    }
    body = (
        f"# {adr_id} | {args.title}\n\n"
        "## 1. Context\n- Describe the decision problem.\n\n"
        "## 2. Options Considered\n| Option | Pros | Cons |\n|---|---|---|\n| A | | |\n| B | | |\n\n"
        "## 3. Decision\n- Chosen option:\n- Non-negotiable invariants:\n\n"
        "## 4. Consequences\n- Related contract updates:\n- Follow-up CRs:\n"
    )
    out_file = adr_dir / f"{adr_id}-{_slugify(args.title)}.md"
    write_frontmatter(out_file, fm, body)
    generate_digest(hub_dir)
    print(f"[OK] Created {out_file} ({adr_id})")
    return 0


def cmd_board_sync(args: argparse.Namespace) -> int:
    hub_dir = resolve_hub_dir(args.hub)
    repo_dir = Path(args.repo).resolve()
    ownership = load_yaml_file(hub_dir / "OWNERSHIP.yaml")
    modules = ownership.get("modules", {})
    if args.module not in modules:
        print(f"[ERROR] Unknown module '{args.module}'.", file=sys.stderr)
        return 2

    board_path = hub_dir / str(modules[args.module].get("board_file", f"board/{args.module}.yaml"))
    board = load_yaml_file(board_path) if board_path.is_file() else {"module": args.module}
    if (repo_dir / ".git").is_dir():
        branch = _git_output(repo_dir, ["branch", "--show-current"])
        sha = _git_output(repo_dir, ["rev-parse", "--short=8", "HEAD"])
        if branch:
            board["branch"] = branch
        if sha:
            board["head_sha"] = sha
    if args.status:
        st = args.status.upper()
        if st not in VALID_BOARD_STATUS:
            print(f"[ERROR] Invalid board status '{st}'.", file=sys.stderr)
            return 2
        board["status"] = st
    if args.summary:
        board["summary"] = args.summary
    if args.contract:
        consumed = dict(board.get("consumed_contracts", {})) if isinstance(board.get("consumed_contracts"), dict) else {}
        for item in args.contract:
            if "=" not in item:
                print(f"[ERROR] --contract expects <id>=<semver>, got '{item}'", file=sys.stderr)
                return 2
            cid, ver = item.split("=", 1)
            if parse_semver(ver) is None:
                print(f"[ERROR] Invalid SemVer '{ver}' for contract '{cid}'", file=sys.stderr)
                return 2
            consumed[cid.strip()] = ver.strip()
        board["consumed_contracts"] = consumed
    if args.clear_blockers:
        board["blockers"] = []
    if args.add_blocker:
        blockers = list(board.get("blockers", []))
        for b in args.add_blocker:
            if b not in blockers:
                blockers.append(b)
        board["blockers"] = blockers
    shims = dict(board.get("temporary_shims", {})) if isinstance(board.get("temporary_shims"), dict) else {}
    if args.add_shim:
        for item in args.add_shim:
            if "=" not in item:
                print(f"[ERROR] --add-shim expects <CR-ID>=<path>, got '{item}'", file=sys.stderr)
                return 2
            cid, spath = item.split("=", 1)
            shims[cid.strip()] = spath.strip()
    if args.remove_shim:
        for cid in args.remove_shim:
            shims.pop(cid.strip(), None)
    board["temporary_shims"] = shims
    board["updated_at"] = date.today().isoformat()
    save_yaml_file(board_path, board)
    generate_digest(hub_dir)
    print(f"[OK] Synced {board_path}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    hub_dir = resolve_hub_dir(args.hub)
    rc1 = 0
    own_res = None
    if args.git_base or args.files or args.working_tree or args.staged:
        rc1, own_res = run_ownership_check(
            hub_dir,
            args.module,
            files=args.files,
            git_base=args.git_base,
            working_tree=args.working_tree,
            staged=args.staged,
            repo_dir=Path(args.repo),
            strict_contracts=args.strict_contracts,
            strict_governance=args.strict_governance,
        )
    rc2, snap = run_integrity_check(hub_dir, strict=args.strict)
    overall = 1 if (rc1 != 0 or rc2 != 0) else 0
    if args.json:
        print(
            json.dumps(
                {"status": "PASS" if overall == 0 else "FAIL", "ownership": own_res, "integrity": snap.to_dict()},
                ensure_ascii=False,
                indent=2,
            )
        )
        return overall
    if own_res is not None:
        print_ownership_report(own_res)
    print_integrity_report(snap, strict=args.strict)
    return overall


def main() -> int:
    # Forward `hub.py init ...` verbatim so flags like --interactive / --target work without `--`
    if len(sys.argv) >= 2 and sys.argv[1] == "init":
        return subprocess.run([sys.executable, str(SCRIPT_DIR / "init_hub.py")] + sys.argv[2:]).returncode

    parser = argparse.ArgumentParser(prog="hub.py", description="Unified Agent Hub CLI.")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("version", help="Print Agent Hub version")

    p_init = sub.add_parser("init", help="Bootstrap agent_hub/ in a repo (forwards args to init_hub.py)")
    p_init.add_argument("init_args", nargs=argparse.REMAINDER)

    p_doc = sub.add_parser("doctor", help="Check local Agent Hub setup and integrity")
    p_doc.add_argument("--hub", help="Auto-discovered if omitted")
    p_doc.add_argument("--repo", default=".")
    p_doc.add_argument("--json", action="store_true")

    p_st = sub.add_parser("status", help="Show one-screen standup status brief")
    p_st.add_argument("--hub", help="Auto-discovered if omitted")
    p_st.add_argument("--module")
    p_st.add_argument("--json", action="store_true")

    p_cr = sub.add_parser("cr", help="Manage cross-module Change Requests")
    cr_sub = p_cr.add_subparsers(dest="cr_cmd", required=True)

    p_cr_new = cr_sub.add_parser("new", help="Create a new collision-free CR")
    p_cr_new.add_argument("--hub", help="Auto-discovered if omitted")
    p_cr_new.add_argument("--from", dest="from_module", required=True)
    p_cr_new.add_argument("--to", dest="to_module", required=True)
    p_cr_new.add_argument("--priority", default="P1")
    p_cr_new.add_argument("--title", required=True)
    p_cr_new.add_argument("--files")
    p_cr_new.add_argument("--contract")
    p_cr_new.add_argument("--id")

    p_cr_ls = cr_sub.add_parser("list", help="List CRs")
    p_cr_ls.add_argument("--hub", help="Auto-discovered if omitted")
    p_cr_ls.add_argument("--to", dest="to_module")
    p_cr_ls.add_argument("--from", dest="from_module")
    p_cr_ls.add_argument("--open", action="store_true")
    p_cr_ls.add_argument("--json", action="store_true")

    p_cr_tr = cr_sub.add_parser("transition", help="Transition a CR status following the state machine")
    p_cr_tr.add_argument("--hub", help="Auto-discovered if omitted")
    p_cr_tr.add_argument("--id", required=True)
    p_cr_tr.add_argument("--status", required=True)
    p_cr_tr.add_argument("--commit")
    p_cr_tr.add_argument("--note")

    p_contract = sub.add_parser("contract", help="Manage shared contracts")
    ct_sub = p_contract.add_subparsers(dest="contract_cmd", required=True)
    p_cb = ct_sub.add_parser("bump", help="Bump contract SemVer and broadcast NEEDS_SYNC")
    p_cb.add_argument("--hub", help="Auto-discovered if omitted")
    p_cb.add_argument("--id", required=True)
    p_cb.add_argument("--version", required=True)
    p_cb.add_argument("--allow-same", action="store_true")

    p_adr = sub.add_parser("adr", help="Manage Architecture Decision Records")
    adr_sub = p_adr.add_subparsers(dest="adr_cmd", required=True)
    p_an = adr_sub.add_parser("new", help="Create a new numbered ADR")
    p_an.add_argument("--hub", help="Auto-discovered if omitted")
    p_an.add_argument("--title", required=True)
    p_an.add_argument("--modules")
    p_an.add_argument("--owners")
    p_an.add_argument("--status", default="PROPOSED")
    p_an.add_argument("--supersedes")
    p_an.add_argument("--id")

    p_board = sub.add_parser("board", help="Manage module board cards")
    b_sub = p_board.add_subparsers(dest="board_cmd", required=True)
    p_bsync = b_sub.add_parser("sync", help="Update board/<module>.yaml from git and flags")
    p_bsync.add_argument("--hub", help="Auto-discovered if omitted")
    p_bsync.add_argument("--module", required=True)
    p_bsync.add_argument("--repo", default=".")
    p_bsync.add_argument("--status")
    p_bsync.add_argument("--summary")
    p_bsync.add_argument("--contract", action="append")
    p_bsync.add_argument("--add-blocker", action="append")
    p_bsync.add_argument("--clear-blockers", action="store_true")
    p_bsync.add_argument("--add-shim", action="append")
    p_bsync.add_argument("--remove-shim", action="append")

    p_chk = sub.add_parser("check", help="Run ownership + integrity checks")
    p_chk.add_argument("--hub", help="Auto-discovered if omitted")
    p_chk.add_argument("--module")
    p_chk.add_argument("--repo", default=".")
    p_chk.add_argument("--git-base")
    p_chk.add_argument("--files")
    p_chk.add_argument("--working-tree", action="store_true")
    p_chk.add_argument("--staged", action="store_true")
    p_chk.add_argument("--strict", action="store_true")
    p_chk.add_argument("--strict-contracts", action="store_true")
    p_chk.add_argument("--strict-governance", action="store_true")
    p_chk.add_argument("--json", action="store_true")

    p_dig = sub.add_parser("digest", help="Generate deterministic DIGEST.md")
    p_dig.add_argument("--hub", help="Auto-discovered if omitted")
    p_dig.add_argument("--out")
    p_dig.add_argument("--lang", choices=["en", "zh"])
    p_dig.add_argument("--with-timestamp", action="store_true")

    p_dash = sub.add_parser("dashboard", help="Generate interactive offline HTML dashboard")
    p_dash.add_argument("--hub", help="Auto-discovered if omitted")
    p_dash.add_argument("--out")
    p_dash.add_argument("--lang", choices=["en", "zh"])
    p_dash.add_argument("--open", action="store_true", help="Auto-open dashboard in browser (WSL/Windows/macOS/Linux)")

    p_demo = sub.add_parser("demo", help="Run a 30-second real Git live workflow demo")
    p_demo.add_argument("--keep", action="store_true", help="Keep temporary demo workspace")
    p_demo.add_argument("--open", action="store_true", help="Keep demo workspace and auto-open DASHBOARD.html")

    args = parser.parse_args()
    if args.command == "version":
        print(f"Agent Hub {HUB_VERSION}")
        return 0
    if args.command == "init":
        return subprocess.run([sys.executable, str(SCRIPT_DIR / "init_hub.py")] + args.init_args).returncode
    if args.command == "doctor":
        return cmd_doctor(args)
    if args.command == "status":
        return cmd_status(args)
    if args.command == "cr":
        if args.cr_cmd == "new":
            return cmd_cr_new(args)
        if args.cr_cmd == "list":
            return cmd_cr_list(args)
        return cmd_cr_transition(args)
    if args.command == "contract":
        return cmd_contract_bump(args)
    if args.command == "adr":
        return cmd_adr_new(args)
    if args.command == "board":
        return cmd_board_sync(args)
    if args.command == "check":
        return cmd_check(args)
    if args.command == "digest":
        try:
            out_path = generate_digest(resolve_hub_dir(args.hub), Path(args.out) if args.out else None, args.with_timestamp, args.lang)
            print(f"[OK] Generated {out_path}")
            return 0
        except RuntimeError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 2
    if args.command == "dashboard":
        try:
            out_path = generate_dashboard(resolve_hub_dir(args.hub), Path(args.out) if args.out else None, args.lang)
            print(f"[OK] Generated dashboard {out_path}")
            win_path = to_windows_path(out_path)
            if win_path and win_path != str(out_path):
                print(f"[TIP] Windows path: {win_path}")
            if args.open:
                ok, msg = open_in_browser(out_path)
                print(f"[{'OK' if ok else 'INFO'}] {msg}")
            return 0
        except RuntimeError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 2
    if args.command == "demo":
        dargs = []
        if args.keep:
            dargs.append("--keep")
        if args.open:
            dargs.append("--open")
        return subprocess.run([sys.executable, str(SCRIPT_DIR / "run_demo.py")] + dargs).returncode
    return 2


if __name__ == "__main__":
    sys.exit(main())
