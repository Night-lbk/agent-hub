#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Generate a deterministic compact board/DIGEST.md from _hub_model snapshot."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import List

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from _hub_model import load_hub_snapshot  # noqa: E402


def generate_digest(hub_dir: Path, out_path: Path | None = None, with_timestamp: bool = False) -> Path:
    resolved_hub = hub_dir.resolve()
    snap = load_hub_snapshot(resolved_hub)
    if not (resolved_hub / "OWNERSHIP.yaml").is_file():
        raise RuntimeError(f"OWNERSHIP.yaml not found in {resolved_hub}")
    target = out_path.resolve() if out_path else (resolved_hub / "board" / "DIGEST.md")

    meta_line = "> **自动生成文件，请勿手改。** 来源：`generate_digest.py`"
    if with_timestamp:
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        meta_line += f" · 更新时间：`{now_str}`"
    meta_line += "  "

    lines: List[str] = [
        f"# {snap.project} — Agent Hub DIGEST",
        "",
        meta_line,
        "> **开工阅读顺序：** 本文件 → 发给本模块的 `OPEN/ACCEPTED` CR → 相关 `ACCEPTED` ADR。",
        "",
        "## 1. 公共契约当前版本",
        "",
        "| 契约 ID | 当前版本 | Owner | 下游消费者 | 核心文件 |",
        "|---|---:|---|---|---|",
    ]
    for cid, cspec in sorted(snap.contracts.items()):
        consumers = ", ".join(cspec.consumers) or "—"
        files = ", ".join(f"`{f}`" for f in cspec.files) or "—"
        lines.append(f"| `{cid}` | `{cspec.current_version}` | {cspec.owner} | {consumers} | {files} |")

    lines.extend(
        [
            "",
            "## 2. 模块状态总览",
            "",
            "| 模块 | 状态 | 分支 / SHA | 契约同步 | 阻塞项 |",
            "|---|---|---|---|---|",
        ]
    )
    for mod_name, msnap in sorted(snap.modules.items()):
        if msnap.drifts:
            drift_txt = "; ".join(f"{d.contract_id}:{d.adapted_version}->{d.current_version}" for d in msnap.drifts)
            sync_col = f"**NEEDS_SYNC** ({drift_txt})"
        else:
            sync_col = "OK"
        blockers = "; ".join(msnap.blockers) or "无"
        lines.append(f"| `{mod_name}` | `{msnap.status}` | `{msnap.branch}` @ `{msnap.head_sha}` | {sync_col} | {blockers} |")

    lines.extend(["", "## 3. 未关闭跨模块 CR", ""])
    if not snap.open_crs:
        lines.append("- 当前无未关闭 CR。")
    else:
        lines.extend(
            [
                "| CR | 优先级 | 状态 | 发起 → 目标 | 标题 | 文件 |",
                "|---|---|---|---|---|---|",
            ]
        )
        for cr in snap.open_crs:
            lines.append(
                f"| `{cr.id}` | **{cr.priority}** | `{cr.status}` | "
                f"`{cr.from_module}` → `{cr.to_module}` | {cr.title} | `rfc/{cr.file_name}` |"
            )

    if snap.shims:
        lines.extend(
            [
                "",
                "## 4. 临时适配层跟踪（Temporary Shims）",
                "",
                "| 归属模块 | 关联 CR | CR 状态 | 临时路径 / 动作 |",
                "|---|---|---|---|",
            ]
        )
        for sh in snap.shims:
            act = "**CLEANUP_DUE**" if sh.cleanup_due else "WAIT_CR"
            lines.append(f"| `{sh.module}` | `{sh.cr_id}` | `{sh.cr_status}` | `{sh.shim_path}` ({act}) |")

    lines.extend(["", "## 5. 已生效架构决策（ADR）", ""])
    if not snap.adrs:
        lines.append("- 暂无 ADR。")
    else:
        for adr in snap.adrs:
            lines.append(f"- `{adr.id}` [`{adr.status}`] {adr.title} (`decisions/{adr.file_name}`)")

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate compact deterministic DIGEST.md from agent_hub state.")
    parser.add_argument("--hub", required=True, help="Path to agent_hub directory")
    parser.add_argument("--out", help="Output Markdown path (default: <hub>/board/DIGEST.md)")
    parser.add_argument("--with-timestamp", action="store_true", help="Include UTC generation timestamp")
    args = parser.parse_args()

    try:
        out_path = generate_digest(
            Path(args.hub),
            Path(args.out) if args.out else None,
            with_timestamp=args.with_timestamp,
        )
    except RuntimeError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2
    line_count = len(out_path.read_text(encoding="utf-8").splitlines())
    print(f"[OK] Generated {out_path} ({line_count} lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
