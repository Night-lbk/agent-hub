#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Check whether changed files stay within the declaring module's ownership boundaries."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from _hub_parser import HubParseError, load_yaml_file, matches_any  # noqa: E402


def _normalize(path_str: str) -> str:
    return path_str.strip().replace("\\", "/").lstrip("./")


def _detect_git_module(repo: Path) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), "config", "--get", "agent.module"],
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip() if proc.returncode == 0 else ""


def _parse_name_status(stdout: str) -> List[Tuple[str, str]]:
    entries: List[Tuple[str, str]] = []
    for line in stdout.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        status = parts[0].strip()
        if status.startswith("R") and len(parts) >= 3:
            entries.append(("D", _normalize(parts[1])))
            entries.append(("A", _normalize(parts[2])))
        elif len(parts) >= 2:
            entries.append((status[0], _normalize(parts[1])))
    return entries


def _git_changed_entries(repo: Path, base_ref: str) -> List[Tuple[str, str]]:
    proc = subprocess.run(
        ["git", "-C", str(repo), "diff", "--name-status", f"{base_ref}...HEAD"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git diff failed ({proc.returncode}): {proc.stderr.strip()}")
    return _parse_name_status(proc.stdout)


def _git_staged_entries(repo: Path) -> List[Tuple[str, str]]:
    proc = subprocess.run(
        ["git", "-C", str(repo), "diff", "--cached", "--name-status"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git diff --cached failed ({proc.returncode}): {proc.stderr.strip()}")
    return _parse_name_status(proc.stdout)


def _git_working_tree_entries(repo: Path) -> List[Tuple[str, str]]:
    proc = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain", "-uall"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git status failed ({proc.returncode}): {proc.stderr.strip()}")
    entries: List[Tuple[str, str]] = []
    for line in proc.stdout.splitlines():
        if len(line) < 4:
            continue
        xy = line[:2]
        path_part = line[3:].strip()
        if " -> " in path_part:
            old_p, new_p = path_part.split(" -> ", 1)
            entries.append(("D", _normalize(old_p)))
            entries.append(("A", _normalize(new_p)))
        elif xy == "??":
            entries.append(("A", _normalize(path_part)))
        elif "D" in xy:
            entries.append(("D", _normalize(path_part)))
        else:
            entries.append(("M", _normalize(path_part)))
    return entries


def _find_owning_modules(path_str: str, modules: Dict[str, dict]) -> List[str]:
    return [
        mod_name
        for mod_name, cfg in modules.items()
        if matches_any(path_str, list(cfg.get("write_paths", [])))
    ]


def _find_contract_consumers(path_str: str, registry_path: Path) -> List[str]:
    if not registry_path.is_file():
        return []
    reg = load_yaml_file(registry_path)
    affected: Set[str] = set()
    contracts = reg.get("contracts", {})
    if isinstance(contracts, dict):
        for cfg in contracts.values():
            if not isinstance(cfg, dict):
                continue
            files = [str(f) for f in cfg.get("files", [])]
            if matches_any(path_str, files):
                for c in cfg.get("consumers", []):
                    affected.add(str(c))
    return sorted(affected)


def run_ownership_check(
    hub_dir: Path,
    module_name: str | None = None,
    *,
    files: str | None = None,
    git_base: str | None = None,
    working_tree: bool = False,
    staged: bool = False,
    repo_dir: Path | None = None,
    strict_contracts: bool = False,
    strict_governance: bool = False,
) -> Tuple[int, dict]:
    """Execute ownership boundary validation and return (exit_code, result_dict)."""
    repo_path = (repo_dir or Path(".")).resolve()
    resolved_mod = module_name or _detect_git_module(repo_path)
    if not resolved_mod:
        return 2, {
            "status": "ERROR",
            "error": "--module not provided and 'git config agent.module' is unset. Run: git config agent.module <module>",
        }

    resolved_hub = hub_dir.resolve()
    try:
        ownership = load_yaml_file(resolved_hub / "OWNERSHIP.yaml")
    except HubParseError as exc:
        return 2, {"status": "ERROR", "error": f"Failed to parse OWNERSHIP.yaml: {exc}"}

    modules = ownership.get("modules", {})
    if not isinstance(modules, dict) or resolved_mod not in modules:
        known = ", ".join(sorted(modules.keys())) if isinstance(modules, dict) else ""
        return 2, {"status": "ERROR", "error": f"Unknown module '{resolved_mod}'. Known modules: {known}"}

    try:
        if files is not None:
            entries = [("M", _normalize(x)) for x in files.split(",") if x.strip()]
        elif working_tree:
            entries = _git_working_tree_entries(repo_path)
        elif staged:
            entries = _git_staged_entries(repo_path)
        elif git_base is not None:
            entries = _git_changed_entries(repo_path, git_base)
        else:
            return 2, {"status": "ERROR", "error": "Specify one of --files, --git-base, --working-tree, or --staged"}
    except RuntimeError as exc:
        return 2, {"status": "ERROR", "error": str(exc)}

    hub_root = _normalize(str(ownership.get("hub_root", "agent_hub"))).rstrip("/")
    mod_cfg = modules[resolved_mod]
    write_paths = [str(p) for p in mod_cfg.get("write_paths", [])]
    board_rel = _normalize(f"{hub_root}/{mod_cfg.get('board_file', f'board/{resolved_mod}.yaml')}")
    digest_rel = _normalize(f"{hub_root}/board/DIGEST.md")
    dashboard_rel = _normalize(f"{hub_root}/board/DASHBOARD.html")
    shared_paths = [str(p) for p in ownership.get("shared_paths", [])]
    rfc_glob = f"{hub_root}/rfc/**"
    cr_glob = f"{hub_root}/rfc/CR-*.md"
    contract_paths = [str(p) for p in ownership.get("contract_paths", [])]
    governance_paths = [
        f"{hub_root}/OWNERSHIP.yaml",
        f"{hub_root}/AGENTS.md",
        f"{hub_root}/scripts/**",
        "AGENTS.md",
    ]

    violations: List[dict] = []
    contract_hits: List[dict] = []
    governance_hits: List[str] = []
    registry_path = resolved_hub / "contracts" / "REGISTRY.yaml"

    for status, fpath in entries:
        if status == "D" and matches_any(fpath, [cr_glob]):
            violations.append({"file": fpath, "reason": "deleting CR files is forbidden (use status: REJECTED/DEFERRED)"})
            continue
        if matches_any(fpath, governance_paths):
            governance_hits.append(fpath)
            continue
        if matches_any(fpath, write_paths) or fpath in {board_rel, digest_rel, dashboard_rel}:
            continue
        if matches_any(fpath, [rfc_glob]) or matches_any(fpath, shared_paths):
            continue
        if matches_any(fpath, contract_paths):
            consumers = _find_contract_consumers(fpath, registry_path)
            contract_hits.append({"file": fpath, "consumers": consumers})
            continue
        owners = _find_owning_modules(fpath, modules)
        owner_txt = ", ".join(owners) if owners else "unassigned/protected"
        violations.append({"file": fpath, "reason": f"owned by: {owner_txt}"})

    failed = bool(violations) or (strict_contracts and bool(contract_hits)) or (strict_governance and bool(governance_hits))
    result = {
        "module": resolved_mod,
        "hub_root": hub_root,
        "entries_count": len(entries),
        "status": "FAIL" if failed else "PASS",
        "violations": violations,
        "contract_hits": contract_hits,
        "governance_hits": governance_hits,
        "strict_contracts": strict_contracts,
        "strict_governance": strict_governance,
    }
    return (1 if failed else 0), result


def print_ownership_report(result: dict) -> None:
    if result.get("status") == "ERROR":
        print(f"[ERROR] {result.get('error')}", file=sys.stderr)
        return
    mod = result["module"]
    print(f"=== Ownership Check: module='{mod}' ({result['entries_count']} entries) ===")
    if result["governance_hits"]:
        print("[GOVERNANCE_APPROVAL_REQUIRED] Modified governance files:")
        for fpath in result["governance_hits"]:
            print(f"  - {fpath}")
        print("  Action: obtain Human Architect approval before merging governance changes.")
    if result["contract_hits"]:
        print("[CONTRACT_APPROVAL_REQUIRED] Modified contract files:")
        for hit in result["contract_hits"]:
            cons = ", ".join(hit["consumers"]) if hit["consumers"] else "(check REGISTRY.yaml)"
            print(f"  - {hit['file']}  | affected consumers: {cons}")
        print("  Action: bump contracts/REGISTRY.yaml SemVer and obtain Contract Architect + Consumer approval.")
    if result["violations"]:
        print("[VIOLATION] Out-of-boundary modifications detected:")
        for v in result["violations"]:
            print(f"  - {v['file']}  | {v['reason']}")
        print(
            f"  Action: revert these edits and run 'hub.py cr new --hub {result['hub_root']} --from {mod} "
            "--to <owner> ...' instead of modifying another module's code directly."
        )
        return
    if result["strict_contracts"] and result["contract_hits"]:
        print("[FAIL] --strict-contracts enabled and contract files were modified.")
        return
    if result["strict_governance"] and result["governance_hits"]:
        print("[FAIL] --strict-governance enabled and governance files were modified.")
        return
    print("[PASS] No out-of-boundary edits found.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify module write ownership for changed files.")
    parser.add_argument("--hub", required=True, help="Path to agent_hub directory")
    parser.add_argument("--module", help="Module name declared in OWNERSHIP.yaml (default: git config agent.module)")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--files", help="Comma-separated list of changed repo-relative file paths")
    group.add_argument("--git-base", help="Git base ref to diff against HEAD")
    group.add_argument("--working-tree", action="store_true", help="Inspect uncommitted working-tree & untracked files")
    group.add_argument("--staged", action="store_true", help="Inspect staged files (pre-commit hook)")
    parser.add_argument("--repo", default=".", help="Git repo path")
    parser.add_argument("--strict-contracts", action="store_true")
    parser.add_argument("--strict-governance", action="store_true")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args()

    rc, result = run_ownership_check(
        Path(args.hub),
        args.module,
        files=args.files,
        git_base=args.git_base,
        working_tree=args.working_tree,
        staged=args.staged,
        repo_dir=Path(args.repo),
        strict_contracts=args.strict_contracts,
        strict_governance=args.strict_governance,
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print_ownership_report(result)
    return rc


if __name__ == "__main__":
    sys.exit(main())
