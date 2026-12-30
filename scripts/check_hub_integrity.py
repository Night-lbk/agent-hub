#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Validate agent_hub integrity using the shared _hub_model snapshot loader."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from _hub_model import HubSnapshot, load_hub_snapshot  # noqa: E402


def run_integrity_check(hub_dir: Path, strict: bool = False) -> Tuple[int, HubSnapshot]:
    snap = load_hub_snapshot(hub_dir)
    if snap.errors:
        return 1, snap
    if strict and snap.warnings:
        return 1, snap
    return 0, snap


def print_integrity_report(snap: HubSnapshot, strict: bool = False) -> None:
    print(f"=== Agent Hub Integrity Check: {Path(snap.hub_dir).name} ===")
    print(
        f"Modules: {len(snap.modules)} | Contracts: {len(snap.contracts)} | CRs: {len(snap.crs)} "
        f"| Errors: {len(snap.errors)} | Warnings: {len(snap.warnings)}"
    )
    if snap.drifts:
        print("\nContract Drift (NEEDS_SYNC):")
        for d in snap.drifts:
            print(f"  - {d.module}: {d.contract_id} ({d.adapted_version} -> {d.current_version})")
    if snap.cleanup_due_shims:
        print("\nTemporary Shims Ready for Cleanup (CLEANUP_DUE):")
        for s in snap.cleanup_due_shims:
            print(f"  - {s.module}: {s.shim_path} (linked {s.cr_id} is RESOLVED)")
    if snap.active_high_crs:
        print("\nActive High-Priority CRs (P0/P1):")
        for cr in snap.active_high_crs:
            print(f"  - {cr.id} [{cr.priority}/{cr.status}] {cr.from_module} -> {cr.to_module}: {cr.title}")
    if snap.warnings:
        print("\nWarnings:")
        for w in snap.warnings:
            print(f"  [WARN] {w}")
    if snap.errors:
        print("\nErrors:")
        for e in snap.errors:
            print(f"  [ERROR] {e}")
        return
    if strict and snap.warnings:
        print("\n[FAIL] --strict mode treats warnings as errors.")
        return
    print("\n[PASS] Hub integrity verified.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate agent_hub integrity and contract sync status.")
    parser.add_argument("--hub", required=True, help="Path to agent_hub directory")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as errors")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args()

    rc, snap = run_integrity_check(Path(args.hub), strict=args.strict)
    if args.json:
        payload = snap.to_dict()
        payload["status"] = "PASS" if rc == 0 else "FAIL"
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print_integrity_report(snap, strict=args.strict)
    return rc


if __name__ == "__main__":
    sys.exit(main())
