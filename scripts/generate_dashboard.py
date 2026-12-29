#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Generate an interactive single-file offline HTML dashboard (EN/ZH, search, theme toggle)."""

from __future__ import annotations

import argparse
import html
import sys
from pathlib import Path
from typing import Dict, List

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from _hub_model import CrRecord, load_hub_snapshot, open_in_browser, resolve_hub_dir, to_windows_path  # noqa: E402

_LABELS: Dict[str, Dict[str, str]] = {
    "en": {
        "page": "Agent Hub Dashboard",
        "sub": "Generated deterministically from Git blackboard · zero external dependencies · works offline",
        "search": "Filter modules, CRs, contracts, or priority (e.g. P0, NEEDS_SYNC)...",
        "theme": "Toggle Light / Dark",
        "kpi_mod": "Modules",
        "kpi_con": "Contracts",
        "kpi_drift": "Contract Drift",
        "kpi_cr": "Active P0/P1 CRs",
        "kpi_shim": "Shims Due",
        "sec_mod": "Module Status",
        "th_mod": "Module",
        "th_st": "Status",
        "th_br": "Branch / SHA",
        "th_sync": "Contract Sync",
        "th_blk": "Blockers",
        "sec_cr": "Cross-Module CR Kanban",
        "col_open": "Open (DRAFT / OPEN)",
        "col_prog": "In Progress (ACCEPTED / IMPLEMENTING / VERIFIED)",
        "col_done": "Closed / Deferred (RESOLVED / REJECTED / DEFERRED)",
        "none": "None",
        "sec_shim": "Temporary Shims",
        "th_cr": "Linked CR",
        "th_cr_st": "CR Status",
        "th_path": "Path",
        "th_act": "Action",
        "sec_con": "Shared Contract Registry",
        "th_cid": "Contract ID",
        "th_ver": "Version",
        "th_own": "Owner",
        "th_cons": "Consumers",
        "th_files": "Files",
        "sec_adr": "Architecture Decision Records (ADR)",
        "no_adr": "No ADRs yet.",
    },
    "zh": {
        "page": "Agent Hub 离线看板",
        "sub": "由 generate_dashboard.py 从 Git 黑板确定性生成 · 零外部依赖 · 浏览器离线即开",
        "search": "输入关键字实时筛选模块、CR、契约或优先级（例如 P0、NEEDS_SYNC）...",
        "theme": "切换亮 / 暗主题",
        "kpi_mod": "模块数",
        "kpi_con": "公共契约",
        "kpi_drift": "契约漂移",
        "kpi_cr": "活跃 P0/P1 CR",
        "kpi_shim": "待清理 Shim",
        "sec_mod": "模块状态总览",
        "th_mod": "模块",
        "th_st": "状态",
        "th_br": "分支 / SHA",
        "th_sync": "契约同步",
        "th_blk": "阻塞项",
        "sec_cr": "跨模块 CR 看板",
        "col_open": "待处理 (DRAFT / OPEN)",
        "col_prog": "进行中 (ACCEPTED / IMPLEMENTING / VERIFIED)",
        "col_done": "已闭环 / 挂起 (RESOLVED / REJECTED / DEFERRED)",
        "none": "无",
        "sec_shim": "临时适配层跟踪（Temporary Shims）",
        "th_cr": "关联 CR",
        "th_cr_st": "CR 状态",
        "th_path": "路径",
        "th_act": "动作",
        "sec_con": "公共契约注册表",
        "th_cid": "契约 ID",
        "th_ver": "当前版本",
        "th_own": "Owner",
        "th_cons": "下游消费者",
        "th_files": "文件",
        "sec_adr": "架构决策记录（ADR）",
        "no_adr": "暂无 ADR",
    },
}


def _esc(val: object) -> str:
    return html.escape(str(val if val is not None else ""))


def _cr_card(c: CrRecord) -> str:
    cls = "err" if c.priority == "P0" else ("warn" if c.priority == "P1" else "info")
    return (
        '<div class="card filter-item">'
        f'<div class="card-top"><code>{_esc(c.id)}</code>'
        f'<span class="badge {cls}">{_esc(c.priority)}</span></div>'
        f'<div class="card-title">{_esc(c.title)}</div>'
        f'<div class="card-meta">{_esc(c.from_module)} → {_esc(c.to_module)} · {_esc(c.status)}</div>'
        "</div>"
    )


def generate_dashboard(hub_dir: Path, out_path: Path | None = None, lang: str | None = None) -> Path:
    resolved_hub = hub_dir.resolve()
    snap = load_hub_snapshot(resolved_hub)
    if not (resolved_hub / "OWNERSHIP.yaml").is_file():
        raise RuntimeError(f"OWNERSHIP.yaml not found in {resolved_hub}")
    target = out_path.resolve() if out_path else (resolved_hub / "board" / "DASHBOARD.html")
    chosen = (lang or snap.language or "en").lower()
    t = _LABELS.get(chosen, _LABELS["en"])
    html_lang = "zh-CN" if chosen == "zh" else "en"

    module_rows: List[str] = []
    for mod_name, msnap in sorted(snap.modules.items()):
        badges: List[str] = []
        if msnap.drifts:
            for d in msnap.drifts:
                badges.append(
                    f'<span class="badge warn">NEEDS_SYNC {_esc(d.contract_id)}: {_esc(d.adapted_version)} → {_esc(d.current_version)}</span>'
                )
        else:
            badges.append('<span class="badge ok">OK</span>')
        if msnap.strip_before_merge:
            badges.append(f'<span class="badge err">STRIP_PENDING ({len(msnap.strip_before_merge)})</span>')
        if msnap.verification:
            v_sha = str(msnap.verification.get("sha", "")).strip()
            v_st = str(msnap.verification.get("status", "")).strip().upper()
            v_profs = msnap.verification.get("profiles", [])
            prof_txt = ", ".join(str(p) for p in v_profs) if isinstance(v_profs, list) and v_profs else v_st
            sha_ok = (
                bool(v_sha)
                and msnap.head_sha not in {"", "?", "TBD"}
                and (msnap.head_sha.startswith(v_sha) or v_sha.startswith(msnap.head_sha))
            )
            if v_st == "PASS" and (sha_ok or msnap.head_sha in {"", "?", "TBD"}):
                badges.append(f'<span class="badge ok">VERIFIED: {_esc(prof_txt)}</span>')
            else:
                badges.append(f'<span class="badge warn">VERIFY_STALE</span>')
        sync_html = " ".join(badges)
        blockers = "<br>".join(_esc(b) for b in msnap.blockers) or "—"
        st_cls = "ok" if msnap.status == "READY_FOR_MERGE" else ("err" if msnap.status == "BLOCKED" else "info")
        module_rows.append(
            f'<tr class="filter-item"><td><strong>{_esc(mod_name)}</strong></td>'
            f'<td><span class="badge {st_cls}">{_esc(msnap.status)}</span></td>'
            f"<td><code>{_esc(msnap.branch)}</code> @ <code>{_esc(msnap.head_sha)}</code></td>"
            f"<td>{sync_html}</td><td>{blockers}</td></tr>"
        )

    shim_section = ""
    if snap.shims:
        srows = "".join(
            f'<tr class="filter-item"><td>{_esc(s.module)}</td><td><code>{_esc(s.cr_id)}</code></td>'
            f"<td>{_esc(s.cr_status)}</td><td><code>{_esc(s.shim_path)}</code></td>"
            f'<td><span class="badge {"warn" if s.cleanup_due else "info"}">'
            f'{"CLEANUP_DUE" if s.cleanup_due else "WAIT_CR"}</span></td></tr>'
            for s in snap.shims
        )
        shim_section = (
            f"<section><h2>{_esc(t['sec_shim'])}</h2>"
            f"<table><thead><tr><th>{_esc(t['th_mod'])}</th><th>{_esc(t['th_cr'])}</th>"
            f"<th>{_esc(t['th_cr_st'])}</th><th>{_esc(t['th_path'])}</th><th>{_esc(t['th_act'])}</th></tr></thead>"
            f"<tbody>{srows}</tbody></table></section>"
        )

    col_open = "".join(_cr_card(c) for c in snap.crs if c.status in {"DRAFT", "OPEN"}) or f'<p class="muted">{_esc(t["none"])}</p>'
    col_prog = (
        "".join(_cr_card(c) for c in snap.crs if c.status in {"ACCEPTED", "IMPLEMENTING", "VERIFIED"})
        or f'<p class="muted">{_esc(t["none"])}</p>'
    )
    col_done = (
        "".join(_cr_card(c) for c in snap.crs if c.status in {"RESOLVED", "REJECTED", "DEFERRED"})
        or f'<p class="muted">{_esc(t["none"])}</p>'
    )

    def _contract_files_cell(cs) -> str:
        parts = [f"<code>{_esc(f)}</code>" for f in cs.files]
        if cs.linked_docs:
            parts.append(f'<div class="muted">docs: {_esc(", ".join(cs.linked_docs))}</div>')
        if cs.verify_cmd:
            parts.append(f'<div class="muted">verify: <code>{_esc(cs.verify_cmd)}</code></div>')
        return "<br>".join(parts)

    contract_rows = "".join(
        f'<tr class="filter-item"><td><code>{_esc(cid)}</code></td><td><strong>{_esc(cs.current_version)}</strong></td>'
        f"<td>{_esc(cs.owner)}</td><td>{_esc(', '.join(cs.consumers))}</td>"
        f"<td>{_contract_files_cell(cs)}</td></tr>"
        for cid, cs in sorted(snap.contracts.items())
    )
    sub_text = t["sub"]
    if snap.default_base_branch:
        sub_text += f" · base: {snap.default_base_branch}"
    adr_rows = "".join(
        f'<li class="filter-item"><code>{_esc(a.id)}</code> <span class="badge info">{_esc(a.status)}</span> {_esc(a.title)}</li>'
        for a in snap.adrs
    ) or f'<li class="muted">{_esc(t["no_adr"])}</li>'

    doc = f"""<!DOCTYPE html>
<html lang="{html_lang}" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_esc(snap.project)} — {_esc(t['page'])}</title>
<style>
  :root {{ --bg:#0f172a; --panel:#1e293b; --panel-alt:#0b1220; --line:#334155; --fg:#e2e8f0; --muted:#94a3b8;
           --ok:#166534; --ok-fg:#86efac; --warn:#854d0e; --warn-fg:#fde047;
           --err:#991b1b; --err-fg:#fca5a5; --info:#1e3a8a; --info-fg:#93c5fd; }}
  :root[data-theme="light"] {{ --bg:#f8fafc; --panel:#ffffff; --panel-alt:#f1f5f9; --line:#cbd5e1; --fg:#0f172a; --muted:#475569;
           --ok:#dcfce7; --ok-fg:#166534; --warn:#fef9c3; --warn-fg:#854d0e;
           --err:#fee2e2; --err-fg:#991b1b; --info:#dbeafe; --info-fg:#1e40af; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; padding:24px; font-family:system-ui,-apple-system,"Segoe UI",sans-serif;
          background:var(--bg); color:var(--fg); line-height:1.5; }}
  header {{ display:flex; flex-wrap:wrap; justify-content:space-between; align-items:flex-start; gap:12px; margin-bottom:16px; }}
  h1 {{ margin:0 0 4px; font-size:24px; }}
  h2 {{ margin:0 0 12px; font-size:17px; }}
  .sub {{ color:var(--muted); margin:0; font-size:13px; }}
  .controls {{ display:flex; flex-wrap:wrap; gap:10px; margin-bottom:18px; }}
  input[type="search"] {{ flex:1; min-width:240px; padding:9px 12px; border-radius:8px;
                          border:1px solid var(--line); background:var(--panel); color:var(--fg); font-size:13px; }}
  button {{ padding:8px 14px; border-radius:8px; border:1px solid var(--line);
            background:var(--panel); color:var(--fg); font-size:13px; cursor:pointer; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:12px; margin-bottom:18px; }}
  .kpi {{ background:var(--panel); border:1px solid var(--line); border-radius:10px; padding:14px 16px; }}
  .kpi .num {{ font-size:28px; font-weight:700; margin-top:4px; }}
  .kpi .lbl {{ font-size:12px; color:var(--muted); }}
  section {{ background:var(--panel); border:1px solid var(--line); border-radius:10px; padding:16px; margin-bottom:18px; overflow-x:auto; }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  th, td {{ text-align:left; padding:9px 10px; border-bottom:1px solid var(--line); vertical-align:top; }}
  th {{ color:var(--muted); font-weight:600; }}
  code {{ background:var(--panel-alt); padding:2px 5px; border-radius:4px; font-size:12px; }}
  .badge {{ display:inline-block; padding:2px 8px; border-radius:999px; font-size:11px; font-weight:600; }}
  .ok {{ background:var(--ok); color:var(--ok-fg); }}
  .warn {{ background:var(--warn); color:var(--warn-fg); }}
  .err {{ background:var(--err); color:var(--err-fg); }}
  .info {{ background:var(--info); color:var(--info-fg); }}
  .kanban {{ display:grid; grid-template-columns:repeat(3,1fr); gap:12px; }}
  .col {{ background:var(--panel-alt); border:1px solid var(--line); border-radius:8px; padding:10px; min-height:100px; }}
  .col h3 {{ margin:0 0 8px; font-size:13px; color:var(--muted); }}
  .card {{ background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:10px; margin-bottom:8px; }}
  .card-top {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:4px; }}
  .card-title {{ font-size:13px; font-weight:600; margin-bottom:4px; }}
  .card-meta {{ font-size:11px; color:var(--muted); }}
  .muted {{ color:var(--muted); font-size:12px; }}
  .hidden {{ display:none !important; }}
  @media (max-width:860px) {{ .kanban {{ grid-template-columns:1fr; }} }}
</style>
</head>
<body>
  <header>
    <div>
      <h1>{_esc(snap.project)} — {_esc(t['page'])}</h1>
      <p class="sub">{_esc(sub_text)}</p>
    </div>
    <button id="themeBtn" type="button">{_esc(t['theme'])}</button>
  </header>

  <div class="controls">
    <input id="filterInput" type="search" placeholder="{_esc(t['search'])}" aria-label="Filter dashboard">
  </div>

  <div class="kpis">
    <div class="kpi"><div class="lbl">{_esc(t['kpi_mod'])}</div><div class="num">{len(snap.modules)}</div></div>
    <div class="kpi"><div class="lbl">{_esc(t['kpi_con'])}</div><div class="num">{len(snap.contracts)}</div></div>
    <div class="kpi"><div class="lbl">{_esc(t['kpi_drift'])}</div><div class="num">{len(snap.drifts)}</div></div>
    <div class="kpi"><div class="lbl">{_esc(t['kpi_cr'])}</div><div class="num">{len(snap.active_high_crs)}</div></div>
    <div class="kpi"><div class="lbl">{_esc(t['kpi_shim'])}</div><div class="num">{len(snap.cleanup_due_shims)}</div></div>
  </div>

  <section>
    <h2>{_esc(t['sec_mod'])}</h2>
    <table><thead><tr><th>{_esc(t['th_mod'])}</th><th>{_esc(t['th_st'])}</th><th>{_esc(t['th_br'])}</th><th>{_esc(t['th_sync'])}</th><th>{_esc(t['th_blk'])}</th></tr></thead>
    <tbody>{''.join(module_rows)}</tbody></table>
  </section>

  <section>
    <h2>{_esc(t['sec_cr'])}</h2>
    <div class="kanban">
      <div class="col"><h3>{_esc(t['col_open'])}</h3>{col_open}</div>
      <div class="col"><h3>{_esc(t['col_prog'])}</h3>{col_prog}</div>
      <div class="col"><h3>{_esc(t['col_done'])}</h3>{col_done}</div>
    </div>
  </section>

  {shim_section}

  <section>
    <h2>{_esc(t['sec_con'])}</h2>
    <table><thead><tr><th>{_esc(t['th_cid'])}</th><th>{_esc(t['th_ver'])}</th><th>{_esc(t['th_own'])}</th><th>{_esc(t['th_cons'])}</th><th>{_esc(t['th_files'])}</th></tr></thead>
    <tbody>{contract_rows}</tbody></table>
  </section>

  <section>
    <h2>{_esc(t['sec_adr'])}</h2>
    <ul>{adr_rows}</ul>
  </section>

<script>
(function() {{
  var root = document.documentElement;
  document.getElementById("themeBtn").addEventListener("click", function() {{
    root.setAttribute("data-theme", root.getAttribute("data-theme") === "dark" ? "light" : "dark");
  }});
  var input = document.getElementById("filterInput");
  input.addEventListener("input", function() {{
    var q = input.value.trim().toLowerCase();
    var items = document.querySelectorAll(".filter-item");
    for (var i = 0; i < items.length; i++) {{
      var txt = (items[i].textContent || "").toLowerCase();
      items[i].classList.toggle("hidden", q !== "" && txt.indexOf(q) === -1);
    }}
  }});
}})();
</script>
</body>
</html>
"""
    doc = "\n".join(line.rstrip() for line in doc.splitlines()) + "\n"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(doc, encoding="utf-8")
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate offline HTML dashboard for agent_hub.")
    parser.add_argument("--hub", help="Path to agent_hub directory (auto-discovered if omitted)")
    parser.add_argument("--out", help="Output HTML path (default: <hub>/board/DASHBOARD.html)")
    parser.add_argument("--lang", choices=["en", "zh"], help="Output language override (defaults to OWNERSHIP.yaml)")
    parser.add_argument("--open", action="store_true", help="Auto-open dashboard in browser (WSL/Windows/macOS/Linux)")
    args = parser.parse_args()

    try:
        out_path = generate_dashboard(
            resolve_hub_dir(args.hub),
            Path(args.out) if args.out else None,
            lang=args.lang,
        )
    except RuntimeError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2
    print(f"[OK] Generated dashboard {out_path}")
    win_path = to_windows_path(out_path)
    if win_path and win_path != str(out_path):
        print(f"[TIP] Windows path: {win_path}")
    if args.open:
        ok, msg = open_in_browser(out_path)
        print(f"[{'OK' if ok else 'INFO'}] {msg}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
