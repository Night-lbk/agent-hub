#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""30-second live end-to-end demo of Agent Hub inside a temporary real Git repo."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from _hub_model import open_in_browser, to_windows_path  # noqa: E402


def _run(cmd: list[str], cwd: Path | None = None, expect_rc: int | None = 0) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True)
    if expect_rc is not None and proc.returncode != expect_rc:
        print(f"[DEMO FAIL] Command failed (rc={proc.returncode}, expected={expect_rc}): {' '.join(cmd)}")
        print(proc.stdout)
        print(proc.stderr)
        sys.exit(1)
    return proc


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a self-contained Agent Hub live workflow demo.")
    parser.add_argument("--keep", action="store_true", help="Keep temporary demo repo so you can inspect DASHBOARD.html")
    parser.add_argument(
        "--open",
        action="store_true",
        help="Keep demo workspace and auto-open DASHBOARD.html in your browser (WSL/Windows/macOS/Linux)",
    )
    args = parser.parse_args()
    keep = args.keep or args.open

    tmp_dir = Path(tempfile.mkdtemp(prefix="agent-hub-demo-"))
    print(f"=== Agent Hub 30-Second Live Demo ===\nWorkspace: {tmp_dir}\n")
    try:
        # 1. Initialize real git repo with two modules
        _run(["git", "init", "-b", "main"], cwd=tmp_dir)
        _run(["git", "config", "user.email", "demo@example.com"], cwd=tmp_dir)
        _run(["git", "config", "user.name", "Demo"], cwd=tmp_dir)
        (tmp_dir / "src" / "transport").mkdir(parents=True)
        (tmp_dir / "src" / "runtime").mkdir(parents=True)
        (tmp_dir / "src" / "transport" / "pool.h").write_text("int pool_init();\n", encoding="utf-8")
        (tmp_dir / "src" / "runtime" / "runtime_abi.h").write_text("constexpr int DEV_MAX = 16;\n", encoding="utf-8")
        _run(["git", "add", "."], cwd=tmp_dir)
        _run(["git", "commit", "-m", "chore: initial baseline"], cwd=tmp_dir)

        # 2. Bootstrap agent_hub with hook + IDE rules + agent.module=transport
        print("[Step 1/6] Bootstrapping agent_hub with IDE rules & pre-push hook...")
        p = _run(
            [
                sys.executable,
                str(SCRIPT_DIR / "init_hub.py"),
                "--target",
                str(tmp_dir),
                "--project",
                "demo-distributed-rpc",
                "--modules",
                "transport,runtime",
                "--install-hook",
                "--install-ide-rules",
                "--module-me",
                "transport",
            ]
        )
        print(p.stdout.strip())
        _run(["git", "add", "."], cwd=tmp_dir)
        _run(["git", "commit", "-m", "chore: add agent_hub"], cwd=tmp_dir)
        hub_py = str(tmp_dir / "agent_hub" / "scripts" / "hub.py")

        # 3. Simulate transport agent accidentally modifying runtime code -> BLOCKED!
        print("\n[Step 2/6] Simulating transport-agent editing runtime's file (must be BLOCKED)...")
        _run(["git", "checkout", "-b", "feat/transport-demo"], cwd=tmp_dir)
        (tmp_dir / "src" / "runtime" / "runtime_abi.h").write_text("constexpr int DEV_MAX = 20;\n", encoding="utf-8")
        _run(["git", "add", "."], cwd=tmp_dir)
        _run(["git", "commit", "-m", "bad: direct edit in runtime"], cwd=tmp_dir)
        blocked = _run(
            [sys.executable, hub_py, "check", "--hub", "agent_hub", "--repo", ".", "--git-base", "main"],
            cwd=tmp_dir,
            expect_rc=1,
        )
        print(blocked.stdout.strip())

        # 4. Revert intrusion, file CR-new, and register temporary shim
        print("\n[Step 3/6] Reverting intrusion, filing CR, and registering temporary shim...")
        _run(["git", "reset", "--hard", "main"], cwd=tmp_dir)
        cr_proc = _run(
            [
                sys.executable,
                hub_py,
                "cr",
                "new",
                "--hub",
                "agent_hub",
                "--from",
                "transport",
                "--to",
                "runtime",
                "--priority",
                "P0",
                "--title",
                "Align DEV_MAX to 20",
                "--files",
                "src/runtime/runtime_abi.h",
                "--id",
                "CR-DEMO-01",
            ],
            cwd=tmp_dir,
        )
        print(cr_proc.stdout.strip())
        _run(
            [
                sys.executable,
                hub_py,
                "board",
                "sync",
                "--hub",
                "agent_hub",
                "--module",
                "transport",
                "--repo",
                ".",
                "--status",
                "ACTIVE",
                "--add-shim",
                "CR-DEMO-01=src/transport/runtime_shim.h",
            ],
            cwd=tmp_dir,
        )

        # 5. Simulate runtime-agent resolving CR -> triggers CLEANUP_DUE!
        print("\n[Step 4/6] runtime-agent resolves CR-DEMO-01 -> triggers CLEANUP_DUE reminder...")
        _run(
            [
                sys.executable,
                hub_py,
                "cr",
                "transition",
                "--hub",
                "agent_hub",
                "--id",
                "CR-DEMO-01",
                "--status",
                "IMPLEMENTING",
                "--note",
                "Updated DEV_MAX constant",
            ],
            cwd=tmp_dir,
        )
        _run(
            [
                sys.executable,
                hub_py,
                "cr",
                "transition",
                "--hub",
                "agent_hub",
                "--id",
                "CR-DEMO-01",
                "--status",
                "RESOLVED",
                "--commit",
                "abc12345",
                "--note",
                "Merged with static_assert",
            ],
            cwd=tmp_dir,
        )

        # 6. Show status brief & generate offline HTML dashboard
        print("\n[Step 5/6] Standup brief (`hub.py status --module transport`):")
        st = _run([sys.executable, hub_py, "status", "--hub", "agent_hub", "--module", "transport"], cwd=tmp_dir)
        print(st.stdout.strip())

        print("\n[Step 6/6] Generating offline HTML dashboard...")
        dash = _run([sys.executable, hub_py, "dashboard", "--hub", "agent_hub"], cwd=tmp_dir)
        print(dash.stdout.strip())

        print("\n=== DEMO PASSED (all 6 stages verified) ===")
        dash_path = tmp_dir / "agent_hub" / "board" / "DASHBOARD.html"
        if keep:
            print(f"Kept demo workspace: {tmp_dir}")
            print(f"Dashboard path: {dash_path}")
            win_path = to_windows_path(dash_path)
            if win_path and win_path != str(dash_path):
                print(f"Windows path:   {win_path}")
        if args.open:
            ok, msg = open_in_browser(dash_path)
            print(f"[{'OK' if ok else 'INFO'}] {msg}")
        return 0
    finally:
        if not keep:
            shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
