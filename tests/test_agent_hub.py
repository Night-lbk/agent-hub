#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Comprehensive stdlib unit tests for Agent Hub v1.0."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HUB_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = HUB_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from _hub_parser import dump_yaml, load_frontmatter, parse_yaml_text, write_frontmatter  # noqa: E402


def _run_py(script: Path, args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script)] + args,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
    )


def _git(repo: Path, *args: str) -> None:
    proc = subprocess.run(["git", "-C", str(repo)] + list(args), capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr}")


class TestAgentHub(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="agent-hub-ut-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _init_git_hub_repo(self) -> Path:
        repo = self.tmp / "repo"
        repo.mkdir()
        _git(repo, "init", "-b", "main")
        _git(repo, "config", "user.email", "test@example.com")
        _git(repo, "config", "user.name", "Tester")
        (repo / "src" / "alpha").mkdir(parents=True)
        (repo / "src" / "beta").mkdir(parents=True)
        (repo / "src" / "contracts").mkdir(parents=True)
        (repo / "src" / "alpha" / "a.h").write_text("int a();\n", encoding="utf-8")
        (repo / "src" / "beta" / "b.h").write_text("int b();\n", encoding="utf-8")
        (repo / "src" / "contracts" / "core_contracts.h").write_text("struct S {};\n", encoding="utf-8")
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "init")
        proc = _run_py(
            SCRIPTS_DIR / "init_hub.py",
            [
                "--target",
                str(repo),
                "--project",
                "ut-proj",
                "--modules",
                "alpha,beta",
                "--install-hook",
                "--install-ide-rules",
                "--module-me",
                "alpha",
            ],
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "add hub")
        return repo

    def test_yaml_roundtrip_and_frontmatter(self) -> None:
        data = {
            "version": "1",
            "flag": True,
            "count": 42,
            "items": ["x", "y"],
            "nested": {"k": "hello: world"},
            "empty_map": {},
        }
        parsed = parse_yaml_text(dump_yaml(data))
        self.assertEqual(parsed, data)
        md = self.tmp / "sample.md"
        write_frontmatter(md, {"id": "CR-1", "status": "OPEN"}, "# Title\nBody line.")
        fm, body = load_frontmatter(md)
        self.assertEqual(fm["id"], "CR-1")
        self.assertIn("Body line.", body)

    def test_init_installs_ide_rules_hook_and_strict_passes(self) -> None:
        repo = self._init_git_hub_repo()
        self.assertTrue((repo / "AGENTS.md").is_file())
        self.assertTrue((repo / "CLAUDE.md").is_file())
        self.assertTrue((repo / ".cursor" / "rules" / "agent-hub.mdc").is_file())
        self.assertTrue((repo / ".github" / "copilot-instructions.md").is_file())
        self.assertTrue((repo / ".git" / "hooks" / "pre-push").is_file())
        self.assertTrue((repo / "agent_hub" / "scripts" / "hub.py").is_file())
        chk = _run_py(repo / "agent_hub" / "scripts" / "check_hub_integrity.py", ["--hub", str(repo / "agent_hub"), "--strict"])
        self.assertEqual(chk.returncode, 0, chk.stdout + chk.stderr)

    def test_ownership_auto_module_and_violation(self) -> None:
        repo = self._init_git_hub_repo()
        _git(repo, "checkout", "-b", "feat/alpha-bad")
        (repo / "src" / "beta" / "b.h").write_text("int b_hacked();\n", encoding="utf-8")
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "intrude beta")
        res = _run_py(repo / "agent_hub" / "scripts" / "check_ownership.py", ["--hub", "agent_hub", "--repo", ".", "--git-base", "main"], cwd=repo)
        self.assertEqual(res.returncode, 1)
        self.assertIn("[VIOLATION]", res.stdout)
        self.assertIn("beta", res.stdout)

    def test_ownership_forbids_deleting_cr(self) -> None:
        repo = self._init_git_hub_repo()
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"
        cr = _run_py(hub_py, ["cr", "new", "--hub", "agent_hub", "--from", "alpha", "--to", "beta", "--title", "Keep me", "--id", "CR-DEL-01"], cwd=repo)
        self.assertEqual(cr.returncode, 0, cr.stderr)
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "add cr")
        _git(repo, "checkout", "-b", "feat/delete-cr")
        for f in (repo / "agent_hub" / "rfc").glob("CR-DEL-01*.md"):
            f.unlink()
        _git(repo, "add", "-A")
        _git(repo, "commit", "-m", "delete cr")
        res = _run_py(repo / "agent_hub" / "scripts" / "check_ownership.py", ["--hub", "agent_hub", "--git-base", "main"], cwd=repo)
        self.assertEqual(res.returncode, 1)
        self.assertIn("deleting CR files is forbidden", res.stdout)

    def test_ownership_contract_and_governance_warnings(self) -> None:
        repo = self._init_git_hub_repo()
        res = _run_py(
            repo / "agent_hub" / "scripts" / "check_ownership.py",
            ["--hub", "agent_hub", "--module", "alpha", "--files", "src/contracts/core_contracts.h,agent_hub/OWNERSHIP.yaml"],
            cwd=repo,
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn("[CONTRACT_APPROVAL_REQUIRED]", res.stdout)
        self.assertIn("[GOVERNANCE_APPROVAL_REQUIRED]", res.stdout)
        strict = _run_py(
            repo / "agent_hub" / "scripts" / "check_ownership.py",
            ["--hub", "agent_hub", "--module", "alpha", "--files", "agent_hub/OWNERSHIP.yaml", "--strict-governance"],
            cwd=repo,
        )
        self.assertEqual(strict.returncode, 1)

    def test_cr_lifecycle_and_collision_free_ids(self) -> None:
        repo = self._init_git_hub_repo()
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"
        r1 = _run_py(hub_py, ["cr", "new", "--hub", "agent_hub", "--from", "alpha", "--to", "beta", "--title", "First fix"], cwd=repo)
        r2 = _run_py(hub_py, ["cr", "new", "--hub", "agent_hub", "--from", "alpha", "--to", "beta", "--title", "Second fix"], cwd=repo)
        self.assertEqual(r1.returncode, 0, r1.stderr)
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertIn("-alpha-01", r1.stdout)
        self.assertIn("-alpha-02", r2.stdout)

        cr_id = r1.stdout.split("(")[-1].rstrip(")\n")
        # Illegal transition OPEN -> VERIFIED must fail
        bad = _run_py(hub_py, ["cr", "transition", "--hub", "agent_hub", "--id", cr_id, "--status", "VERIFIED"], cwd=repo)
        self.assertEqual(bad.returncode, 1)
        # Legal OPEN -> IMPLEMENTING
        ok1 = _run_py(hub_py, ["cr", "transition", "--hub", "agent_hub", "--id", cr_id, "--status", "IMPLEMENTING"], cwd=repo)
        self.assertEqual(ok1.returncode, 0, ok1.stderr)
        # RESOLVED without --commit must fail
        nocommit = _run_py(hub_py, ["cr", "transition", "--hub", "agent_hub", "--id", cr_id, "--status", "RESOLVED"], cwd=repo)
        self.assertEqual(nocommit.returncode, 2)
        # RESOLVED with --commit passes
        ok2 = _run_py(hub_py, ["cr", "transition", "--hub", "agent_hub", "--id", cr_id, "--status", "RESOLVED", "--commit", "deadbeef"], cwd=repo)
        self.assertEqual(ok2.returncode, 0, ok2.stderr)

    def test_duplicate_cr_id_detected(self) -> None:
        repo = self._init_git_hub_repo()
        rfc = repo / "agent_hub" / "rfc"
        write_frontmatter(rfc / "CR-DUP-a.md", {"id": "CR-DUP", "title": "A", "status": "OPEN", "priority": "P1", "from_module": "alpha", "to_module": "beta"}, "# A")
        write_frontmatter(rfc / "CR-DUP-b.md", {"id": "CR-DUP", "title": "B", "status": "OPEN", "priority": "P1", "from_module": "alpha", "to_module": "beta"}, "# B")
        chk = _run_py(repo / "agent_hub" / "scripts" / "check_hub_integrity.py", ["--hub", "agent_hub"], cwd=repo)
        self.assertEqual(chk.returncode, 1)
        self.assertIn("Duplicate CR id 'CR-DUP'", chk.stdout)

    def test_temporary_shim_triggers_cleanup_due_and_board_sync(self) -> None:
        repo = self._init_git_hub_repo()
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"
        _run_py(hub_py, ["cr", "new", "--hub", "agent_hub", "--from", "alpha", "--to", "beta", "--title", "Fix API", "--id", "CR-SHIM-1"], cwd=repo)
        bs = _run_py(
            hub_py,
            ["board", "sync", "--hub", "agent_hub", "--module", "alpha", "--repo", ".", "--status", "ACTIVE", "--add-shim", "CR-SHIM-1=src/alpha/shim.h"],
            cwd=repo,
        )
        self.assertEqual(bs.returncode, 0, bs.stderr)
        _run_py(hub_py, ["cr", "transition", "--hub", "agent_hub", "--id", "CR-SHIM-1", "--status", "IMPLEMENTING"], cwd=repo)
        _run_py(hub_py, ["cr", "transition", "--hub", "agent_hub", "--id", "CR-SHIM-1", "--status", "RESOLVED", "--commit", "11223344"], cwd=repo)
        chk = _run_py(hub_py, ["check", "--hub", "agent_hub"], cwd=repo)
        self.assertEqual(chk.returncode, 0)
        self.assertIn("CLEANUP_DUE", chk.stdout)

    def test_digest_is_deterministic_and_dashboard_renders(self) -> None:
        repo = self._init_git_hub_repo()
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"
        out1 = self.tmp / "d1.md"
        out2 = self.tmp / "d2.md"
        _run_py(hub_py, ["digest", "--hub", "agent_hub", "--out", str(out1)], cwd=repo)
        _run_py(hub_py, ["digest", "--hub", "agent_hub", "--out", str(out2)], cwd=repo)
        self.assertEqual(out1.read_bytes(), out2.read_bytes())

        html_out = self.tmp / "dash.html"
        dash = _run_py(hub_py, ["dashboard", "--hub", "agent_hub", "--out", str(html_out)], cwd=repo)
        self.assertEqual(dash.returncode, 0, dash.stderr)
        text = html_out.read_text(encoding="utf-8")
        self.assertIn("ut-proj", text)
        self.assertIn("alpha", text)

    def test_doctor_and_status(self) -> None:
        repo = self._init_git_hub_repo()
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"
        doc = _run_py(hub_py, ["doctor", "--hub", "agent_hub", "--repo", "."], cwd=repo)
        self.assertEqual(doc.returncode, 0, doc.stdout + doc.stderr)
        self.assertIn("[OK] pre_push_hook:", doc.stdout)
        st = _run_py(hub_py, ["status", "--hub", "agent_hub", "--module", "alpha"], cwd=repo)
        self.assertEqual(st.returncode, 0, st.stdout + st.stderr)
        self.assertIn("Focus module: alpha", st.stdout)

    def test_working_tree_and_staged_ownership_checks(self) -> None:
        repo = self._init_git_hub_repo()
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"
        # Untracked file in beta -> caught by --working-tree before commit
        bad_file = repo / "src" / "beta" / "untracked.h"
        bad_file.write_text("// bad\n", encoding="utf-8")
        wt = _run_py(hub_py, ["check", "--hub", "agent_hub", "--working-tree"], cwd=repo)
        self.assertEqual(wt.returncode, 1)
        self.assertIn("src/beta/untracked.h", wt.stdout)
        # Staged file in beta -> caught by --staged (pre-commit)
        _git(repo, "add", "src/beta/untracked.h")
        sg = _run_py(hub_py, ["check", "--hub", "agent_hub", "--staged"], cwd=repo)
        self.assertEqual(sg.returncode, 1)
        self.assertIn("src/beta/untracked.h", sg.stdout)

    def test_json_outputs_for_status_cr_list_check(self) -> None:
        import json

        repo = self._init_git_hub_repo()
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"
        _run_py(hub_py, ["cr", "new", "--hub", "agent_hub", "--from", "alpha", "--to", "beta", "--title", "JSON test"], cwd=repo)

        st_j = _run_py(hub_py, ["status", "--hub", "agent_hub", "--module", "alpha", "--json"], cwd=repo)
        self.assertEqual(st_j.returncode, 0, st_j.stderr)
        st_data = json.loads(st_j.stdout)
        self.assertEqual(st_data["focus_module"], "alpha")
        self.assertEqual(len(st_data["outbox_crs"]), 1)

        cr_j = _run_py(hub_py, ["cr", "list", "--hub", "agent_hub", "--open", "--json"], cwd=repo)
        self.assertEqual(cr_j.returncode, 0, cr_j.stderr)
        cr_data = json.loads(cr_j.stdout)
        self.assertEqual(len(cr_data), 1)

        chk_j = _run_py(hub_py, ["check", "--hub", "agent_hub", "--files", "src/alpha/a.h", "--json"], cwd=repo)
        self.assertEqual(chk_j.returncode, 0, chk_j.stderr)
        chk_data = json.loads(chk_j.stdout)
        self.assertEqual(chk_data["status"], "PASS")
        self.assertEqual(chk_data["ownership"]["status"], "PASS")

    def test_contract_bump_and_adr_new(self) -> None:
        repo = self._init_git_hub_repo()
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"
        # Downgrade must fail
        down = _run_py(hub_py, ["contract", "bump", "--hub", "agent_hub", "--id", "core-contracts", "--version", "0.9.0"], cwd=repo)
        self.assertEqual(down.returncode, 1)
        # Upgrade triggers NEEDS_SYNC on alpha & beta
        up = _run_py(hub_py, ["contract", "bump", "--hub", "agent_hub", "--id", "core-contracts", "--version", "1.1.0"], cwd=repo)
        self.assertEqual(up.returncode, 0, up.stderr)
        self.assertIn("NEEDS_SYNC", up.stdout)
        self.assertIn("alpha", up.stdout)
        self.assertIn("beta", up.stdout)

        # Create two ADRs and verify sequential numbering + DIGEST inclusion
        a1 = _run_py(hub_py, ["adr", "new", "--hub", "agent_hub", "--title", "Single contract", "--modules", "alpha,beta", "--status", "ACCEPTED"], cwd=repo)
        a2 = _run_py(hub_py, ["adr", "new", "--hub", "agent_hub", "--title", "No silent edits", "--modules", "alpha,beta"], cwd=repo)
        self.assertEqual(a1.returncode, 0, a1.stderr)
        self.assertEqual(a2.returncode, 0, a2.stderr)
        self.assertIn("ADR-0001", a1.stdout)
        self.assertIn("ADR-0002", a2.stdout)
        digest = (repo / "agent_hub" / "board" / "DIGEST.md").read_text(encoding="utf-8")
        self.assertIn("ADR-0001", digest)
        self.assertIn("ADR-0002", digest)

    def test_shared_model_snapshot_loader(self) -> None:
        from _hub_model import load_hub_snapshot

        snap = load_hub_snapshot(HUB_ROOT / "examples" / "distributed-rpc")
        self.assertEqual(len(snap.errors), 0)
        self.assertEqual(len(snap.modules), 4)
        self.assertEqual(len(snap.contracts), 2)
        self.assertEqual(len(snap.drifts), 2)
        self.assertEqual(len(snap.shims), 1)
        d = snap.to_dict()
        self.assertEqual(d["summary"]["active_high_crs"], 2)

    def test_nul_safe_git_parsing_spaces_and_utf8(self) -> None:
        repo = self._init_git_hub_repo()
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"
        tricky = repo / "src" / "beta" / "file with spaces 中文.h"
        tricky.write_text("// tricky\n", encoding="utf-8")
        wt = _run_py(hub_py, ["check", "--hub", "agent_hub", "--working-tree"], cwd=repo)
        self.assertEqual(wt.returncode, 1)
        self.assertIn("file with spaces 中文.h", wt.stdout)
        _git(repo, "add", str(tricky.relative_to(repo)))
        sg = _run_py(hub_py, ["check", "--hub", "agent_hub", "--staged"], cwd=repo)
        self.assertEqual(sg.returncode, 1)
        self.assertIn("file with spaces 中文.h", sg.stdout)
        _git(repo, "checkout", "-b", "feat/tricky")
        _git(repo, "commit", "-m", "add tricky file")
        gb = _run_py(hub_py, ["check", "--hub", "agent_hub", "--git-base", "main"], cwd=repo)
        self.assertEqual(gb.returncode, 1)
        self.assertIn("file with spaces 中文.h", gb.stdout)

    def test_hub_auto_discovery_from_subdirectory(self) -> None:
        repo = self._init_git_hub_repo()
        sub = repo / "src" / "alpha" / "nested"
        sub.mkdir(parents=True)
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"
        st = _run_py(hub_py, ["status", "--module", "alpha"], cwd=sub)
        self.assertEqual(st.returncode, 0, st.stdout + st.stderr)
        self.assertIn("ut-proj Status Brief", st.stdout)

    def test_stack_presets_and_install_ci(self) -> None:
        repo = self.tmp / "web-repo"
        repo.mkdir()
        proc = _run_py(
            SCRIPTS_DIR / "init_hub.py",
            [
                "--target",
                str(repo),
                "--project",
                "my-web",
                "--modules",
                "frontend,backend",
                "--stack",
                "web",
                "--lang",
                "en",
                "--install-ci",
                "both",
            ],
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        own = (repo / "agent_hub" / "OWNERSHIP.yaml").read_text(encoding="utf-8")
        self.assertIn("packages/frontend/**", own)
        self.assertIn("packages/contracts/**", own)
        self.assertTrue((repo / ".github" / "workflows" / "agent-hub.yml").is_file())
        self.assertTrue((repo / ".gitlab-ci.yml").is_file())

    def test_bilingual_digest_and_interactive_dashboard(self) -> None:
        hub_py = SCRIPTS_DIR / "hub.py"
        en_dig = self.tmp / "digest_en.md"
        zh_dig = self.tmp / "digest_zh.md"
        self.assertEqual(_run_py(hub_py, ["digest", "--hub", str(HUB_ROOT / "examples" / "fullstack-webapp"), "--out", str(en_dig)]).returncode, 0)
        self.assertEqual(_run_py(hub_py, ["digest", "--hub", str(HUB_ROOT / "examples" / "distributed-rpc"), "--out", str(zh_dig)]).returncode, 0)
        self.assertIn("## 1. Shared Contracts", en_dig.read_text(encoding="utf-8"))
        self.assertIn("## 1. 公共契约当前版本", zh_dig.read_text(encoding="utf-8"))

        en_dash = self.tmp / "dash_en.html"
        self.assertEqual(_run_py(hub_py, ["dashboard", "--hub", str(HUB_ROOT / "examples" / "fullstack-webapp"), "--out", str(en_dash)]).returncode, 0)
        html_txt = en_dash.read_text(encoding="utf-8")
        self.assertIn('id="filterInput"', html_txt)
        self.assertIn('id="themeBtn"', html_txt)
        self.assertIn('lang="en"', html_txt)

    def test_path_traversal_rejected_in_board_file(self) -> None:
        from _hub_model import load_hub_snapshot

        bad_hub = self.tmp / "evil_hub"
        bad_hub.mkdir()
        (bad_hub / "contracts").mkdir()
        (bad_hub / "OWNERSHIP.yaml").write_text(
            'version: "1"\nproject: "evil"\nhub_root: "agent_hub"\nmodules:\n  a:\n    agent_id: "a"\n    owners: ["@a"]\n    write_paths: ["src/a/**"]\n    board_file: "../../etc/passwd"\n',
            encoding="utf-8",
        )
        (bad_hub / "contracts" / "REGISTRY.yaml").write_text('version: "1"\ncontracts: {}\n', encoding="utf-8")
        snap = load_hub_snapshot(bad_hub)
        self.assertTrue(any("Path traversal detected" in e for e in snap.errors))

    def test_both_showcase_examples_and_version(self) -> None:
        hub_py = SCRIPTS_DIR / "hub.py"
        ver = _run_py(hub_py, ["version"])
        self.assertEqual(ver.returncode, 0)
        self.assertIn("1.2.0", ver.stdout)
        for ex in ("fullstack-webapp", "distributed-rpc"):
            chk = _run_py(hub_py, ["check", "--hub", str(HUB_ROOT / "examples" / ex)])
            self.assertEqual(chk.returncode, 0, chk.stdout + chk.stderr)

    def test_open_in_browser_cross_platform(self) -> None:
        from unittest import mock
        import _hub_model

        html_file = self.tmp / "DASHBOARD.html"
        html_file.write_text("<html></html>", encoding="utf-8")

        # WSL branch: wslpath -w + cmd.exe
        with (
            mock.patch.object(_hub_model, "is_wsl", return_value=True),
            mock.patch.object(_hub_model, "to_windows_path", return_value=r"\\wsl.localhost\Ubuntu\tmp\DASHBOARD.html"),
            mock.patch.object(_hub_model.shutil, "which", side_effect=lambda c: "/mnt/c/cmd.exe" if c == "cmd.exe" else None),
            mock.patch.object(_hub_model.subprocess, "run", return_value=mock.Mock(returncode=0)) as m_run,
        ):
            ok, msg = _hub_model.open_in_browser(html_file)
            self.assertTrue(ok)
            self.assertIn("Windows browser", msg)
            self.assertEqual(m_run.call_args[0][0][:4], ["cmd.exe", "/c", "start", ""])

        # Native Windows branch: os.startfile
        with (
            mock.patch.object(_hub_model, "is_wsl", return_value=False),
            mock.patch.object(_hub_model.os, "name", "nt"),
            mock.patch.object(_hub_model.os, "startfile", create=True) as m_start,
        ):
            ok, msg = _hub_model.open_in_browser(html_file)
            self.assertTrue(ok)
            self.assertIn("default browser", msg)
            m_start.assert_called_once()

        # Headless Linux fallback: prints http.server hint cleanly
        with (
            mock.patch.object(_hub_model, "is_wsl", return_value=False),
            mock.patch.object(_hub_model.os, "name", "posix"),
            mock.patch.object(_hub_model.sys, "platform", "linux"),
            mock.patch.dict(_hub_model.os.environ, {}, clear=True),
        ):
            ok, msg = _hub_model.open_in_browser(html_file)
            self.assertFalse(ok)
            self.assertIn("http.server", msg)

    def test_interactive_init_wizard_via_stdin(self) -> None:
        target = self.tmp / "wizard-repo"
        target.mkdir()
        answers = "\n".join([
            str(target),
            "wizard-app",
            "python",
            "zh",
            "api,worker",
            "api",
            "y",
            "n",
            "github",
            "",
        ])
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "hub.py"), "init", "--interactive"],
            input=answers,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        own = (target / "agent_hub" / "OWNERSHIP.yaml").read_text(encoding="utf-8")
        self.assertIn('project: "wizard-app"', own)
        self.assertIn('language: "zh"', own)
        self.assertTrue((target / ".github" / "workflows" / "agent-hub.yml").is_file())
        chk = _run_py(target / "agent_hub" / "scripts" / "check_hub_integrity.py", ["--hub", str(target / "agent_hub"), "--strict"])
        self.assertEqual(chk.returncode, 0, chk.stdout + chk.stderr)

    def test_cli_demo_and_dashboard_open_flags(self) -> None:
        hub_py = SCRIPTS_DIR / "hub.py"
        h_demo = _run_py(hub_py, ["demo", "--help"])
        h_dash = _run_py(hub_py, ["dashboard", "--help"])
        self.assertEqual(h_demo.returncode, 0)
        self.assertIn("--open", h_demo.stdout)
        self.assertEqual(h_dash.returncode, 0)
        self.assertIn("--open", h_dash.stdout)

    def test_bootstrapped_hub_contains_open_in_browser(self) -> None:
        repo = self._init_git_hub_repo()
        model_txt = (repo / "agent_hub" / "scripts" / "_hub_model.py").read_text(encoding="utf-8")
        self.assertIn("def open_in_browser", model_txt)
        self.assertIn("def is_wsl", model_txt)

    def test_init_creates_hub_gitignore_and_avoids_pycache_leak(self) -> None:
        repo = self.tmp / "py-repo"
        repo.mkdir()
        _git(repo, "init", "-b", "main")
        _git(repo, "config", "user.email", "test@example.com")
        _git(repo, "config", "user.name", "Tester")
        (repo / "src" / "alpha").mkdir(parents=True)
        (repo / "src" / "alpha" / "mod.py").write_text("VALUE = 1\n", encoding="utf-8")
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "init")

        init_args = [
            "--target", str(repo),
            "--project", "py-proj",
            "--modules", "alpha,beta",
            "--stack", "python",
            "--install-hook",
            "--module-me", "alpha",
        ]
        res = _run_py(SCRIPTS_DIR / "init_hub.py", init_args)
        self.assertEqual(res.returncode, 0, res.stderr)
        hub_gi = repo / "agent_hub" / ".gitignore"
        root_gi = repo / ".gitignore"
        self.assertTrue(hub_gi.is_file())
        self.assertIn("__pycache__/", hub_gi.read_text(encoding="utf-8"))
        self.assertTrue(root_gi.is_file())
        self.assertIn("__pycache__/", root_gi.read_text(encoding="utf-8"))
        self.assertFalse((repo / "agent_hub" / "scripts" / "__pycache__").exists())

        _git(repo, "add", "-A")
        _git(repo, "commit", "-m", "bootstrap hub")

        hub_py = repo / "agent_hub" / "scripts" / "hub.py"
        st = _run_py(hub_py, ["status", "--hub", "agent_hub"], cwd=repo)
        self.assertEqual(st.returncode, 0, st.stdout + st.stderr)
        wt = _run_py(hub_py, ["check", "--hub", "agent_hub", "--working-tree"], cwd=repo)
        self.assertEqual(wt.returncode, 0, wt.stdout + wt.stderr)
        self.assertIn("(0 entries)", wt.stdout)

        porcelain = subprocess.run(["git", "-C", str(repo), "status", "--porcelain"], capture_output=True, text=True).stdout.strip()
        self.assertEqual(porcelain, "")

        # Re-running init --force must not duplicate the root .gitignore marker block
        res2 = _run_py(SCRIPTS_DIR / "init_hub.py", init_args + ["--force"])
        self.assertEqual(res2.returncode, 0, res2.stderr)
        self.assertEqual(root_gi.read_text(encoding="utf-8").count("# <!-- agent-hub-python-ignore -->"), 1)

    def test_digest_sequential_section_numbering_and_closed_crs(self) -> None:
        import re

        repo = self._init_git_hub_repo()
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"

        def _headings(md_text: str) -> list[str]:
            return [line for line in md_text.splitlines() if re.match(r"^## \d+\. ", line)]

        # Fresh repo: no closed CRs, no shims -> 1..4 strictly sequential
        for lang in ("en", "zh"):
            out = self.tmp / f"fresh_{lang}.md"
            r = _run_py(hub_py, ["digest", "--hub", "agent_hub", "--lang", lang, "--out", str(out)], cwd=repo)
            self.assertEqual(r.returncode, 0, r.stderr)
            hs = _headings(out.read_text(encoding="utf-8"))
            self.assertEqual([h.split(".")[0] for h in hs], ["## 1", "## 2", "## 3", "## 4"])

        # Resolve one CR -> closed CR section appears, strictly 1..5
        _run_py(hub_py, ["cr", "new", "--hub", "agent_hub", "--from", "alpha", "--to", "beta", "--title", "Add retry", "--id", "CR-CLOSED-01"], cwd=repo)
        _run_py(hub_py, ["cr", "transition", "--hub", "agent_hub", "--id", "CR-CLOSED-01", "--status", "IMPLEMENTING"], cwd=repo)
        _run_py(hub_py, ["cr", "transition", "--hub", "agent_hub", "--id", "CR-CLOSED-01", "--status", "RESOLVED", "--commit", "abc12345"], cwd=repo)

        for lang, expected_title in (("en", "Recent Closed CRs"), ("zh", "近期已关闭 CR")):
            out = self.tmp / f"closed_{lang}.md"
            r = _run_py(hub_py, ["digest", "--hub", "agent_hub", "--lang", lang, "--out", str(out)], cwd=repo)
            self.assertEqual(r.returncode, 0, r.stderr)
            txt = out.read_text(encoding="utf-8")
            hs = _headings(txt)
            self.assertEqual([h.split(".")[0] for h in hs], ["## 1", "## 2", "## 3", "## 4", "## 5"])
            self.assertIn(expected_title, txt)
            self.assertIn("CR-CLOSED-01", txt)
            self.assertIn("abc12345", txt)

        # Register temporary shim -> strictly 1..6
        bs = _run_py(hub_py, ["board", "sync", "--hub", "agent_hub", "--module", "alpha", "--repo", ".", "--add-shim", "CR-CLOSED-01=src/alpha/shim.h"], cwd=repo)
        self.assertEqual(bs.returncode, 0, bs.stderr)
        dig = (repo / "agent_hub" / "board" / "DIGEST.md").read_text(encoding="utf-8")
        hs = _headings(dig)
        self.assertEqual([h.split(".")[0] for h in hs], ["## 1", "## 2", "## 3", "## 4", "## 5", "## 6"])


if __name__ == "__main__":
    unittest.main()
