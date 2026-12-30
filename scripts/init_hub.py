#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Initialize a standalone agent_hub/ workspace inside any repository with stack presets."""

from __future__ import annotations

import argparse
import os
import shutil
import stat
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Dict, List, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = SCRIPT_DIR.parent / "templates"
SKILLS_DIR = SCRIPT_DIR.parent / "skills" / "agent-hub"

STACK_PRESETS: Dict[str, Tuple[List[str], str, List[str]]] = {
    # stack -> (contract_paths, primary_contract_file, write_path_templates)
    "generic": (["src/contracts/**"], "src/contracts/core_contracts.h", ["src/{mod}/**", "test/{mod}/**"]),
    "web": (["packages/contracts/**"], "packages/contracts/openapi.yaml", ["packages/{mod}/**"]),
    "python": (["src/contracts/**"], "src/contracts/interfaces.py", ["src/{mod}/**", "tests/{mod}/**"]),
    "go": (["pkg/contracts/**"], "pkg/contracts/contracts.go", ["internal/{mod}/**", "pkg/{mod}/**"]),
    "cpp": (["src/contracts/**"], "src/contracts/core_contracts.h", ["src/{mod}/**", "test/{mod}/**"]),
}

PRE_PUSH_HOOK = """#!/usr/bin/env bash
set -euo pipefail

MODULE="$(git config --get agent.module || true)"
if [ -z "$MODULE" ]; then
  exit 0
fi

HUB_NAME="__HUB_NAME__"
DEFAULT_BASE="__BASE_BRANCH__"
BASE="${AGENT_HUB_BASE:-origin/${DEFAULT_BASE}}"
if ! git rev-parse --verify "$BASE" >/dev/null 2>&1; then
  for cand in "origin/${DEFAULT_BASE}" "${DEFAULT_BASE}" origin/main origin/develop main master; do
    if git rev-parse --verify "$cand" >/dev/null 2>&1; then
      BASE="$cand"
      break
    fi
  done
fi

if command -v python3 >/dev/null 2>&1; then
  PY_CMD=(python3 -B)
elif command -v py >/dev/null 2>&1; then
  PY_CMD=(py -3 -B)
else
  PY_CMD=(python -B)
fi

if git rev-parse --verify "$BASE" >/dev/null 2>&1; then
  "${PY_CMD[@]}" "${HUB_NAME}/scripts/check_ownership.py" \\
    --hub "${HUB_NAME}" \\
    --module "$MODULE" \\
    --git-base "$BASE"
fi
"${PY_CMD[@]}" "${HUB_NAME}/scripts/check_hub_integrity.py" --hub "${HUB_NAME}"
"""

GITHUB_CI_TEMPLATE = """name: Agent Hub Gate
on:
  pull_request:
    branches: [__BASE_BRANCH__, main, develop]
  push:
    branches: [__BASE_BRANCH__, main, develop]

jobs:
  agent-hub-gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - name: Check Agent Hub integrity
        run: python3 -B __HUB_NAME__/scripts/check_hub_integrity.py --hub __HUB_NAME__
      - name: Check module ownership (set MODULE_NAME repository variable or PR label)
        if: github.event_name == 'pull_request' && env.MODULE_NAME != ''
        env:
          MODULE_NAME: ${{ vars.MODULE_NAME }}
        run: |
          python3 -B __HUB_NAME__/scripts/check_ownership.py \\
            --hub __HUB_NAME__ \\
            --module "$MODULE_NAME" \\
            --git-base "origin/${{ github.base_ref }}"
"""

GITLAB_CI_TEMPLATE = """stages:
  - agent_hub_gate

agent_hub_integrity:
  stage: agent_hub_gate
  image: python:3.11-slim
  script:
    - python3 -B __HUB_NAME__/scripts/check_hub_integrity.py --hub __HUB_NAME__

agent_hub_ownership:
  stage: agent_hub_gate
  image: python:3.11-slim
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - git fetch origin "$CI_MERGE_REQUEST_TARGET_BRANCH_NAME"
    - MODULE="${MODULE_NAME:-$(echo "$CI_COMMIT_REF_NAME" | sed -n 's|^feat/\\([a-zA-Z0-9_-]*\\).*|\\1|p')}"
    - |
      if [ -n "$MODULE" ]; then
        python3 -B __HUB_NAME__/scripts/check_ownership.py \\
          --hub __HUB_NAME__ \\
          --module "$MODULE" \\
          --git-base "origin/$CI_MERGE_REQUEST_TARGET_BRANCH_NAME"
      fi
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
    cursor_tmpl = TEMPLATES_DIR / "ide" / "cursor-agent-hub.mdc"
    if cursor_tmpl.is_file():
        cursor_dst = target_root / ".cursor" / "rules" / "agent-hub.mdc"
        cursor_dst.parent.mkdir(parents=True, exist_ok=True)
        cursor_dst.write_text(cursor_tmpl.read_text(encoding="utf-8").replace("agent_hub", hub_name), encoding="utf-8")

    claude_tmpl = TEMPLATES_DIR / "ide" / "claude-md-snippet.md"
    if claude_tmpl.is_file():
        _append_marker_block(
            target_root / "CLAUDE.md",
            "<!-- agent-hub-rules -->",
            claude_tmpl.read_text(encoding="utf-8").replace("agent_hub", hub_name),
        )

    copilot_tmpl = TEMPLATES_DIR / "ide" / "copilot-instructions-snippet.md"
    if copilot_tmpl.is_file():
        copilot_dst = target_root / ".github" / "copilot-instructions.md"
        copilot_dst.parent.mkdir(parents=True, exist_ok=True)
        _append_marker_block(
            copilot_dst,
            "<!-- agent-hub-rules -->",
            copilot_tmpl.read_text(encoding="utf-8").replace("agent_hub", hub_name),
        )

    pointer = (
        "<!-- agent-hub-rules -->\n"
        "## Multi-Agent Collaboration Rules\n\n"
        f"Before editing code in this repository, read `{hub_name}/AGENTS.md`, "
        f"`{hub_name}/OWNERSHIP.yaml`, and `{hub_name}/board/DIGEST.md`.\n"
        f"Run `python3 -B {hub_name}/scripts/hub.py status` to inspect pending CRs and contract drift.\n"
    )
    _append_marker_block(target_root / "AGENTS.md", "<!-- agent-hub-rules -->", pointer)


def _install_skill(target_root: Path, hub_name: str) -> List[Path]:
    """Install the portable agent-hub skill into .agents/skills/ and .claude/skills/."""
    installed: List[Path] = []
    if not SKILLS_DIR.is_dir():
        return installed
    for root_rel in (Path(".agents/skills/agent-hub"), Path(".claude/skills/agent-hub")):
        dst_dir = target_root / root_rel
        for src_file in sorted(SKILLS_DIR.rglob("*")):
            if not src_file.is_file():
                continue
            rel = src_file.relative_to(SKILLS_DIR)
            out_file = dst_dir / rel
            out_file.parent.mkdir(parents=True, exist_ok=True)
            content = src_file.read_text(encoding="utf-8")
            if hub_name != "agent_hub":
                content = content.replace("agent_hub/", f"{hub_name}/").replace("agent_hub\\", f"{hub_name}\\")
            out_file.write_text(content, encoding="utf-8")
        installed.append(dst_dir)
    return installed


def _install_ci(target_root: Path, hub_name: str, provider: str, base_branch: str) -> None:
    if provider in {"github", "both"}:
        gh_path = target_root / ".github" / "workflows" / "agent-hub.yml"
        gh_path.parent.mkdir(parents=True, exist_ok=True)
        gh_txt = GITHUB_CI_TEMPLATE.replace("__HUB_NAME__", hub_name).replace("__BASE_BRANCH__", base_branch)
        gh_path.write_text(gh_txt, encoding="utf-8")
        print(f"[OK] Installed GitHub Actions workflow at {gh_path}")
    if provider in {"gitlab", "both"}:
        gl_path = target_root / ".gitlab-ci.yml"
        if gl_path.exists():
            print(f"[WARN] {gl_path} already exists; skipping overwrite")
        else:
            gl_txt = GITLAB_CI_TEMPLATE.replace("__HUB_NAME__", hub_name).replace("__BASE_BRANCH__", base_branch)
            gl_path.write_text(gl_txt, encoding="utf-8")
            print(f"[OK] Installed GitLab/GitCode CI config at {gl_path}")


def _install_git_hook(target_root: Path, hub_name: str, base_branch: str) -> bool:
    git_dir = target_root / ".git"
    if not git_dir.is_dir():
        return False
    hook_path = git_dir / "hooks" / "pre-push"
    hook_path.parent.mkdir(parents=True, exist_ok=True)
    hook_txt = PRE_PUSH_HOOK.replace("__HUB_NAME__", hub_name).replace("__BASE_BRANCH__", base_branch)
    hook_path.write_text(hook_txt, encoding="utf-8")
    hook_path.chmod(hook_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return True


def _prompt(label: str, default: str) -> str:
    raw = input(f"{label} [{default}]: ").strip()
    return raw if raw else default


def _prompt_yn(label: str, default: bool = True) -> bool:
    hint = "Y/n" if default else "y/N"
    raw = input(f"{label} [{hint}]: ").strip().lower()
    if not raw:
        return default
    return raw in {"y", "yes", "1", "true"}


def main() -> int:
    parser = argparse.ArgumentParser(description="Bootstrap agent_hub/ in a target repository.")
    parser.add_argument("--interactive", action="store_true", help="Launch friendly step-by-step setup wizard")
    parser.add_argument("--target", help="Target repository root directory")
    parser.add_argument("--project", help="Project name")
    parser.add_argument("--modules", help="Comma-separated module names (e.g. frontend,backend,worker)")
    parser.add_argument("--hub-name", default="agent_hub", help="Subdirectory name (default: agent_hub)")
    parser.add_argument("--stack", choices=sorted(STACK_PRESETS.keys()), default="generic", help="Tech-stack path preset")
    parser.add_argument("--lang", choices=["en", "zh"], default="en", help="Default language for DIGEST/DASHBOARD")
    parser.add_argument("--base-branch", default="main", help="Default PR target/base branch (default: main)")
    parser.add_argument("--force", action="store_true", help="Overwrite existing hub directory contents")
    parser.add_argument("--install-hook", action="store_true", help="Install executable .git/hooks/pre-push guard")
    parser.add_argument("--install-ide-rules", action="store_true", help="Install IDE rule files and Agent Skill for AI coding tools")
    parser.add_argument("--install-skill", action="store_true", help="Install portable agent-hub skill into .agents/skills/ and .claude/skills/")
    parser.add_argument("--install-ci", choices=["github", "gitlab", "both"], help="Generate CI gate workflow files")
    parser.add_argument("--module-me", help="Set local git config agent.module to your module name")
    args = parser.parse_args()

    if args.interactive or (not args.target and not args.project and not args.modules):
        print("=== Agent Hub Interactive Setup Wizard ===")
        args.target = _prompt("Target repository path", args.target or ".")
        default_proj = Path(args.target).resolve().name or "my-project"
        args.project = _prompt("Project name", args.project or default_proj)
        stack_in = _prompt("Tech stack (generic/web/python/go/cpp)", args.stack)
        args.stack = stack_in if stack_in in STACK_PRESETS else "generic"
        lang_in = _prompt("Dashboard/Digest language (en/zh)", args.lang)
        args.lang = lang_in if lang_in in {"en", "zh"} else "en"
        args.base_branch = _prompt("Default base branch", args.base_branch)
        args.modules = _prompt("Modules (comma-separated)", args.modules or "frontend,backend")
        mod_list = [m.strip() for m in args.modules.split(",") if m.strip()]
        if mod_list:
            me = _prompt("Your primary module (leave blank to skip)", args.module_me or mod_list[0])
            args.module_me = me or None
        args.install_ide_rules = _prompt_yn("Install AI IDE rules (Cursor/Claude/Copilot/AGENTS.md)?", True)
        args.install_hook = _prompt_yn("Install git pre-push boundary check hook?", True)
        ci_in = _prompt("Generate CI workflow? (none/github/gitlab/both)", "none").lower()
        args.install_ci = ci_in if ci_in in {"github", "gitlab", "both"} else None

    if not args.target or not args.project or not args.modules:
        print("[ERROR] --target, --project, and --modules are required (or use --interactive).", file=sys.stderr)
        return 2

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

    (hub_dir / ".gitignore").write_text(
        "# Agent Hub generated bytecode & caches\n__pycache__/\n*.py[cod]\n*$py.class\n",
        encoding="utf-8",
    )
    if args.stack == "python":
        root_gi = target_root / ".gitignore"
        if not root_gi.exists() or "__pycache__/" not in root_gi.read_text(encoding="utf-8"):
            _append_marker_block(
                root_gi,
                "# <!-- agent-hub-python-ignore -->",
                "# <!-- agent-hub-python-ignore -->\n__pycache__/\n*.py[cod]\n*$py.class",
            )

    today = date.today().isoformat()
    contract_paths, contract_file, write_templates = STACK_PRESETS[args.stack]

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
        f'language: "{args.lang}"',
        f'default_base_branch: "{args.base_branch}"',
        "",
        "contract_paths:",
    ]
    for cp in contract_paths:
        own_lines.append(f'  - "{cp}"')
    own_lines.extend(
        [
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
    )
    for mod in modules:
        own_lines.extend(
            [
                f"  {mod}:",
                f'    agent_id: "{mod}-agent"',
                f'    owners: ["@{mod}-owner"]',
                "    write_paths:",
            ]
        )
        for wt in write_templates:
            own_lines.append(f'      - "{wt.format(mod=mod)}"')
        own_lines.extend(
            [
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
        f'      - "{contract_file}"',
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
        [sys.executable, "-B", str(hub_dir / "scripts" / "generate_digest.py"), "--hub", str(hub_dir)],
        capture_output=True,
        text=True,
    )
    if gen.returncode != 0:
        print(f"[ERROR] Failed to generate DIGEST.md: {gen.stderr}", file=sys.stderr)
        return 1

    if args.install_ide_rules:
        _install_ide_rules(target_root, args.hub_name)
        print(f"[OK] Installed IDE rule files under {target_root}")

    if args.install_skill or args.install_ide_rules:
        skill_dirs = _install_skill(target_root, args.hub_name)
        if skill_dirs:
            print(f"[OK] Installed Agent Skill at {', '.join(str(p) for p in skill_dirs)}")

    if args.install_ci:
        _install_ci(target_root, args.hub_name, args.install_ci, args.base_branch)

    if args.install_hook:
        if _install_git_hook(target_root, args.hub_name, args.base_branch):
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

    print(f"[OK] Bootstrapped Agent Hub ({args.stack}, lang={args.lang}) at {hub_dir} with modules: {', '.join(modules)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
