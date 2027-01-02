#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Unified domain model, path-safety helpers, and single-pass loader for Agent Hub."""

from __future__ import annotations

import os
import platform
import re
import shutil
import subprocess
import sys
import webbrowser
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from _hub_parser import (
    HubParseError,
    VALID_ADR_STATUS,
    VALID_BOARD_STATUS,
    VALID_CR_STATUS,
    VALID_PRIORITIES,
    load_frontmatter,
    load_yaml_file,
    parse_semver,
)

HUB_VERSION = "1.3.1"
PRIORITY_RANK = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}


def is_wsl() -> bool:
    """Detect whether Python is running inside Windows Subsystem for Linux (WSL)."""
    if os.environ.get("WSL_DISTRO_NAME") or os.environ.get("WSL_INTEROP"):
        return True
    try:
        rel = platform.release().lower()
    except Exception:
        return False
    return "microsoft" in rel or "wsl" in rel


def to_windows_path(path: Path) -> Optional[str]:
    """Convert a path to a Windows path when running on Windows or WSL."""
    resolved = str(path.resolve())
    if os.name == "nt":
        return resolved
    if is_wsl() and shutil.which("wslpath"):
        proc = subprocess.run(["wslpath", "-w", resolved], capture_output=True, text=True)
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    return None


def open_in_browser(path: Path) -> Tuple[bool, str]:
    """Open a local HTML file in the system browser across WSL, Windows, macOS, and Linux."""
    resolved = path.resolve()
    if is_wsl():
        win_path = to_windows_path(resolved)
        if win_path:
            if shutil.which("cmd.exe"):
                try:
                    safe_win = win_path
                    for ch in ("^", "&", "|", "<", ">", "%"):
                        safe_win = safe_win.replace(ch, f"^{ch}")
                    proc = subprocess.run(["cmd.exe", "/c", "start", "", safe_win], capture_output=True, text=True)
                    if proc.returncode == 0:
                        return True, f"Opened in Windows browser: {win_path}"
                except OSError:
                    pass
            if shutil.which("powershell.exe"):
                escaped = win_path.replace("'", "''")
                try:
                    proc = subprocess.run(
                        ["powershell.exe", "-NoProfile", "-Command", f"Start-Process '{escaped}'"],
                        capture_output=True,
                        text=True,
                    )
                    if proc.returncode == 0:
                        return True, f"Opened in Windows browser: {win_path}"
                except OSError:
                    pass
        return (
            False,
            f"WSL browser auto-open unavailable. Open manually: {win_path or resolved} "
            f"or run: python3 -m http.server 8765 -d {resolved.parent}",
        )

    if os.name == "nt":
        try:
            os.startfile(str(resolved))  # type: ignore[attr-defined]
            return True, f"Opened in default browser: {resolved}"
        except Exception:
            if webbrowser.open(resolved.as_uri()):
                return True, f"Opened in browser: {resolved}"
        return False, f"Could not auto-open browser. Open manually: {resolved}"

    if sys.platform == "darwin":
        if shutil.which("open"):
            proc = subprocess.run(["open", str(resolved)], capture_output=True, text=True)
            if proc.returncode == 0:
                return True, f"Opened in macOS browser: {resolved}"
        if webbrowser.open(resolved.as_uri()):
            return True, f"Opened in browser: {resolved}"
        return False, f"Could not auto-open browser. Open manually: {resolved}"

    # Linux / POSIX
    if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
        if shutil.which("xdg-open"):
            try:
                subprocess.Popen(
                    ["xdg-open", str(resolved)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                return True, f"Opened with xdg-open: {resolved}"
            except OSError:
                pass
        if webbrowser.open(resolved.as_uri()):
            return True, f"Opened in browser: {resolved}"

    return (
        False,
        f"Headless environment detected. Serve via: python3 -m http.server 8765 -d {resolved.parent} "
        f"and open http://localhost:8765/{resolved.name}",
    )

_ANSI = {
    "reset": "\033[0m",
    "bold": "\033[1m",
    "red": "\033[31m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "cyan": "\033[36m",
    "dim": "\033[2m",
}


def style(text: str, color: str) -> str:
    """Apply ANSI color only on interactive terminals unless NO_COLOR is set."""
    if os.environ.get("NO_COLOR") or not sys.stdout.isatty():
        return text
    code = _ANSI.get(color, "")
    return f"{code}{text}{_ANSI['reset']}" if code else text


def safe_resolve_under(base: Path, rel: str) -> Path:
    """Resolve a relative path and reject path traversal outside base."""
    resolved_base = base.resolve()
    norm = rel.replace("\\", "/")
    if norm.startswith("/") or re.match(r"^[A-Za-z]:", norm) or ".." in norm.split("/"):
        raise ValueError(f"Path traversal detected: '{rel}' escapes '{resolved_base}'")
    candidate = (resolved_base / norm).resolve()
    try:
        candidate.relative_to(resolved_base)
    except ValueError as exc:
        raise ValueError(f"Path traversal detected: '{rel}' escapes '{resolved_base}'") from exc
    return candidate


def resolve_hub_dir(explicit: str | None = None, start: Path | None = None) -> Path:
    """Return explicit hub directory or auto-discover agent_hub/.agent_hub walking upward."""
    if explicit:
        return Path(explicit).resolve()
    cur = (start or Path.cwd()).resolve()
    for directory in (cur, *cur.parents):
        for candidate_name in ("agent_hub", ".agent_hub"):
            cand = directory / candidate_name
            if (cand / "OWNERSHIP.yaml").is_file():
                return cand
    return (cur / "agent_hub").resolve()


@dataclass(frozen=True)
class ContractSpec:
    id: str
    current_version: str
    owner: str
    files: List[str]
    consumers: List[str]
    summary: str = ""
    verify_cmd: str = ""
    updated_at: str = ""
    linked_docs: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class UpstreamRepoPin:
    name: str
    path: str
    pinned_sha: str
    notes: str = ""


@dataclass(frozen=True)
class ContractDrift:
    module: str
    contract_id: str
    adapted_version: str
    current_version: str


@dataclass(frozen=True)
class CrRecord:
    id: str
    title: str
    status: str
    priority: str
    from_module: str
    to_module: str
    file_name: str
    related_contract: str = ""
    resolution_commit: str = ""
    target_files: List[str] = field(default_factory=list)
    created_at: str = ""
    updated_at: str = ""


@dataclass(frozen=True)
class AdrRecord:
    id: str
    title: str
    status: str
    file_name: str
    affected_modules: List[str] = field(default_factory=list)
    owners: List[str] = field(default_factory=list)
    supersedes: str = ""


@dataclass(frozen=True)
class ShimStatus:
    module: str
    cr_id: str
    cr_status: str
    shim_path: str
    cleanup_due: bool


@dataclass(frozen=True)
class ModuleSnapshot:
    name: str
    agent_id: str
    owners: List[str]
    write_paths: List[str]
    board_file: str
    board_present: bool
    status: str
    branch: str
    head_sha: str
    summary: str
    consumed_contracts: Dict[str, str]
    blockers: List[str]
    related_crs: List[str]
    drifts: List[ContractDrift]
    shims: List[ShimStatus]
    verify_cmds: List[str] = field(default_factory=list)
    stacked_on: str = ""
    strip_before_merge: Dict[str, str] = field(default_factory=dict)
    verification: Dict[str, Any] = field(default_factory=dict)


@dataclass
class HubSnapshot:
    hub_dir: str
    project: str
    hub_root: str
    language: str = "en"
    default_base_branch: str = ""
    upstream_repos: Dict[str, UpstreamRepoPin] = field(default_factory=dict)
    contracts: Dict[str, ContractSpec] = field(default_factory=dict)
    modules: Dict[str, ModuleSnapshot] = field(default_factory=dict)
    crs: List[CrRecord] = field(default_factory=list)
    adrs: List[AdrRecord] = field(default_factory=list)
    drifts: List[ContractDrift] = field(default_factory=list)
    shims: List[ShimStatus] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    ownership_raw: Dict[str, Any] = field(default_factory=dict)

    @property
    def active_high_crs(self) -> List[CrRecord]:
        return [
            cr
            for cr in self.crs
            if cr.status in {"OPEN", "ACCEPTED", "IMPLEMENTING"} and cr.priority in {"P0", "P1"}
        ]

    @property
    def open_crs(self) -> List[CrRecord]:
        return sorted(
            [cr for cr in self.crs if cr.status not in {"RESOLVED", "REJECTED"}],
            key=lambda x: (PRIORITY_RANK.get(x.priority, 9), x.to_module, x.id),
        )

    @property
    def closed_crs(self) -> List[CrRecord]:
        return sorted(
            [cr for cr in self.crs if cr.status in {"RESOLVED", "REJECTED", "DEFERRED"}],
            key=lambda x: (x.updated_at or "", x.id),
            reverse=True,
        )

    @property
    def cleanup_due_shims(self) -> List[ShimStatus]:
        return [s for s in self.shims if s.cleanup_due]

    @property
    def strip_required_modules(self) -> List[ModuleSnapshot]:
        return [m for _, m in sorted(self.modules.items()) if m.strip_before_merge]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "version": HUB_VERSION,
            "hub_dir": self.hub_dir,
            "project": self.project,
            "hub_root": self.hub_root,
            "language": self.language,
            "default_base_branch": self.default_base_branch,
            "summary": {
                "modules": len(self.modules),
                "contracts": len(self.contracts),
                "upstream_repos": len(self.upstream_repos),
                "crs": len(self.crs),
                "active_high_crs": len(self.active_high_crs),
                "closed_crs": len(self.closed_crs),
                "drifts": len(self.drifts),
                "cleanup_due_shims": len(self.cleanup_due_shims),
                "strip_required_modules": len(self.strip_required_modules),
                "errors": len(self.errors),
                "warnings": len(self.warnings),
            },
            "upstream_repos": {k: asdict(v) for k, v in sorted(self.upstream_repos.items())},
            "contracts": {k: asdict(v) for k, v in sorted(self.contracts.items())},
            "modules": {k: asdict(v) for k, v in sorted(self.modules.items())},
            "crs": [asdict(c) for c in self.crs],
            "adrs": [asdict(a) for a in self.adrs],
            "drifts": [asdict(d) for d in self.drifts],
            "shims": [asdict(s) for s in self.shims],
            "errors": list(self.errors),
            "warnings": list(self.warnings),
        }


def load_hub_snapshot(hub_dir: Path) -> HubSnapshot:
    """Parse and cross-validate all Agent Hub artifacts in a single pass."""
    resolved = hub_dir.resolve()
    snap = HubSnapshot(hub_dir=str(resolved), project=resolved.name, hub_root="agent_hub", language="en")

    if not resolved.is_dir():
        snap.errors.append(f"Hub directory does not exist: {resolved}")
        return snap

    # 1. OWNERSHIP.yaml
    raw_modules: Dict[str, dict] = {}
    try:
        ownership = load_yaml_file(resolved / "OWNERSHIP.yaml")
        snap.ownership_raw = ownership
        for key in ("version", "project", "hub_root", "modules"):
            if key not in ownership:
                snap.errors.append(f"OWNERSHIP.yaml missing required field '{key}'")
        snap.project = str(ownership.get("project", resolved.name))
        snap.hub_root = str(ownership.get("hub_root", "agent_hub"))
        hr_norm = snap.hub_root.replace("\\", "/")
        if (
            hr_norm.startswith("/")
            or Path(snap.hub_root).is_absolute()
            or re.match(r"^[A-Za-z]:", hr_norm)
            or ".." in hr_norm.split("/")
        ):
            snap.errors.append(
                f"OWNERSHIP.yaml 'hub_root' must be a safe relative path without '..': '{snap.hub_root}'"
            )
        lang = str(ownership.get("language", "en")).lower()
        snap.language = lang if lang in {"en", "zh"} else "en"
        snap.default_base_branch = str(ownership.get("default_base_branch", "")).strip()
        mods = ownership.get("modules", {})
        if not isinstance(mods, dict) or not mods:
            snap.errors.append("OWNERSHIP.yaml 'modules' must be a non-empty mapping")
        else:
            raw_modules = mods
            for mod, cfg in raw_modules.items():
                if not isinstance(cfg, dict):
                    snap.errors.append(f"OWNERSHIP.yaml module '{mod}' must be a mapping")
                    continue
                for req in ("agent_id", "owners", "write_paths", "board_file"):
                    if req not in cfg:
                        snap.errors.append(f"OWNERSHIP.yaml module '{mod}' missing '{req}'")
    except HubParseError as exc:
        snap.errors.append(str(exc))

    # 2. contracts/REGISTRY.yaml
    try:
        reg = load_yaml_file(resolved / "contracts" / "REGISTRY.yaml")
        raw_contracts = reg.get("contracts", {})
        if not isinstance(raw_contracts, dict):
            snap.errors.append("contracts/REGISTRY.yaml 'contracts' must be a mapping")
        else:
            for cid, ccfg in sorted(raw_contracts.items()):
                if not isinstance(ccfg, dict):
                    snap.errors.append(f"REGISTRY.yaml contract '{cid}' must be a mapping")
                    continue
                cur = str(ccfg.get("current_version", ""))
                if parse_semver(cur) is None:
                    snap.errors.append(f"REGISTRY.yaml contract '{cid}' has invalid SemVer '{cur}'")
                files = [str(f) for f in ccfg.get("files", [])]
                if not files:
                    snap.errors.append(f"REGISTRY.yaml contract '{cid}' must declare at least one file")
                snap.contracts[str(cid)] = ContractSpec(
                    id=str(cid),
                    current_version=cur,
                    owner=str(ccfg.get("owner", "")),
                    files=files,
                    consumers=[str(c) for c in ccfg.get("consumers", [])],
                    summary=str(ccfg.get("summary", "")),
                    verify_cmd=str(ccfg.get("verify_cmd", "")),
                    updated_at=str(ccfg.get("updated_at", "")),
                    linked_docs=[str(d) for d in ccfg.get("linked_docs", [])]
                    if isinstance(ccfg.get("linked_docs"), list)
                    else [],
                )
        raw_upstream = reg.get("upstream_repos", {})
        if raw_upstream:
            if not isinstance(raw_upstream, dict):
                snap.errors.append("contracts/REGISTRY.yaml 'upstream_repos' must be a mapping")
            else:
                for u_name, u_cfg in sorted(raw_upstream.items()):
                    if not isinstance(u_cfg, dict):
                        snap.errors.append(f"REGISTRY.yaml upstream_repos '{u_name}' must be a mapping")
                        continue
                    u_path = str(u_cfg.get("path", "")).strip()
                    u_sha = str(u_cfg.get("pinned_sha", "")).strip()
                    if not u_path:
                        snap.errors.append(f"REGISTRY.yaml upstream_repos '{u_name}' missing 'path'")
                    if not u_sha:
                        snap.errors.append(f"REGISTRY.yaml upstream_repos '{u_name}' missing 'pinned_sha'")
                    snap.upstream_repos[str(u_name)] = UpstreamRepoPin(
                        name=str(u_name),
                        path=u_path,
                        pinned_sha=u_sha,
                        notes=str(u_cfg.get("notes", "")),
                    )
    except HubParseError as exc:
        snap.errors.append(str(exc))

    # 3. rfc/CR-*.md
    cr_by_id: Dict[str, CrRecord] = {}
    rfc_dir = resolved / "rfc"
    if rfc_dir.is_dir():
        for cr_path in sorted(rfc_dir.glob("CR-*.md")):
            try:
                fm, _ = load_frontmatter(cr_path)
            except HubParseError as exc:
                snap.errors.append(str(exc))
                continue
            for req in ("id", "title", "status", "priority", "from_module", "to_module"):
                if not fm.get(req):
                    snap.errors.append(f"{cr_path.name}: missing required frontmatter field '{req}'")
            cid = str(fm.get("id", ""))
            st = str(fm.get("status", ""))
            pr = str(fm.get("priority", ""))
            from_mod = str(fm.get("from_module", ""))
            to_mod = str(fm.get("to_module", ""))
            res_commit = str(fm.get("resolution_commit", "")).strip()
            if cid and cid in cr_by_id:
                snap.errors.append(f"Duplicate CR id '{cid}' in {cr_path.name} and {cr_by_id[cid].file_name}")
                continue
            if st not in VALID_CR_STATUS:
                snap.errors.append(f"{cr_path.name}: invalid status '{st}'")
            if pr not in VALID_PRIORITIES:
                snap.errors.append(f"{cr_path.name}: invalid priority '{pr}'")
            if raw_modules and from_mod and from_mod not in raw_modules:
                snap.warnings.append(f"{cr_path.name}: from_module '{from_mod}' not found in OWNERSHIP.yaml")
            if raw_modules and to_mod and to_mod not in raw_modules:
                snap.warnings.append(f"{cr_path.name}: to_module '{to_mod}' not found in OWNERSHIP.yaml")
            if st == "RESOLVED" and not res_commit:
                snap.warnings.append(f"{cr_path.name}: status is RESOLVED but resolution_commit is empty")

            rec = CrRecord(
                id=cid or cr_path.stem,
                title=str(fm.get("title", "")),
                status=st,
                priority=pr,
                from_module=from_mod,
                to_module=to_mod,
                file_name=cr_path.name,
                related_contract=str(fm.get("related_contract", "")),
                resolution_commit=res_commit,
                target_files=[str(x) for x in fm.get("target_files", [])] if isinstance(fm.get("target_files"), list) else [],
                created_at=str(fm.get("created_at", "")),
                updated_at=str(fm.get("updated_at", "")),
            )
            snap.crs.append(rec)
            if cid:
                cr_by_id[cid] = rec

    # 4. board/<module>.yaml + drift + shims
    for mod, cfg in sorted(raw_modules.items()):
        if not isinstance(cfg, dict):
            continue
        board_rel = str(cfg.get("board_file", f"board/{mod}.yaml"))
        try:
            board_file = safe_resolve_under(resolved, board_rel)
        except ValueError as exc:
            snap.errors.append(f"OWNERSHIP.yaml module '{mod}': {exc}")
            continue

        if not board_file.is_file():
            snap.errors.append(f"Missing board file for module '{mod}': {board_file}")
            snap.modules[mod] = ModuleSnapshot(
                name=mod,
                agent_id=str(cfg.get("agent_id", "")),
                owners=[str(x) for x in cfg.get("owners", [])],
                write_paths=[str(x) for x in cfg.get("write_paths", [])],
                board_file=board_rel,
                board_present=False,
                status="MISSING_BOARD",
                branch="-",
                head_sha="-",
                summary="",
                consumed_contracts={},
                blockers=[],
                related_crs=[],
                drifts=[],
                shims=[],
            )
            continue
        try:
            board = load_yaml_file(board_file)
        except HubParseError as exc:
            snap.errors.append(str(exc))
            continue

        if board.get("module") != mod:
            snap.errors.append(f"{board_file.name}: 'module' field '{board.get('module')}' != '{mod}'")
        st = str(board.get("status", ""))
        if st not in VALID_BOARD_STATUS:
            snap.errors.append(f"{board_file.name}: invalid status '{st}' (valid: {sorted(VALID_BOARD_STATUS)})")

        consumed_raw = board.get("consumed_contracts", {})
        consumed: Dict[str, str] = {}
        mod_drifts: List[ContractDrift] = []
        if not isinstance(consumed_raw, dict):
            snap.errors.append(f"{board_file.name}: 'consumed_contracts' must be a mapping")
        else:
            consumed = {str(k): str(v) for k, v in consumed_raw.items()}
            for cid, cspec in sorted(snap.contracts.items()):
                if mod not in cspec.consumers:
                    continue
                if cid not in consumed:
                    d = ContractDrift(mod, cid, "MISSING", cspec.current_version)
                    mod_drifts.append(d)
                    snap.drifts.append(d)
                    snap.warnings.append(
                        f"NEEDS_SYNC: module '{mod}' missing consumed_contracts['{cid}'] (current {cspec.current_version})"
                    )
                else:
                    adapted = consumed[cid]
                    p_ad = parse_semver(adapted)
                    p_cu = parse_semver(cspec.current_version)
                    if p_ad is None:
                        snap.errors.append(f"{board_file.name}: invalid SemVer '{adapted}' for contract '{cid}'")
                    elif p_cu is not None and p_ad < p_cu:
                        d = ContractDrift(mod, cid, adapted, cspec.current_version)
                        mod_drifts.append(d)
                        snap.drifts.append(d)
                        snap.warnings.append(
                            f"NEEDS_SYNC: module '{mod}' on '{cid}' v{adapted} < current v{cspec.current_version}"
                        )

        mod_shims: List[ShimStatus] = []
        shims_raw = board.get("temporary_shims", {})
        if shims_raw:
            if not isinstance(shims_raw, dict):
                snap.errors.append(f"{board_file.name}: 'temporary_shims' must be a mapping of {{cr_id: local_path}}")
            else:
                for cr_id, spath in sorted(shims_raw.items()):
                    cr_meta: Optional[CrRecord] = cr_by_id.get(str(cr_id))
                    cr_st = cr_meta.status if cr_meta else "UNKNOWN"
                    due = cr_st == "RESOLVED"
                    if cr_meta is None:
                        snap.warnings.append(f"{board_file.name}: temporary_shims references unknown CR '{cr_id}'")
                    elif due:
                        snap.warnings.append(
                            f"CLEANUP_DUE: module '{mod}' temporary shim '{spath}' can be removed because {cr_id} is RESOLVED"
                        )
                    ss = ShimStatus(mod, str(cr_id), cr_st, str(spath), due)
                    mod_shims.append(ss)
                    snap.shims.append(ss)

        verify_cmds = (
            [str(x) for x in cfg.get("verify_cmds", [])]
            if isinstance(cfg.get("verify_cmds"), list)
            else []
        )
        stacked_on = str(board.get("stacked_on", "")).strip()
        strip_raw = board.get("strip_before_merge", {})
        strip_map: Dict[str, str] = {}
        if strip_raw:
            if not isinstance(strip_raw, dict):
                snap.errors.append(f"{board_file.name}: 'strip_before_merge' must be a mapping of {{sha: reason}}")
            else:
                strip_map = {str(k): str(v) for k, v in sorted(strip_raw.items())}
        verif_raw = board.get("verification", {})
        verif_map: Dict[str, Any] = {}
        if verif_raw:
            if not isinstance(verif_raw, dict):
                snap.errors.append(f"{board_file.name}: 'verification' must be a mapping")
            else:
                verif_map = dict(verif_raw)

        head_sha = str(board.get("head_sha", "?"))
        if st == "READY_FOR_MERGE" and strip_map:
            shas_txt = ", ".join(sorted(strip_map.keys()))
            snap.warnings.append(
                f"STRIP_REQUIRED: module '{mod}' is READY_FOR_MERGE but still has strip_before_merge commits ({shas_txt})"
            )
        if st == "READY_FOR_MERGE" and verif_map:
            v_sha = str(verif_map.get("sha", "")).strip()
            v_status = str(verif_map.get("status", "")).strip().upper()
            sha_mismatch = (
                bool(v_sha)
                and head_sha not in {"", "?", "TBD"}
                and not (head_sha.startswith(v_sha) or v_sha.startswith(head_sha))
            )
            if v_status != "PASS" or sha_mismatch:
                snap.warnings.append(
                    f"VERIFICATION_STALE: module '{mod}' verification ({v_status or 'UNKNOWN'}@{v_sha or '?'}) "
                    f"does not match HEAD {head_sha}"
                )

        snap.modules[mod] = ModuleSnapshot(
            name=mod,
            agent_id=str(board.get("agent_id", cfg.get("agent_id", ""))),
            owners=[str(x) for x in cfg.get("owners", [])],
            write_paths=[str(x) for x in cfg.get("write_paths", [])],
            board_file=board_rel,
            board_present=True,
            status=st,
            branch=str(board.get("branch", "?")),
            head_sha=head_sha,
            summary=str(board.get("summary", "")),
            consumed_contracts=consumed,
            blockers=[str(x) for x in board.get("blockers", [])] if isinstance(board.get("blockers"), list) else [],
            related_crs=[str(x) for x in board.get("related_crs", [])] if isinstance(board.get("related_crs"), list) else [],
            drifts=mod_drifts,
            shims=mod_shims,
            verify_cmds=verify_cmds,
            stacked_on=stacked_on,
            strip_before_merge=strip_map,
            verification=verif_map,
        )

    # 5. decisions/ADR-*.md
    adr_dir = resolved / "decisions"
    adr_by_id: Dict[str, AdrRecord] = {}
    seen_adr_ids: Dict[str, str] = {}
    if adr_dir.is_dir():
        for adr_path in sorted(adr_dir.glob("ADR-*.md")):
            try:
                fm, _ = load_frontmatter(adr_path)
            except HubParseError as exc:
                snap.errors.append(str(exc))
                continue
            st = str(fm.get("status", ""))
            if st not in VALID_ADR_STATUS:
                snap.errors.append(f"{adr_path.name}: invalid ADR status '{st}'")
            rec = AdrRecord(
                id=str(fm.get("id", adr_path.stem)),
                title=str(fm.get("title", "")),
                status=st,
                file_name=adr_path.name,
                affected_modules=[str(x) for x in fm.get("affected_modules", [])]
                if isinstance(fm.get("affected_modules"), list)
                else [],
                owners=[str(x) for x in fm.get("owners", [])] if isinstance(fm.get("owners"), list) else [],
                supersedes=str(fm.get("supersedes", "")).strip(),
            )
            if rec.id in seen_adr_ids:
                snap.errors.append(
                    f"Duplicate ADR id '{rec.id}' in '{seen_adr_ids[rec.id]}' and '{adr_path.name}'"
                )
            else:
                seen_adr_ids[rec.id] = adr_path.name
            snap.adrs.append(rec)
            adr_by_id[rec.id] = rec

    for adr in snap.adrs:
        if adr.status == "ACCEPTED" and adr.supersedes:
            old_adr = adr_by_id.get(adr.supersedes)
            if old_adr and old_adr.status == "ACCEPTED":
                snap.warnings.append(
                    f"ADR_SUPERSEDE_DRIFT: {adr.id} supersedes {old_adr.id}, "
                    f"but {old_adr.id} is still ACCEPTED (mark SUPERSEDED)"
                )

    return snap
