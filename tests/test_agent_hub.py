#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-MITNC-1.0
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
    hooks_dir = repo / ".git" / "hooks"
    cmd = ["git", "-c", f"core.hooksPath={hooks_dir}", "-C", str(repo)] + list(args)
    proc = subprocess.run(cmd, capture_output=True, text=True)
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

        snap = load_hub_snapshot(HUB_ROOT / "examples" / "modular-service")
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
        self.assertEqual(_run_py(hub_py, ["digest", "--hub", str(HUB_ROOT / "examples" / "modular-service"), "--out", str(zh_dig)]).returncode, 0)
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
        self.assertIn("1.3.1", ver.stdout)
        for ex in ("fullstack-webapp", "modular-service"):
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
            "main",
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

    def test_zero_trailing_whitespace_in_digest_and_dashboard(self) -> None:
        repo = self._init_git_hub_repo()
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"
        dig_out = self.tmp / "dig.md"
        dash_out = self.tmp / "dash.html"
        self.assertEqual(_run_py(hub_py, ["digest", "--hub", "agent_hub", "--out", str(dig_out)], cwd=repo).returncode, 0)
        self.assertEqual(_run_py(hub_py, ["dashboard", "--hub", "agent_hub", "--out", str(dash_out)], cwd=repo).returncode, 0)
        for p in (dig_out, dash_out):
            for idx, line in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
                self.assertEqual(line, line.rstrip(), f"Trailing whitespace at {p.name}:{idx}: {line!r}")

    def test_gitignore_bytecode_ignored_and_dynamic_digest_sections(self) -> None:
        repo = self._init_git_hub_repo()
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"
        self.assertTrue((repo / "agent_hub" / ".gitignore").is_file())
        # __pycache__ noise must be ignored by check_ownership
        chk = _run_py(
            hub_py,
            [
                "check",
                "--hub",
                "agent_hub",
                "--module",
                "alpha",
                "--files",
                "src/alpha/a.h,src/beta/__pycache__/b.cpython-312.pyc,agent_hub/scripts/__pycache__/hub.cpython-312.pyc",
            ],
            cwd=repo,
        )
        self.assertEqual(chk.returncode, 0, chk.stdout + chk.stderr)
        self.assertNotIn("[VIOLATION]", chk.stdout)
        # Dynamic sequential section numbers + Recent Closed CRs when no shims exist
        _run_py(hub_py, ["cr", "new", "--hub", "agent_hub", "--from", "alpha", "--to", "beta", "--title", "Done CR", "--id", "CR-DONE-1"], cwd=repo)
        _run_py(hub_py, ["cr", "transition", "--hub", "agent_hub", "--id", "CR-DONE-1", "--status", "IMPLEMENTING"], cwd=repo)
        _run_py(hub_py, ["cr", "transition", "--hub", "agent_hub", "--id", "CR-DONE-1", "--status", "RESOLVED", "--commit", "cafe1234"], cwd=repo)
        dig = (repo / "agent_hub" / "board" / "DIGEST.md").read_text(encoding="utf-8")
        self.assertIn("## 1. ", dig)
        self.assertIn("## 2. ", dig)
        self.assertIn("## 3. ", dig)
        self.assertIn("## 4. Recent Closed CRs", dig)
        self.assertIn("## 5. Architecture Decision Records", dig)
        self.assertIn("CR-DONE-1", dig)

    def test_base_branch_scope_split_and_contract_bump_missing(self) -> None:
        import json

        repo = self.tmp / "base-repo"
        repo.mkdir()
        _git(repo, "init", "-b", "dev_v2")
        _git(repo, "config", "user.email", "t@example.com")
        _git(repo, "config", "user.name", "Tester")
        (repo / "src" / "alpha").mkdir(parents=True)
        (repo / "src" / "beta").mkdir(parents=True)
        (repo / "src" / "contracts").mkdir(parents=True)
        (repo / "src" / "alpha" / "a.h").write_text("int a();\n", encoding="utf-8")
        (repo / "src" / "beta" / "b.h").write_text("int b();\n", encoding="utf-8")
        (repo / "src" / "contracts" / "core_contracts.h").write_text("struct S {};\n", encoding="utf-8")
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "init")
        init_res = _run_py(
            SCRIPTS_DIR / "init_hub.py",
            ["--target", str(repo), "--project", "base-proj", "--modules", "alpha,beta", "--base-branch", "dev_v2", "--module-me", "alpha"],
        )
        self.assertEqual(init_res.returncode, 0, init_res.stderr)
        own = (repo / "agent_hub" / "OWNERSHIP.yaml").read_text(encoding="utf-8")
        self.assertIn('default_base_branch: "dev_v2"', own)
        # Mixed alpha + beta + contract without REGISTRY.yaml
        chk = _run_py(
            repo / "agent_hub" / "scripts" / "hub.py",
            [
                "check",
                "--hub",
                "agent_hub",
                "--module",
                "alpha",
                "--files",
                "src/alpha/a.h,src/beta/b.h,src/contracts/core_contracts.h",
                "--json",
            ],
            cwd=repo,
        )
        self.assertEqual(chk.returncode, 1)
        data = json.loads(chk.stdout)
        self.assertTrue(data["ownership"]["contract_bump_missing"])
        self.assertEqual(data["ownership"]["scope_split_suggested"], ["beta"])

    def test_verify_command_dry_run_pass_and_fail(self) -> None:
        import json

        repo = self._init_git_hub_repo()
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"
        reg = repo / "agent_hub" / "contracts" / "REGISTRY.yaml"
        txt = reg.read_text(encoding="utf-8").replace(
            'verify_cmd: ""',
            f'verify_cmd: "{sys.executable} -c \\"print(123)\\""',
        )
        reg.write_text(txt, encoding="utf-8")
        dry = _run_py(hub_py, ["verify", "--hub", "agent_hub", "--dry-run", "--json"], cwd=repo)
        self.assertEqual(dry.returncode, 0, dry.stderr)
        self.assertEqual(json.loads(dry.stdout)["results"][0]["status"], "DRY_RUN")
        ok = _run_py(hub_py, ["verify", "--hub", "agent_hub", "--json"], cwd=repo)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertEqual(json.loads(ok.stdout)["results"][0]["status"], "PASS")
        # Failing verify_cmd
        reg.write_text(
            reg.read_text(encoding="utf-8").replace("print(123)", "import sys; sys.exit(3)"),
            encoding="utf-8",
        )
        bad = _run_py(hub_py, ["verify", "--hub", "agent_hub", "--json"], cwd=repo)
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(json.loads(bad.stdout)["results"][0]["status"], "FAIL")

    def test_upstream_check_ok_and_drift(self) -> None:
        import json

        repo = self._init_git_hub_repo()
        sib = self.tmp / "sibling-lib"
        sib.mkdir()
        _git(sib, "init", "-b", "main")
        _git(sib, "config", "user.email", "t@example.com")
        _git(sib, "config", "user.name", "Tester")
        (sib / "abi.h").write_text("#define MAX_ITEMS 20\n", encoding="utf-8")
        _git(sib, "add", ".")
        _git(sib, "commit", "-m", "abi v1")
        pin = subprocess.run(["git", "-C", str(sib), "rev-parse", "--short=8", "HEAD"], capture_output=True, text=True).stdout.strip()

        reg = repo / "agent_hub" / "contracts" / "REGISTRY.yaml"
        reg.write_text(
            f'version: "1"\nupstream_repos:\n  sibling_lib:\n    path: "../sibling-lib"\n    pinned_sha: "{pin}"\n    notes: "ABI pin"\n'
            + reg.read_text(encoding="utf-8").replace('version: "1"\n', "", 1),
            encoding="utf-8",
        )
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"
        ok = _run_py(hub_py, ["upstream", "check", "--hub", "agent_hub", "--repo", ".", "--json"], cwd=repo)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertEqual(json.loads(ok.stdout)["upstream"][0]["status"], "OK")

        # Advance sibling HEAD -> UPSTREAM_DRIFT
        (sib / "abi.h").write_text("#define MAX_ITEMS 24\n", encoding="utf-8")
        _git(sib, "add", ".")
        _git(sib, "commit", "-m", "abi v2")
        drift = _run_py(hub_py, ["upstream", "check", "--hub", "agent_hub", "--repo", ".", "--json"], cwd=repo)
        self.assertEqual(drift.returncode, 1)
        self.assertEqual(json.loads(drift.stdout)["upstream"][0]["status"], "UPSTREAM_DRIFT")

    def test_adr_supersede_and_stacked_pr_verification_warnings(self) -> None:
        repo = self._init_git_hub_repo()
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"
        # ADR-0001 ACCEPTED, then ADR-0002 ACCEPTED --supersedes ADR-0001 auto-marks ADR-0001 SUPERSEDED
        _run_py(hub_py, ["adr", "new", "--hub", "agent_hub", "--title", "Old design", "--status", "ACCEPTED"], cwd=repo)
        _run_py(hub_py, ["adr", "new", "--hub", "agent_hub", "--title", "New design", "--status", "ACCEPTED", "--supersedes", "ADR-0001"], cwd=repo)
        adr1_files = list((repo / "agent_hub" / "decisions").glob("ADR-0001*.md"))
        fm1, _ = load_frontmatter(adr1_files[0])
        self.assertEqual(fm1["status"], "SUPERSEDED")

        # Manually revert ADR-0001 to ACCEPTED -> triggers ADR_SUPERSEDE_DRIFT
        fm1["status"] = "ACCEPTED"
        write_frontmatter(adr1_files[0], fm1, "# Old")
        # Record strip commit + stale verification while READY_FOR_MERGE
        _run_py(
            hub_py,
            [
                "board",
                "sync",
                "--hub",
                "agent_hub",
                "--module",
                "alpha",
                "--repo",
                ".",
                "--status",
                "READY_FOR_MERGE",
                "--stacked-on",
                "feat/base",
                "--add-strip-commit",
                "deadbeef=temp baseline",
                "--verify-profiles",
                "unit,integration",
                "--verify-status",
                "FAIL",
            ],
            cwd=repo,
        )
        chk = _run_py(hub_py, ["check", "--hub", "agent_hub"], cwd=repo)
        self.assertEqual(chk.returncode, 0)
        self.assertIn("ADR_SUPERSEDE_DRIFT", chk.stdout)
        self.assertIn("STRIP_REQUIRED", chk.stdout)
        self.assertIn("VERIFICATION_STALE", chk.stdout)

        # PR brief flags target branch mismatch and strip_before_merge commits
        brief = _run_py(
            hub_py,
            ["pr-brief", "--hub", "agent_hub", "--module", "alpha", "--target-branch", "wrong-branch"],
            cwd=repo,
        )
        self.assertEqual(brief.returncode, 0, brief.stderr)
        self.assertIn("TARGET BRANCH MISMATCH", brief.stdout)
        self.assertIn("MUST REBASE `--onto` TO STRIP", brief.stdout)
        self.assertIn("deadbeef", brief.stdout)

    def test_skill_package_and_installation(self) -> None:
        skill_root = HUB_ROOT / "skills" / "agent-hub"
        skill_md = skill_root / "SKILL.md"
        self.assertTrue(skill_md.is_file())
        fm, _ = load_frontmatter(skill_md)
        self.assertEqual(fm.get("name"), "agent-hub")
        self.assertTrue(str(fm.get("description", "")).strip())
        self.assertTrue((skill_root / "references" / "cli-reference.md").is_file())
        self.assertTrue((skill_root / "references" / "collaboration-playbook.md").is_file())
        for p in sorted(skill_root.rglob("*.md")):
            for idx, line in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
                self.assertEqual(line, line.rstrip(), f"Trailing whitespace at {p.name}:{idx}")

        # --install-ide-rules automatically installs both skill locations and doctor reports OK
        repo = self._init_git_hub_repo()
        self.assertTrue((repo / ".agents" / "skills" / "agent-hub" / "SKILL.md").is_file())
        self.assertTrue((repo / ".claude" / "skills" / "agent-hub" / "SKILL.md").is_file())
        doc = _run_py(repo / "agent_hub" / "scripts" / "hub.py", ["doctor", "--hub", "agent_hub", "--repo", "."], cwd=repo)
        self.assertEqual(doc.returncode, 0, doc.stdout + doc.stderr)
        self.assertIn("[OK] agent_skill:", doc.stdout)

        # Standalone --install-skill with custom --hub-name rewrites paths without creating CLAUDE.md
        solo = self.tmp / "skill-only-repo"
        solo.mkdir()
        res = _run_py(
            SCRIPTS_DIR / "init_hub.py",
            [
                "--target",
                str(solo),
                "--project",
                "solo-proj",
                "--modules",
                "api,worker",
                "--hub-name",
                ".agent_hub",
                "--install-skill",
            ],
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        installed_skill = (solo / ".agents" / "skills" / "agent-hub" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(".agent_hub/scripts/hub.py", installed_skill)
        self.assertFalse((solo / "CLAUDE.md").exists())

    def test_handoff_up_to_date_and_full_three_zone_brief(self) -> None:
        import json

        repo = self._init_git_hub_repo()
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"

        # Fresh repo: auto-detects alpha from git config agent.module -> UP_TO_DATE
        up = _run_py(hub_py, ["handoff", "--hub", "agent_hub", "--repo", "."], cwd=repo)
        self.assertEqual(up.returncode, 0, up.stdout + up.stderr)
        self.assertIn("UP_TO_DATE", up.stdout)
        up_j = _run_py(hub_py, ["handoff", "--hub", "agent_hub", "--repo", ".", "--json"], cwd=repo)
        self.assertEqual(up_j.returncode, 0, up_j.stderr)
        up_data = json.loads(up_j.stdout)
        self.assertEqual(up_data["status"], "UP_TO_DATE")
        self.assertEqual(up_data["pending_count"], 0)

        # Build a rich handoff scenario: CR resolved with real note & real AC + shim + strip commit + drift + ADR
        cr = _run_py(
            hub_py,
            [
                "cr", "new", "--hub", "agent_hub",
                "--from", "alpha", "--to", "beta",
                "--id", "CR-HO-01",
                "--contract", "core-contracts",
                "--title", "Add retry counter",
            ],
            cwd=repo,
        )
        self.assertEqual(cr.returncode, 0, cr.stderr)
        cr_file = next((repo / "agent_hub" / "rfc").glob("CR-HO-01*.md"))
        cr_text = cr_file.read_text(encoding="utf-8").replace(
            "- [ ] Target module tests and `check_hub_integrity.py` pass.",
            "- [ ] Return deep-copied records and reject negative max_retries.",
        )
        cr_file.write_text(cr_text, encoding="utf-8")

        adr = _run_py(
            hub_py,
            ["adr", "new", "--hub", "agent_hub", "--title", "Retry ownership rule", "--modules", "alpha,beta", "--status", "ACCEPTED"],
            cwd=repo,
        )
        self.assertEqual(adr.returncode, 0, adr.stderr)

        bs = _run_py(
            hub_py,
            [
                "board", "sync", "--hub", "agent_hub", "--module", "alpha", "--repo", ".",
                "--status", "BLOCKED",
                "--add-blocker", "CR-HO-01",
                "--add-shim", "CR-HO-01=src/alpha/shim.h",
                "--add-strip-commit", "cafe1234=temp-base",
            ],
            cwd=repo,
        )
        self.assertEqual(bs.returncode, 0, bs.stderr)

        bump = _run_py(hub_py, ["contract", "bump", "--hub", "agent_hub", "--id", "core-contracts", "--version", "1.1.0"], cwd=repo)
        self.assertEqual(bump.returncode, 0, bump.stderr)

        _run_py(hub_py, ["cr", "transition", "--hub", "agent_hub", "--id", "CR-HO-01", "--status", "IMPLEMENTING"], cwd=repo)
        res = _run_py(
            hub_py,
            [
                "cr", "transition", "--hub", "agent_hub", "--id", "CR-HO-01",
                "--status", "RESOLVED", "--commit", "1234abcd",
                "--note", "Implemented retry counter with deepcopy isolation",
            ],
            cwd=repo,
        )
        self.assertEqual(res.returncode, 0, res.stderr)

        ho = _run_py(hub_py, ["handoff", "--hub", "agent_hub", "--to", "alpha"], cwd=repo)
        self.assertEqual(ho.returncode, 0, ho.stdout + ho.stderr)
        out_lines = ho.stdout.splitlines()
        self.assertLessEqual(len(out_lines), 45, ho.stdout)
        for idx, line in enumerate(out_lines, start=1):
            self.assertEqual(line, line.rstrip(), f"Trailing whitespace at line {idx}: {line!r}")

        self.assertIn("Write ONLY:", ho.stdout)
        self.assertIn("pause and confirm with the user", ho.stdout)
        self.assertIn("## Checklist (complete ALL before finishing)", ho.stdout)
        self.assertIn("[CLEANUP_DUE]", ho.stdout)
        self.assertIn("[STRIP_REQUIRED]", ho.stdout)
        self.assertIn("[NEEDS_SYNC]", ho.stdout)
        self.assertIn("[CLOSEOUT]", ho.stdout)
        self.assertIn("Implemented retry counter with deepcopy isolation", ho.stdout)
        self.assertIn("Return deep-copied records and reject negative max_retries.", ho.stdout)
        self.assertIn("ADR-0001", ho.stdout)
        self.assertNotIn("[NO_RESOLUTION_NOTE]", ho.stdout)
        self.assertNotIn("[TEMPLATE_AC]", ho.stdout)
        self.assertIn("--contract core-contracts=1.1.0", ho.stdout)
        self.assertIn("--remove-shim CR-HO-01", ho.stdout)
        self.assertIn("--clear-strip-commits", ho.stdout)
        self.assertIn("--clear-blockers", ho.stdout)
        self.assertIn("check --module alpha --git-base auto", ho.stdout)

        ho_j = _run_py(hub_py, ["handoff", "--hub", "agent_hub", "--to", "alpha", "--json"], cwd=repo)
        self.assertEqual(ho_j.returncode, 0, ho_j.stderr)
        data = json.loads(ho_j.stdout)
        self.assertEqual(data["status"], "PENDING")
        self.assertEqual(data["unresolved_blockers"], [])
        self.assertFalse(data["context_crs"][0]["note_missing"])
        self.assertFalse(data["context_crs"][0]["ac_is_template"])

    def test_handoff_missing_note_and_partial_blocker_safety(self) -> None:
        repo = self._init_git_hub_repo()
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"

        _run_py(hub_py, ["cr", "new", "--hub", "agent_hub", "--from", "alpha", "--to", "beta", "--id", "CR-DONE-01", "--title", "Done vaguely"], cwd=repo)
        _run_py(hub_py, ["cr", "new", "--hub", "agent_hub", "--from", "alpha", "--to", "beta", "--id", "CR-STILL-OPEN", "--title", "Still pending"], cwd=repo)
        _run_py(hub_py, ["cr", "transition", "--hub", "agent_hub", "--id", "CR-DONE-01", "--status", "IMPLEMENTING"], cwd=repo)
        _run_py(hub_py, ["cr", "transition", "--hub", "agent_hub", "--id", "CR-DONE-01", "--status", "RESOLVED", "--commit", "dead9999", "--note", "done"], cwd=repo)

        bs = _run_py(
            hub_py,
            [
                "board", "sync", "--hub", "agent_hub", "--module", "alpha", "--repo", ".",
                "--status", "BLOCKED",
                "--add-blocker", "CR-DONE-01",
                "--add-blocker", "CR-STILL-OPEN",
            ],
            cwd=repo,
        )
        self.assertEqual(bs.returncode, 0, bs.stderr)

        ho = _run_py(hub_py, ["handoff", "--hub", "agent_hub", "--module", "alpha"], cwd=repo)
        self.assertEqual(ho.returncode, 0, ho.stdout + ho.stderr)
        self.assertIn("[NO_RESOLUTION_NOTE]", ho.stdout)
        self.assertIn("git show --stat dead9999", ho.stdout)
        self.assertIn("[TEMPLATE_AC]", ho.stdout)
        self.assertIn("# Note: --clear-blockers omitted; unresolved blockers remain: CR-STILL-OPEN", ho.stdout)
        sync_lines = [ln for ln in ho.stdout.splitlines() if "board sync --module alpha" in ln]
        self.assertEqual(len(sync_lines), 1)
        self.assertNotIn("--clear-blockers", sync_lines[0])
        self.assertIn("--remove-blocker CR-DONE-01", sync_lines[0])

        # Verify surgical --remove-blocker keeps CR-STILL-OPEN intact
        rm = _run_py(hub_py, ["board", "sync", "--hub", "agent_hub", "--module", "alpha", "--repo", ".", "--remove-blocker", "CR-DONE-01"], cwd=repo)
        self.assertEqual(rm.returncode, 0, rm.stderr)
        from _hub_parser import load_yaml_file
        board_alpha = load_yaml_file(repo / "agent_hub" / "board" / "alpha.yaml")
        self.assertEqual(board_alpha.get("blockers"), ["CR-STILL-OPEN"])

    def test_check_git_base_warns_on_uncommitted_changes_zero_noise_when_clean(self) -> None:
        import json

        repo = self._init_git_hub_repo()
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"
        _git(repo, "checkout", "-b", "feat/alpha-wt-hint")

        # Clean working tree identical to main: silent (zero noise)
        clean = _run_py(hub_py, ["check", "--hub", "agent_hub", "--module", "alpha", "--git-base", "main"], cwd=repo)
        self.assertEqual(clean.returncode, 0, clean.stdout + clean.stderr)
        self.assertNotIn("[UNCOMMITTED_CHANGES_NOT_CHECKED]", clean.stdout)
        clean_j = _run_py(hub_py, ["check", "--hub", "agent_hub", "--module", "alpha", "--git-base", "main", "--json"], cwd=repo)
        self.assertEqual(json.loads(clean_j.stdout)["ownership"]["uncommitted_working_tree_count"], 0)

        # Uncommitted change with 0 committed entries: warns without failing
        dirty_file = repo / "src" / "alpha" / "dirty.h"
        dirty_file.write_text("int dirty();\n", encoding="utf-8")
        warn = _run_py(hub_py, ["check", "--hub", "agent_hub", "--module", "alpha", "--git-base", "main"], cwd=repo)
        self.assertEqual(warn.returncode, 0, warn.stdout + warn.stderr)
        self.assertIn("[UNCOMMITTED_CHANGES_NOT_CHECKED]", warn.stdout)
        self.assertIn("--working-tree", warn.stdout)
        warn_j = _run_py(hub_py, ["check", "--hub", "agent_hub", "--module", "alpha", "--git-base", "main", "--json"], cwd=repo)
        self.assertEqual(json.loads(warn_j.stdout)["ownership"]["uncommitted_working_tree_count"], 1)

        # Once committed, --git-base sees 1 entry and stays silent
        _git(repo, "add", "src/alpha/dirty.h")
        _git(repo, "commit", "-m", "commit dirty.h")
        after = _run_py(hub_py, ["check", "--hub", "agent_hub", "--module", "alpha", "--git-base", "main"], cwd=repo)
        self.assertEqual(after.returncode, 0, after.stdout + after.stderr)
        self.assertNotIn("[UNCOMMITTED_CHANGES_NOT_CHECKED]", after.stdout)
        self.assertIn("(1 entries)", after.stdout)

    def test_contract_bump_registry_yaml_not_blocked_as_violation(self) -> None:
        repo = self._init_git_hub_repo()
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"
        _git(repo, "checkout", "-b", "feat/alpha-contract-bump")
        (repo / "src" / "contracts" / "core_contracts.h").write_text("struct S { int x; };\n", encoding="utf-8")
        bump = _run_py(hub_py, ["contract", "bump", "--hub", "agent_hub", "--id", "core-contracts", "--version", "1.1.0"], cwd=repo)
        self.assertEqual(bump.returncode, 0, bump.stderr)
        _git(repo, "add", "src/contracts/core_contracts.h", "agent_hub/contracts/REGISTRY.yaml", "agent_hub/board/DIGEST.md")
        _git(repo, "commit", "-m", "bump contract to 1.1.0")

        chk = _run_py(hub_py, ["check", "--hub", "agent_hub", "--module", "alpha", "--git-base", "main"], cwd=repo)
        self.assertEqual(chk.returncode, 0, chk.stdout + chk.stderr)
        self.assertIn("[CONTRACT_APPROVAL_REQUIRED]", chk.stdout)
        self.assertIn("agent_hub/contracts/REGISTRY.yaml", chk.stdout)
        self.assertNotIn("[VIOLATION]", chk.stdout)
        self.assertNotIn("[CONTRACT_BUMP_MISSING]", chk.stdout)

        strict = _run_py(hub_py, ["check", "--hub", "agent_hub", "--module", "alpha", "--git-base", "main", "--strict-contracts"], cwd=repo)
        self.assertEqual(strict.returncode, 1)
        self.assertIn("[CONTRACT_APPROVAL_REQUIRED]", strict.stdout)

    def test_duplicate_adr_id_rejected_and_detected_by_check(self) -> None:
        repo = self._init_git_hub_repo()
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"
        a1 = _run_py(hub_py, ["adr", "new", "--hub", "agent_hub", "--title", "First ADR", "--status", "ACCEPTED", "--id", "ADR-0099"], cwd=repo)
        self.assertEqual(a1.returncode, 0, a1.stderr)
        a2 = _run_py(hub_py, ["adr", "new", "--hub", "agent_hub", "--title", "Dup ADR", "--status", "DEPRECATED", "--id", "ADR-0099"], cwd=repo)
        self.assertEqual(a2.returncode, 1)
        self.assertIn("already exists", a2.stderr)

        # Manually planted duplicate ADR file must fail integrity check
        dup_file = repo / "agent_hub" / "decisions" / "ADR-0099-planted.md"
        write_frontmatter(dup_file, {"id": "ADR-0099", "title": "Planted", "status": "PROPOSED"}, "# Planted\n")
        chk = _run_py(repo / "agent_hub" / "scripts" / "check_hub_integrity.py", ["--hub", "agent_hub"], cwd=repo)
        self.assertEqual(chk.returncode, 1)
        self.assertIn("Duplicate ADR id 'ADR-0099'", chk.stdout)

    def test_strict_semver_and_yaml_roundtrip_and_malformed_rejection(self) -> None:
        from _hub_parser import HubParseError, parse_semver

        for bad in ("01.2.3", "1.02.3", "1.2.03", "١.٢.٣", "¹.².³", "v1.2.3", "1.2", "-1.0.0"):
            self.assertIsNone(parse_semver(bad), f"Expected None for invalid semver {bad!r}")
        self.assertEqual(parse_semver("0.0.0"), (0, 0, 0))
        self.assertEqual(parse_semver("1.10.2"), (1, 10, 2))

        tricky = {
            'with "quote"': "val1",
            "with 'single'": "val2",
            r"with \backslash": r"a\b",
            "multiline": "line1\nline2\tindented\r\nend",
            "": "empty-key",
        }
        self.assertEqual(parse_yaml_text(dump_yaml(tricky)), tricky)

        for malformed in ('a: "hello', "a: 'hello", "a: [1, 2, 3", 'a: "ok" garbage', 'a: ["unclosed]'):
            with self.assertRaises(HubParseError, msg=f"Expected HubParseError for {malformed!r}"):
                parse_yaml_text(malformed)

    def test_dotfile_normalization_traversal_verify_and_csv_remove_blocker(self) -> None:
        from _hub_model import load_hub_snapshot, safe_resolve_under
        from _hub_parser import glob_match, load_yaml_file
        from check_ownership import _normalize

        self.assertEqual(_normalize(".github/workflows/ci.yml"), ".github/workflows/ci.yml")
        self.assertEqual(_normalize("./.agent_hub/OWNERSHIP.yaml"), ".agent_hub/OWNERSHIP.yaml")
        self.assertEqual(_normalize("dir/file "), "dir/file ")
        self.assertFalse(glob_match(".env", "env"))
        self.assertFalse(glob_match(".github/ci.yml", "github/**"))
        self.assertTrue(glob_match("./src/alpha/a.h", "src/alpha/**"))

        with self.assertRaises(ValueError):
            safe_resolve_under(self.tmp, r"..\secret.yaml")
        with self.assertRaises(ValueError):
            safe_resolve_under(self.tmp, "/etc/passwd")

        for bad_root in ("/etc", r"..\escape"):
            bad_hub = self.tmp / f"bad_hr_{abs(hash(bad_root))}"
            (bad_hub / "contracts").mkdir(parents=True)
            (bad_hub / "OWNERSHIP.yaml").write_text(
                f'version: "1"\nproject: "bad"\nhub_root: "{bad_root.replace(chr(92), chr(92)*2)}"\n'
                'modules:\n  a:\n    agent_id: "a"\n    owners: ["@a"]\n    write_paths: ["src/a/**"]\n    board_file: "board/a.yaml"\n',
                encoding="utf-8",
            )
            (bad_hub / "contracts" / "REGISTRY.yaml").write_text('version: "1"\ncontracts: {}\n', encoding="utf-8")
            snap = load_hub_snapshot(bad_hub)
            self.assertTrue(any("hub_root" in e for e in snap.errors), snap.errors)

        repo = self._init_git_hub_repo()
        hub_py = repo / "agent_hub" / "scripts" / "hub.py"
        vm = _run_py(hub_py, ["verify", "--hub", "agent_hub", "--repo", ".", "--module", "ghost"], cwd=repo)
        self.assertEqual(vm.returncode, 2)
        vc = _run_py(hub_py, ["verify", "--hub", "agent_hub", "--repo", ".", "--contract", "ghost"], cwd=repo)
        self.assertEqual(vc.returncode, 2)

        _run_py(hub_py, ["board", "sync", "--hub", "agent_hub", "--module", "alpha", "--repo", ".", "--add-blocker", "B1", "--add-blocker", "B2", "--add-blocker", "B3"], cwd=repo)
        rm = _run_py(hub_py, ["board", "sync", "--hub", "agent_hub", "--module", "alpha", "--repo", ".", "--remove-blocker", "B1,B2"], cwd=repo)
        self.assertEqual(rm.returncode, 0, rm.stderr)
        self.assertEqual(load_yaml_file(repo / "agent_hub" / "board" / "alpha.yaml").get("blockers"), ["B3"])

    def test_handoff_bilingual_zh_and_chinese_cr_sections(self) -> None:
        import json

        hub_py = SCRIPTS_DIR / "hub.py"
        ex_hub = str(HUB_ROOT / "examples" / "modular-service")

        # Auto-inherits language: "zh" from examples/modular-service/OWNERSHIP.yaml
        zh = _run_py(hub_py, ["handoff", "--hub", ex_hub, "--to", "billing"])
        self.assertEqual(zh.returncode, 0, zh.stdout + zh.stderr)
        for idx, line in enumerate(zh.stdout.splitlines(), start=1):
            self.assertEqual(line, line.rstrip(), f"Trailing whitespace at line {idx}: {line!r}")
        self.assertIn("# 交接单（Handoff）: billing", zh.stdout)
        self.assertIn("## 待办清单（收尾前全部完成）", zh.stdout)
        self.assertIn("## 上下文与上游备注", zh.stdout)
        self.assertIn("## 建议收尾命令（若范围有变请自行微调）", zh.stdout)
        self.assertIn("仅允许修改:", zh.stdout)
        self.assertIn("若用户口头要求与下方 CR/契约/ADR 冲突", zh.stdout)
        self.assertIn("验收标准:", zh.stdout)
        self.assertIn("Schema 校验测试", zh.stdout)
        self.assertNotIn("[TEMPLATE_AC]", zh.stdout)
        self.assertNotIn("--clear-blockers", [ln for ln in zh.stdout.splitlines() if "board sync" in ln][0])

        # --lang en overrides output language while still extracting Chinese CR Acceptance Criteria
        en = _run_py(hub_py, ["handoff", "--hub", ex_hub, "--to", "billing", "--lang", "en"])
        self.assertEqual(en.returncode, 0, en.stdout + en.stderr)
        self.assertIn("# Handoff: billing", en.stdout)
        self.assertIn("## Checklist (complete ALL before finishing)", en.stdout)
        self.assertIn("Schema 校验测试", en.stdout)
        self.assertNotIn("[TEMPLATE_AC]", en.stdout)

        # Clean module with --lang zh outputs localized UP_TO_DATE and JSON language="zh"
        clean_zh = _run_py(hub_py, ["handoff", "--hub", ex_hub, "--to", "gateway", "--lang", "zh"])
        self.assertEqual(clean_zh.returncode, 0, clean_zh.stderr)
        self.assertIn("UP_TO_DATE: 模块 'gateway' 当前无待处理交接项。", clean_zh.stdout)
        clean_j = _run_py(hub_py, ["handoff", "--hub", ex_hub, "--to", "gateway", "--lang", "zh", "--json"])
        self.assertEqual(clean_j.returncode, 0, clean_j.stderr)
        self.assertEqual(json.loads(clean_j.stdout)["language"], "zh")


if __name__ == "__main__":
    unittest.main()
