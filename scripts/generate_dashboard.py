#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Generate a zero-dependency single-file offline HTML dashboard from _hub_model snapshot."""

from __future__ import annotations

import argparse
import html
import sys
from pathlib import Path
from typing import List

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from _hub_model import CrRecord, load_hub_snapshot  # noqa: E402


def _esc(val: object) -> str:
    return html.escape(str(val if val is not None else ""))


def _cr_card(c: CrRecord) -> str:
    cls = "err" if c.priority == "P0" else ("warn" if c.priority == "P1" else "info")
    return (
        '<div class="card">'
        f'<div class="card-top"><code>{_esc(c.id)}</code>'
        f'<span class="badge {cls}">{_esc(c.priority)}</span></div>'
        f'<div class="card-title">{_esc(c.title)}</div>'
        f'<div class="card-meta">{_esc(c.from_module)} → {_esc(c.to_module)} · {_esc(c.status)}</div>'
        "</div>"
    )


def generate_dashboard(hub_dir: Path, out_path: Path | None = None) -> Path:
    resolved_hub = hub_dir.resolve()
    snap = load_hub_snapshot(resolved_hub)
    if not (resolved_hub / "OWNERSHIP.yaml").is_file():
        raise RuntimeError(f"OWNERSHIP.yaml not found in {resolved_hub}")
    target = out_path.resolve() if out_path else (resolved_hub / "board" / "DASHBOARD.html")

    module_rows: List[str] = []
    for mod_name, msnap in sorted(snap.modules.items()):
        if msnap.drifts:
            sync_html = "".join(
                f'<span class="badge warn">{_esc(d.contract_id)}: {_esc(d.adapted_version)} → {_esc(d.current_version)}</span> '
                for d in msnap.drifts
            )
        else:
            sync_html = '<span class="badge ok">OK</span>'
        blockers = "<br>".join(_esc(b) for b in msnap.blockers) or "—"
        st_cls = "ok" if msnap.status == "READY_FOR_MERGE" else ("err" if msnap.status == "BLOCKED" else "info")
        module_rows.append(
            f"<tr><td><strong>{_esc(mod_name)}</strong></td>"
            f'<td><span class="badge {st_cls}">{_esc(msnap.status)}</span></td>'
            f"<td><code>{_esc(msnap.branch)}</code> @ <code>{_esc(msnap.head_sha)}</code></td>"
            f"<td>{sync_html}</td><td>{blockers}</td></tr>"
        )

    shim_section = ""
    if snap.shims:
        srows = "".join(
            f"<tr><td>{_esc(s.module)}</td><td><code>{_esc(s.cr_id)}</code></td>"
            f"<td>{_esc(s.cr_status)}</td><td><code>{_esc(s.shim_path)}</code></td>"
            f'<td><span class="badge {"warn" if s.cleanup_due else "info"}">'
            f'{"CLEANUP_DUE" if s.cleanup_due else "WAIT_CR"}</span></td></tr>'
            for s in snap.shims
        )
        shim_section = (
            "<section><h2>临时适配层跟踪（Temporary Shims）</h2>"
            "<table><thead><tr><th>模块</th><th>关联 CR</th><th>CR 状态</th><th>路径</th><th>动作</th></tr></thead>"
            f"<tbody>{srows}</tbody></table></section>"
        )

    col_open = "".join(_cr_card(c) for c in snap.crs if c.status in {"DRAFT", "OPEN"}) or '<p class="muted">无</p>'
    col_prog = (
        "".join(_cr_card(c) for c in snap.crs if c.status in {"ACCEPTED", "IMPLEMENTING", "VERIFIED"})
        or '<p class="muted">无</p>'
    )
    col_done = (
        "".join(_cr_card(c) for c in snap.crs if c.status in {"RESOLVED", "REJECTED", "DEFERRED"})
        or '<p class="muted">无</p>'
    )

    contract_rows = "".join(
        f"<tr><td><code>{_esc(cid)}</code></td><td><strong>{_esc(cs.current_version)}</strong></td>"
        f"<td>{_esc(cs.owner)}</td><td>{_esc(', '.join(cs.consumers))}</td>"
        f"<td>{_esc(', '.join(cs.files))}</td></tr>"
        for cid, cs in sorted(snap.contracts.items())
    )
    adr_rows = "".join(
        f'<li><code>{_esc(a.id)}</code> <span class="badge info">{_esc(a.status)}</span> {_esc(a.title)}</li>'
        for a in snap.adrs
    ) or '<li class="muted">暂无 ADR</li>'

    doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_esc(snap.project)} — Agent Hub Dashboard</title>
<style>
  :root {{ --bg:#0f172a; --panel:#1e293b; --line:#334155; --fg:#e2e8f0; --muted:#94a3b8;
           --ok:#166534; --ok-fg:#86efac; --warn:#854d0e; --warn-fg:#fde047;
           --err:#991b1b; --err-fg:#fca5a5; --info:#1e3a8a; --info-fg:#93c5fd; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; padding:24px; font-family:system-ui,-apple-system,"Segoe UI",sans-serif;
          background:var(--bg); color:var(--fg); line-height:1.5; }}
  h1 {{ margin:0 0 6px; font-size:24px; }}
  h2 {{ margin:0 0 12px; font-size:17px; color:#f8fafc; }}
  .sub {{ color:var(--muted); margin:0 0 20px; font-size:13px; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:12px; margin-bottom:20px; }}
  .kpi {{ background:var(--panel); border:1px solid var(--line); border-radius:10px; padding:14px 16px; }}
  .kpi .num {{ font-size:28px; font-weight:700; margin-top:4px; }}
  .kpi .lbl {{ font-size:12px; color:var(--muted); }}
  section {{ background:var(--panel); border:1px solid var(--line); border-radius:10px; padding:16px; margin-bottom:18px; }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  th, td {{ text-align:left; padding:9px 10px; border-bottom:1px solid var(--line); vertical-align:top; }}
  th {{ color:var(--muted); font-weight:600; }}
  code {{ background:#0b1220; padding:2px 5px; border-radius:4px; font-size:12px; color:#cbd5e1; }}
  .badge {{ display:inline-block; padding:2px 8px; border-radius:999px; font-size:11px; font-weight:600; }}
  .ok {{ background:var(--ok); color:var(--ok-fg); }}
  .warn {{ background:var(--warn); color:var(--warn-fg); }}
  .err {{ background:var(--err); color:var(--err-fg); }}
  .info {{ background:var(--info); color:var(--info-fg); }}
  .kanban {{ display:grid; grid-template-columns:repeat(3,1fr); gap:12px; }}
  .col {{ background:#0b1220; border:1px solid var(--line); border-radius:8px; padding:10px; min-height:100px; }}
  .col h3 {{ margin:0 0 8px; font-size:13px; color:var(--muted); }}
  .card {{ background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:10px; margin-bottom:8px; }}
  .card-top {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:4px; }}
  .card-title {{ font-size:13px; font-weight:600; margin-bottom:4px; }}
  .card-meta {{ font-size:11px; color:var(--muted); }}
  .muted {{ color:var(--muted); font-size:12px; }}
  @media (max-width:860px) {{ .kanban {{ grid-template-columns:1fr; }} }}
</style>
</head>
<body>
  <h1>{_esc(snap.project)} — Agent Hub 离线看板</h1>
  <p class="sub">由 <code>generate_dashboard.py</code> 从 Git 黑板确定性生成 · 零外部依赖 · 可直接浏览器打开</p>

  <div class="kpis">
    <div class="kpi"><div class="lbl">模块数</div><div class="num">{len(snap.modules)}</div></div>
    <div class="kpi"><div class="lbl">公共契约</div><div class="num">{len(snap.contracts)}</div></div>
    <div class="kpi"><div class="lbl">契约漂移 (NEEDS_SYNC)</div><div class="num">{len(snap.drifts)}</div></div>
    <div class="kpi"><div class="lbl">活跃 P0/P1 CR</div><div class="num">{len(snap.active_high_crs)}</div></div>
    <div class="kpi"><div class="lbl">待清理 Shim</div><div class="num">{len(snap.cleanup_due_shims)}</div></div>
  </div>

  <section>
    <h2>模块状态总览</h2>
    <table><thead><tr><th>模块</th><th>状态</th><th>分支 / SHA</th><th>契约同步</th><th>阻塞项</th></tr></thead>
    <tbody>{''.join(module_rows)}</tbody></table>
  </section>

  <section>
    <h2>跨模块 CR 看板</h2>
    <div class="kanban">
      <div class="col"><h3>待处理 (DRAFT / OPEN)</h3>{col_open}</div>
      <div class="col"><h3>进行中 (ACCEPTED / IMPLEMENTING / VERIFIED)</h3>{col_prog}</div>
      <div class="col"><h3>已闭环 / 挂起 (RESOLVED / REJECTED / DEFERRED)</h3>{col_done}</div>
    </div>
  </section>

  {shim_section}

  <section>
    <h2>公共契约注册表</h2>
    <table><thead><tr><th>契约 ID</th><th>当前版本</th><th>Owner</th><th>下游消费者</th><th>文件</th></tr></thead>
    <tbody>{contract_rows}</tbody></table>
  </section>

  <section>
    <h2>架构决策记录（ADR）</h2>
    <ul>{adr_rows}</ul>
  </section>
</body>
</html>
"""
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(doc, encoding="utf-8")
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate offline HTML dashboard for agent_hub.")
    parser.add_argument("--hub", required=True, help="Path to agent_hub directory")
    parser.add_argument("--out", help="Output HTML path (default: <hub>/board/DASHBOARD.html)")
    args = parser.parse_args()

    try:
        out_path = generate_dashboard(Path(args.hub), Path(args.out) if args.out else None)
    except RuntimeError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2
    print(f"[OK] Generated dashboard {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
