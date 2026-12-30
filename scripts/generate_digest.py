#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Generate a deterministic compact board/DIGEST.md (English or Chinese)."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from _hub_model import load_hub_snapshot, resolve_hub_dir  # noqa: E402

_LABELS: Dict[str, Dict[str, str]] = {
    "en": {
        "title": "Agent Hub DIGEST",
        "auto": "**Auto-generated — do not edit by hand.** Source: `generate_digest.py`",
        "updated": "Updated",
        "base": "Base",
        "read_order": "**Startup read order:** This file -> `OPEN/ACCEPTED` CRs targeting your module -> relevant `ACCEPTED` ADRs.",
        "sec_contracts": "Shared Contracts",
        "hdr_contracts": "| Contract ID | Version | Owner | Consumers | Files |",
        "sec_modules": "Module Status",
        "hdr_modules": "| Module | Status | Branch / SHA | Contract Sync | Blockers |",
        "none": "None",
        "sec_crs": "Open Cross-Module CRs",
        "no_crs": "- No open CRs.",
        "hdr_crs": "| CR | Priority | Status | From -> To | Title | File |",
        "sec_closed": "Recent Closed CRs (Latest 5)",
        "hdr_closed": "| CR | Priority | Status | From -> To | Commit | Title |",
        "more_closed": "- ... and {n} more in `rfc/`.",
        "sec_shims": "Temporary Shims",
        "hdr_shims": "| Module | Linked CR | CR Status | Path / Action |",
        "sec_adrs": "Architecture Decision Records (ADR)",
        "no_adrs": "- No ADRs yet.",
    },
    "zh": {
        "title": "Agent Hub DIGEST",
        "auto": "**自动生成文件，请勿手改。** 来源：`generate_digest.py`",
        "updated": "更新时间",
        "base": "目标基线",
        "read_order": "**开工阅读顺序：** 本文件 → 发给本模块的 `OPEN/ACCEPTED` CR → 相关 `ACCEPTED` ADR。",
        "sec_contracts": "公共契约当前版本",
        "hdr_contracts": "| 契约 ID | 当前版本 | Owner | 下游消费者 | 核心文件 |",
        "sec_modules": "模块状态总览",
        "hdr_modules": "| 模块 | 状态 | 分支 / SHA | 契约同步 | 阻塞项 |",
        "none": "无",
        "sec_crs": "未关闭跨模块 CR",
        "no_crs": "- 当前无未关闭 CR。",
        "hdr_crs": "| CR | 优先级 | 状态 | 发起 → 目标 | 标题 | 文件 |",
        "sec_closed": "近期已关闭 CR（最多 5 条）",
        "hdr_closed": "| CR | 优先级 | 状态 | 发起 → 目标 | 提交 | 标题 |",
        "more_closed": "- …… 其余 {n} 条已关闭 CR 见 `rfc/`。",
        "sec_shims": "临时适配层跟踪（Temporary Shims）",
        "hdr_shims": "| 归属模块 | 关联 CR | CR 状态 | 临时路径 / 动作 |",
        "sec_adrs": "已生效架构决策（ADR）",
        "no_adrs": "- 暂无 ADR。",
    },
}


def generate_digest(
    hub_dir: Path,
    out_path: Path | None = None,
    with_timestamp: bool = False,
    lang: str | None = None,
) -> Path:
    resolved_hub = hub_dir.resolve()
    snap = load_hub_snapshot(resolved_hub)
    if not (resolved_hub / "OWNERSHIP.yaml").is_file():
        raise RuntimeError(f"OWNERSHIP.yaml not found in {resolved_hub}")
    target = out_path.resolve() if out_path else (resolved_hub / "board" / "DIGEST.md")
    chosen = (lang or snap.language or "en").lower()
    t = _LABELS.get(chosen, _LABELS["en"])

    meta_line = f"> {t['auto']}"
    if snap.default_base_branch:
        meta_line += f" · {t['base']}: `{snap.default_base_branch}`"
    if with_timestamp:
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        meta_line += f" · {t['updated']}: `{now_str}`"

    sec_num = 1

    def next_sec(title: str) -> str:
        nonlocal sec_num
        hdr = f"## {sec_num}. {title}"
        sec_num += 1
        return hdr

    lines: List[str] = [
        f"# {snap.project} — {t['title']}",
        "",
        meta_line,
        f"> {t['read_order']}",
        "",
        next_sec(t["sec_contracts"]),
        "",
        t["hdr_contracts"],
        "|---|---:|---|---|---|",
    ]
    for cid, cspec in sorted(snap.contracts.items()):
        consumers = ", ".join(cspec.consumers) or "-"
        files = ", ".join(f"`{f}`" for f in cspec.files) or "-"
        lines.append(f"| `{cid}` | `{cspec.current_version}` | {cspec.owner} | {consumers} | {files} |")

    lines.extend(["", next_sec(t["sec_modules"]), "", t["hdr_modules"], "|---|---|---|---|---|"])
    for mod_name, msnap in sorted(snap.modules.items()):
        sync_parts: List[str] = []
        if msnap.drifts:
            drift_txt = "; ".join(f"{d.contract_id}:{d.adapted_version}->{d.current_version}" for d in msnap.drifts)
            sync_parts.append(f"**NEEDS_SYNC** ({drift_txt})")
        else:
            sync_parts.append("OK")
        if msnap.strip_before_merge:
            sync_parts.append(f"**STRIP_PENDING({len(msnap.strip_before_merge)})**")
        if msnap.verification:
            v_sha = str(msnap.verification.get("sha", "")).strip()
            v_st = str(msnap.verification.get("status", "")).strip().upper()
            v_profs = msnap.verification.get("profiles", [])
            prof_txt = ",".join(str(p) for p in v_profs) if isinstance(v_profs, list) and v_profs else v_st
            sha_ok = (
                bool(v_sha)
                and msnap.head_sha not in {"", "?", "TBD"}
                and (msnap.head_sha.startswith(v_sha) or v_sha.startswith(msnap.head_sha))
            )
            if v_st == "PASS" and (sha_ok or msnap.head_sha in {"", "?", "TBD"}):
                sync_parts.append(f"VERIFIED({prof_txt})")
            else:
                sync_parts.append("VERIFY_STALE")
        sync_col = " · ".join(sync_parts)
        blockers = "; ".join(msnap.blockers) or t["none"]
        lines.append(f"| `{mod_name}` | `{msnap.status}` | `{msnap.branch}` @ `{msnap.head_sha}` | {sync_col} | {blockers} |")

    lines.extend(["", next_sec(t["sec_crs"]), ""])
    arrow = "→" if chosen == "zh" else "->"
    if not snap.open_crs:
        lines.append(t["no_crs"])
    else:
        lines.extend([t["hdr_crs"], "|---|---|---|---|---|---|"])
        for cr in snap.open_crs:
            lines.append(
                f"| `{cr.id}` | **{cr.priority}** | `{cr.status}` | "
                f"`{cr.from_module}` {arrow} `{cr.to_module}` | {cr.title} | `rfc/{cr.file_name}` |"
            )

    if snap.closed_crs:
        lines.extend(["", next_sec(t["sec_closed"]), "", t["hdr_closed"], "|---|---|---|---|---|---|"])
        for cr in snap.closed_crs[:5]:
            commit_txt = f"`{cr.resolution_commit}`" if cr.resolution_commit else "-"
            lines.append(
                f"| `{cr.id}` | {cr.priority} | `{cr.status}` | "
                f"`{cr.from_module}` {arrow} `{cr.to_module}` | {commit_txt} | {cr.title} |"
            )
        extra_closed = len(snap.closed_crs) - 5
        if extra_closed > 0:
            lines.append("")
            lines.append(t["more_closed"].format(n=extra_closed))

    if snap.shims:
        lines.extend(["", next_sec(t["sec_shims"]), "", t["hdr_shims"], "|---|---|---|---|"])
        for sh in snap.shims:
            act = "**CLEANUP_DUE**" if sh.cleanup_due else "WAIT_CR"
            lines.append(f"| `{sh.module}` | `{sh.cr_id}` | `{sh.cr_status}` | `{sh.shim_path}` ({act}) |")

    lines.extend(["", next_sec(t["sec_adrs"]), ""])
    if not snap.adrs:
        lines.append(t["no_adrs"])
    else:
        for adr in snap.adrs:
            lines.append(f"- `{adr.id}` [`{adr.status}`] {adr.title} (`decisions/{adr.file_name}`)")

    cleaned = [line.rstrip() for line in lines]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(cleaned) + "\n", encoding="utf-8")
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate compact deterministic DIGEST.md from agent_hub state.")
    parser.add_argument("--hub", help="Path to agent_hub directory (auto-discovered if omitted)")
    parser.add_argument("--out", help="Output Markdown path (default: <hub>/board/DIGEST.md)")
    parser.add_argument("--lang", choices=["en", "zh"], help="Output language override (defaults to OWNERSHIP.yaml)")
    parser.add_argument("--with-timestamp", action="store_true", help="Include UTC generation timestamp")
    args = parser.parse_args()

    try:
        out_path = generate_digest(
            resolve_hub_dir(args.hub),
            Path(args.out) if args.out else None,
            with_timestamp=args.with_timestamp,
            lang=args.lang,
        )
    except RuntimeError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2
    line_count = len(out_path.read_text(encoding="utf-8").splitlines())
    print(f"[OK] Generated {out_path} ({line_count} lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
