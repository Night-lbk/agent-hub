#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-MITNC-1.0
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

from _hub_model import resolve_hub_dir, style  # noqa: E402
from _hub_parser import HubParseError, load_yaml_file, matches_any  # noqa: E402


def _normalize(path_str: str) -> str:
    s = path_str.replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    return s


_IGNORED_NOISE_PATTERNS = ["__pycache__/**", "**/__pycache__/**", "*.pyc", "*.pyo"]


def _resolve_auto_git_base(repo: Path, ownership: dict) -> str:
    default_base = str(ownership.get("default_base_branch", "")).strip()
    candidates: List[str] = []
    if default_base:
        candidates.extend([f"origin/{default_base}", default_base])
    candidates.extend(["origin/main", "main", "origin/master", "master"])
    for cand in candidates:
        proc = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--verify", cand],
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0:
            return cand
    return default_base or "main"


def _detect_git_module(repo: Path) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), "config", "--get", "agent.module"],
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip() if proc.returncode == 0 else ""


def _parse_name_status_nul(data: bytes) -> List[Tuple[str, str]]:
    """Parse `git diff --name-status -z` safely (handles spaces, quotes, UTF-8)."""
    tokens = data.decode("utf-8", errors="surrogateescape").split("\0")
    entries: List[Tuple[str, str]] = []
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        if not tok:
            idx += 1
            continue
        code = tok[0]
        if code in {"R", "C"} and idx + 2 < len(tokens):
            old_path = _normalize(tokens[idx + 1])
            new_path = _normalize(tokens[idx + 2])
            if code == "R":
                entries.append(("D", old_path))
            entries.append(("A", new_path))
            idx += 3
        elif idx + 1 < len(tokens):
            entries.append((code, _normalize(tokens[idx + 1])))
            idx += 2
        else:
            break
    return entries


def _git_changed_entries(repo: Path, base_ref: str) -> List[Tuple[str, str]]:
    proc = subprocess.run(
        ["git", "-C", str(repo), "diff", "--name-status", "-z", f"{base_ref}...HEAD"],
        capture_output=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git diff failed ({proc.returncode}): {proc.stderr.decode('utf-8', 'replace').strip()}")
    return _parse_name_status_nul(proc.stdout)


def _git_staged_entries(repo: Path) -> List[Tuple[str, str]]:
    proc = subprocess.run(
        ["git", "-C", str(repo), "diff", "--cached", "--name-status", "-z"],
        capture_output=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git diff --cached failed ({proc.returncode}): {proc.stderr.decode('utf-8', 'replace').strip()}")
    return _parse_name_status_nul(proc.stdout)


def _git_working_tree_entries(repo: Path) -> List[Tuple[str, str]]:
    proc = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain", "-z", "-uall"],
        capture_output=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git status failed ({proc.returncode}): {proc.stderr.decode('utf-8', 'replace').strip()}")
    tokens = proc.stdout.decode("utf-8", errors="surrogateescape").split("\0")
    entries: List[Tuple[str, str]] = []
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        if len(tok) < 4:
            idx += 1
            continue
        xy = tok[:2]
        path_part = _normalize(tok[3:])
        if ("R" in xy or "C" in xy) and idx + 1 < len(tokens):
            old_part = _normalize(tokens[idx + 1])
            if "R" in xy:
                entries.append(("D", old_part))
            entries.append(("A", path_part))
            idx += 2
        else:
            if xy == "??":
                entries.append(("A", path_part))
            elif "D" in xy:
                entries.append(("D", path_part))
            else:
                entries.append(("M", path_part))
            idx += 1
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


def _all_contract_consumers(registry_path: Path) -> List[str]:
    if not registry_path.is_file():
        return []
    reg = load_yaml_file(registry_path)
    affected: Set[str] = set()
    contracts = reg.get("contracts", {})
    if isinstance(contracts, dict):
        for cfg in contracts.values():
            if isinstance(cfg, dict):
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
            resolved_base = _resolve_auto_git_base(repo_path, ownership) if git_base == "auto" else git_base
            entries = _git_changed_entries(repo_path, resolved_base)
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
    registry_rel = _normalize(f"{hub_root}/contracts/REGISTRY.yaml")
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
    touched_own = False
    other_modules_mixed: Set[str] = set()
    changed_paths = {fpath for _, fpath in entries}
    registry_updated = registry_rel in changed_paths

    filtered_entries = [(st, fp) for st, fp in entries if not matches_any(fp, _IGNORED_NOISE_PATTERNS)]

    for status, fpath in filtered_entries:
        if status == "D" and matches_any(fpath, [cr_glob]):
            violations.append({"file": fpath, "reason": "deleting CR files is forbidden (use status: REJECTED/DEFERRED)"})
            continue
        if matches_any(fpath, governance_paths):
            governance_hits.append(fpath)
            continue
        if matches_any(fpath, write_paths):
            touched_own = True
            continue
        if fpath in {board_rel, digest_rel, dashboard_rel}:
            continue
        if matches_any(fpath, [rfc_glob]) or matches_any(fpath, shared_paths):
            continue
        if fpath == registry_rel or matches_any(fpath, contract_paths):
            consumers = (
                _all_contract_consumers(registry_path)
                if fpath == registry_rel
                else _find_contract_consumers(fpath, registry_path)
            )
            contract_hits.append({"file": fpath, "consumers": consumers})
            continue
        owners = _find_owning_modules(fpath, modules)
        for o in owners:
            if o != resolved_mod:
                other_modules_mixed.add(o)
        owner_txt = ", ".join(owners) if owners else "unassigned/protected"
        violations.append({"file": fpath, "reason": f"owned by: {owner_txt}"})

    contract_bump_missing = bool(contract_hits) and not registry_updated
    scope_split_suggested = sorted(other_modules_mixed) if (touched_own and other_modules_mixed) else []

    uncommitted_wt_count = 0
    if git_base is not None and len(filtered_entries) == 0:
        try:
            wt_raw = _git_working_tree_entries(repo_path)
            wt_filtered = [(st, fp) for st, fp in wt_raw if not matches_any(fp, _IGNORED_NOISE_PATTERNS)]
            uncommitted_wt_count = len(wt_filtered)
        except RuntimeError:
            uncommitted_wt_count = 0

    failed = (
        bool(violations)
        or (strict_contracts and (bool(contract_hits) or contract_bump_missing))
        or (strict_governance and bool(governance_hits))
    )
    result = {
        "module": resolved_mod,
        "hub_root": hub_root,
        "entries_count": len(filtered_entries),
        "uncommitted_working_tree_count": uncommitted_wt_count,
        "status": "FAIL" if failed else "PASS",
        "violations": violations,
        "contract_hits": contract_hits,
        "contract_bump_missing": contract_bump_missing,
        "scope_split_suggested": scope_split_suggested,
        "governance_hits": governance_hits,
        "strict_contracts": strict_contracts,
        "strict_governance": strict_governance,
    }
    return (1 if failed else 0), result


def print_ownership_report(result: dict) -> None:
    if result.get("status") == "ERROR":
        print(f"{style('[ERROR]', 'red')} {result.get('error')}", file=sys.stderr)
        return
    mod = result["module"]
    print(style(f"=== Ownership Check: module='{mod}' ({result['entries_count']} entries) ===", "bold"))
    if result["governance_hits"]:
        print(style("[GOVERNANCE_APPROVAL_REQUIRED]", "yellow") + " Modified governance files:")
        for fpath in result["governance_hits"]:
            print(f"  - {fpath}")
        print("  Action: obtain Human Architect approval before merging governance changes.")
    if result["contract_hits"]:
        print(style("[CONTRACT_APPROVAL_REQUIRED]", "yellow") + " Modified contract files:")
        for hit in result["contract_hits"]:
            cons = ", ".join(hit["consumers"]) if hit["consumers"] else "(check REGISTRY.yaml)"
            print(f"  - {hit['file']}  | affected consumers: {cons}")
        print("  Action: bump contracts/REGISTRY.yaml SemVer and obtain Contract Architect + Consumer approval.")
    if result.get("contract_bump_missing"):
        print(
            style("[CONTRACT_BUMP_MISSING]", "yellow")
            + f" Contract files changed without updating '{result['hub_root']}/contracts/REGISTRY.yaml'."
        )
        print("  Action: run 'hub.py contract bump --id <contract> --version <new_semver>' to broadcast NEEDS_SYNC.")
    if result.get("scope_split_suggested"):
        others = ", ".join(result["scope_split_suggested"])
        print(
            style("[SCOPE_SPLIT_SUGGESTED]", "yellow")
            + f" Diff mixes '{mod}' with '{others}'; split unrelated module fixes into a dedicated branch/PR."
        )
    if result["violations"]:
        print(style("[VIOLATION]", "red") + " Out-of-boundary modifications detected:")
        for v in result["violations"]:
            print(f"  - {v['file']}  | {v['reason']}")
        print(
            f"  Action: revert these edits and run 'hub.py cr new --hub {result['hub_root']} --from {mod} "
            "--to <owner> ...' instead of modifying another module's code directly."
        )
        return
    if result["strict_contracts"] and result["contract_hits"]:
        print(style("[FAIL]", "red") + " --strict-contracts enabled and contract files were modified.")
        return
    if result["strict_governance"] and result["governance_hits"]:
        print(style("[FAIL]", "red") + " --strict-governance enabled and governance files were modified.")
        return
    wt_cnt = result.get("uncommitted_working_tree_count", 0)
    if wt_cnt > 0:
        print(
            style("[UNCOMMITTED_CHANGES_NOT_CHECKED]", "yellow")
            + f" Working tree has {wt_cnt} uncommitted file(s) not covered by --git-base."
        )
        print(
            f"  Action: run 'hub.py check --module {mod} --working-tree' before committing, "
            "or commit first and re-run --git-base."
        )
    print(style("[PASS]", "green") + " No out-of-boundary edits found.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify module write ownership for changed files.")
    parser.add_argument("--hub", help="Path to agent_hub directory (auto-discovered if omitted)")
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
        resolve_hub_dir(args.hub),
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
