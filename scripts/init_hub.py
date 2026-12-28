#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Initialize a standalone agent_hub/ workspace inside any target repository."""

from __future__ import annotations

import argparse
import os
import shutil
import stat
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import List

SCRIPT_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = SCRIPT_DIR.parent / "templates"

PRE_PUSH_HOOK = """#!/usr/bin/env bash
set -euo pipefail

MODULE="$(git config --get agent.module || true)"
if [ -z "$MODULE" ]; then
  exit 0
fi

HUB_NAME="__HUB_NAME__"
BASE="${AGENT_HUB_BASE:-origin/main}"
if ! git rev-parse --verify "$BASE" >/dev/null 2>&1; then
  for cand in origin/main origin/develop main master; do
    if git rev-parse --verify "$cand" >/dev/null 2>&1; then
      BASE="$cand"
      break
    fi
  done
fi

if git rev-parse --verify "$BASE" >/dev/null 2>&1; then
  python3 "${HUB_NAME}/scripts/check_ownership.py" \\
    --hub "${HUB_NAME}" \\
    --module "$MODULE" \\
    --git-base "$BASE"
fi
python3 "${HUB_NAME}/scripts/check_hub_integrity.py" --hub "${HUB_NAME}"
"""


def _append_marker_block(path: Path, marker: str, content: str) -> None:
    if path.exists():
        existing = path.read_text(encoding="utf-8")
        if marker in existing:
            return
        path.write_text(existing.rstrip() + "\n\n" + content.strip() + "\n", encoding="utf-8")
    else:
        path.write_text(content.strip() + "\n", encoding="utf-8")


def _install_ide_rules(target_root: Path, hub_name: str) -> None:
    # 1. Cursor .mdc rule
    cursor_tmpl = TEMPLATES_DIR / "ide" / "cursor-agent-hub.mdc"
    if cursor_tmpl.is_file():
        cursor_dst = target_root / ".cursor" / "rules" / "agent-hub.mdc"
        cursor_dst.parent.mkdir(parents=True, exist_ok=True)
        txt = cursor_tmpl.read_text(encoding="utf-8").replace("agent_hub", hub_name)
        cursor_dst.write_text(txt, encoding="utf-8")

    # 2. Claude Code CLAUDE.md block
    claude_tmpl = TEMPLATES_DIR / "ide" / "claude-md-snippet.md"
    if claude_tmpl.is_file():
        txt = claude_tmpl.read_text(encoding="utf-8").replace("agent_hub", hub_name)
        _append_marker_block(target_root / "CLAUDE.md", "<!-- agent-hub-rules -->", txt)

    # 3. GitHub Copilot instructions block
    copilot_tmpl = TEMPLATES_DIR / "ide" / "copilot-instructions-snippet.md"
    if copilot_tmpl.is_file():
        copilot_dst = target_root / ".github" / "copilot-instructions.md"
        copilot_dst.parent.mkdir(parents=True, exist_ok=True)
        txt = copilot_tmpl.read_text(encoding="utf-8").replace("agent_hub", hub_name)
        _append_marker_block(copilot_dst, "<!-- agent-hub-rules -->", txt)

    # 4. Root AGENTS.md pointer (compatible with Antigravity / Codex)
    pointer = (
        "<!-- agent-hub-rules -->\n"
        "## Multi-Agent Collaboration Rules\n\n"
        f"Before editing code in this repository, read `{hub_name}/AGENTS.md`, "
        f"`{hub_name}/OWNERSHIP.yaml`, and `{hub_name}/board/DIGEST.md`.\n"
        f"Use `python3 {hub_name}/scripts/hub.py status --hub {hub_name}` to check pending CRs and contract drift.\n"
    )
    _append_marker_block(target_root / "AGENTS.md", "<!-- agent-hub-rules -->", pointer)


def _install_git_hook(target_root: Path, hub_name: str) -> bool:
    git_dir = target_root / ".git"
    if not git_dir.is_dir():
        return False
    hook_path = git_dir / "hooks" / "pre-push"
    hook_path.parent.mkdir(parents=True, exist_ok=True)
    hook_path.write_text(PRE_PUSH_HOOK.replace("__HUB_NAME__", hub_name), encoding="utf-8")
    mode = hook_path.stat().st_mode
    hook_path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Bootstrap agent_hub/ in a target repository.")
    parser.add_argument("--target", required=True, help="Target repository root directory")
    parser.add_argument("--project", required=True, help="Project name")
    parser.add_argument("--modules", required=True, help="Comma-separated module names (e.g. transport,protocol,scheduler,runtime)")
    parser.add_argument("--hub-name", default="agent_hub", help="Subdirectory name (default: agent_hub)")
    parser.add_argument("--force", action="store_true", help="Overwrite existing hub directory contents")
    parser.add_argument("--install-hook", action="store_true", help="Install executable .git/hooks/pre-push guard")
    parser.add_argument(
        "--install-ide-rules",
        action="store_true",
        help="Install IDE rule files (AGENTS.md, .cursor/rules/agent-hub.mdc, CLAUDE.md, copilot-instructions.md)",
    )
    parser.add_argument("--module-me", help="Set local git config agent.module to your module name")
    args = parser.parse_args()

    modules: List[str] = [m.strip() for m in args.modules.split(",") if m.strip()]
    if not modules:
        print("[ERROR] --modules must contain at least one module name.", file=sys.stderr)
        return 2

    target_root = Path(args.target).resolve()
    hub_dir = target_root / args.hub_name
    if hub_dir.exists() and not args.force:
        print(f"[ERROR] {hub_dir} already exists. Use --force to overwrite.", file=sys.stderr)
        return 1

    for sub in ("contracts", "board", "rfc", "decisions", "scripts", "prompts"):
        (hub_dir / sub).mkdir(parents=True, exist_ok=True)

    today = date.today().isoformat()

    shutil.copy2(TEMPLATES_DIR / "AGENTS.md", hub_dir / "AGENTS.md")
    shutil.copy2(TEMPLATES_DIR / "RFC_CR_TEMPLATE.md", hub_dir / "rfc" / "TEMPLATE.md")
    shutil.copy2(TEMPLATES_DIR / "ADR_TEMPLATE.md", hub_dir / "decisions" / "TEMPLATE.md")
    for pfile in (TEMPLATES_DIR / "prompts").glob("*.md"):
        shutil.copy2(pfile, hub_dir / "prompts" / pfile.name)
    for sfile in (
        "_hub_parser.py",
        "_hub_model.py",
        "check_ownership.py",
        "check_hub_integrity.py",
        "generate_digest.py",
        "generate_dashboard.py",
        "hub.py",
    ):
        src = SCRIPT_DIR / sfile
        if src.is_file():
            dst = hub_dir / "scripts" / sfile
            shutil.copy2(src, dst)
            if os.name != "nt":
                dst.chmod(dst.stat().st_mode | stat.S_IXUSR)

    own_lines = [
        'version: "1"',
        f'project: "{args.project}"',
        f'hub_root: "{args.hub_name}"',
        "",
        "contract_paths:",
        '  - "src/contracts/**"',
        "",
        "shared_paths:",
        f'  - "{args.hub_name}/rfc/**"',
        f'  - "{args.hub_name}/decisions/**"',
        "",
        "contract_architects:",
        '  - "@architect"',
        "",
        "modules:",
    ]
    for mod in modules:
        own_lines.extend(
            [
                f"  {mod}:",
                f'    agent_id: "{mod}-agent"',
                f'    owners: ["@{mod}-owner"]',
                "    write_paths:",
                f'      - "src/{mod}/**"',
                f'      - "test/{mod}/**"',
                "    readonly_deps: []",
                f'    board_file: "board/{mod}.yaml"',
                "    approval_required: true",
                "",
            ]
        )
    (hub_dir / "OWNERSHIP.yaml").write_text("\n".join(own_lines), encoding="utf-8")

    consumers_inline = ", ".join(f'"{m}"' for m in modules)
    reg_lines = [
        'version: "1"',
        "contracts:",
        "  core-contracts:",
        '    current_version: "1.0.0"',
        '    owner: "architect"',
        "    files:",
        '      - "src/contracts/core_contracts.h"',
        f"    consumers: [{consumers_inline}]",
        '    verify_cmd: ""',
        '    summary: "Shared cross-module interfaces and ABI assertions"',
        f'    updated_at: "{today}"',
        "",
    ]
    (hub_dir / "contracts" / "REGISTRY.yaml").write_text("\n".join(reg_lines), encoding="utf-8")

    for mod in modules:
        b_lines = [
            f'module: "{mod}"',
            f'agent_id: "{mod}-agent"',
            'branch: "main"',
            'head_sha: "TBD"',
            'status: "IDLE"',
            f'updated_at: "{today}"',
            'summary: "Bootstrapped module board card."',
            "provided_interfaces: []",
            "consumed_contracts:",
            '  core-contracts: "1.0.0"',
            "temporary_shims: {}",
            "blockers: []",
            "related_crs: []",
            "next_steps:",
            '  - "Verify write_paths in OWNERSHIP.yaml and fill head_sha"',
            "",
        ]
        (hub_dir / "board" / f"{mod}.yaml").write_text("\n".join(b_lines), encoding="utf-8")

    gen = subprocess.run(
        [sys.executable, str(hub_dir / "scripts" / "generate_digest.py"), "--hub", str(hub_dir)],
        capture_output=True,
        text=True,
    )
    if gen.returncode != 0:
        print(f"[ERROR] Failed to generate DIGEST.md: {gen.stderr}", file=sys.stderr)
        return 1

    if args.install_ide_rules:
        _install_ide_rules(target_root, args.hub_name)
        print(f"[OK] Installed IDE rule files under {target_root}")

    if args.install_hook:
        if _install_git_hook(target_root, args.hub_name):
            print(f"[OK] Installed git pre-push hook at {target_root / '.git/hooks/pre-push'}")
        else:
            print(f"[WARN] {target_root} is not a git repo; skipped --install-hook")

    if args.module_me:
        if (target_root / ".git").is_dir():
            subprocess.run(
                ["git", "-C", str(target_root), "config", "agent.module", args.module_me],
                check=False,
            )
            print(f"[OK] Set git config agent.module = {args.module_me}")
        else:
            print(f"[WARN] {target_root} is not a git repo; skipped --module-me")

    print(f"[OK] Bootstrapped Agent Hub at {hub_dir} with modules: {', '.join(modules)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
