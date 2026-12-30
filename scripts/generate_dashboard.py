#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Generate a clean, minimalist single-file offline HTML dashboard (EN/ZH, search, quick filters, theme toggle)."""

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
        "page": "Agent Hub",
        "sub": "Git-native multi-agent collaboration board · offline & zero-dependency",
        "search": "Filter modules, CRs, contracts, or status...",
        "theme_dark": "Dark",
        "theme_light": "Light",
        "chip_all": "All",
        "chip_drift": "NEEDS_SYNC",
        "chip_p0": "P0",
        "chip_shim": "CLEANUP_DUE",
        "kpi_mod": "Modules",
        "kpi_con": "Contracts",
        "kpi_drift": "Contract Drift",
        "kpi_cr": "Active P0/P1 CRs",
        "kpi_shim": "Shims Due",
        "sec_mod": "Modules",
        "th_mod": "Module",
        "th_st": "Status",
        "th_br": "Branch / Commit",
        "th_sync": "Sync & Checks",
        "th_blk": "Blockers",
        "sec_cr": "Change Requests",
        "col_open": "Open",
        "col_prog": "In Progress",
        "col_done": "Closed / Deferred",
        "none": "None",
        "sec_shim": "Temporary Shims",
        "th_cr": "Linked CR",
        "th_cr_st": "CR Status",
        "th_path": "Shim Path",
        "th_act": "Action",
        "sec_con": "Shared Contracts",
        "th_cid": "Contract",
        "th_ver": "Version",
        "th_own": "Owner",
        "th_cons": "Consumers",
        "th_files": "Files & Verification",
        "sec_adr": "Architecture Decisions",
        "no_adr": "No ADRs recorded yet.",
        "empty_search": "No matching items.",
    },
    "zh": {
        "page": "Agent Hub",
        "sub": "Git 原生多 Agent 协作看板 · 离线单文件 · 零外部依赖",
        "search": "筛选模块、CR、契约或状态...",
        "theme_dark": "暗色",
        "theme_light": "亮色",
        "chip_all": "全部",
        "chip_drift": "NEEDS_SYNC",
        "chip_p0": "P0",
        "chip_shim": "CLEANUP_DUE",
        "kpi_mod": "模块",
        "kpi_con": "公共契约",
        "kpi_drift": "契约漂移",
        "kpi_cr": "活跃 P0/P1 CR",
        "kpi_shim": "待清理 Shim",
        "sec_mod": "模块状态",
        "th_mod": "模块",
        "th_st": "状态",
        "th_br": "分支 / 提交",
        "th_sync": "同步与校验",
        "th_blk": "阻塞项",
        "sec_cr": "跨模块变更单 (CR)",
        "col_open": "待处理",
        "col_prog": "进行中",
        "col_done": "已闭环 / 挂起",
        "none": "暂无",
        "sec_shim": "临时适配层 (Shims)",
        "th_cr": "关联 CR",
        "th_cr_st": "CR 状态",
        "th_path": "路径",
        "th_act": "动作",
        "sec_con": "公共契约注册表",
        "th_cid": "契约",
        "th_ver": "版本",
        "th_own": "Owner",
        "th_cons": "消费者",
        "th_files": "文件与校验",
        "sec_adr": "架构决策记录 (ADR)",
        "no_adr": "暂无 ADR 记录",
        "empty_search": "没有匹配项",
    },
}

_ICON_HUB = (
    '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<rect x="3" y="3" width="7" height="7" rx="1.5"/>'
    '<rect x="14" y="3" width="7" height="7" rx="1.5"/>'
    '<rect x="14" y="14" width="7" height="7" rx="1.5"/>'
    '<rect x="3" y="14" width="7" height="7" rx="1.5"/>'
    '<path d="M10 6.5h4M17.5 10v4M14 17.5h-4M6.5 14v-4"/></svg>'
)

_ICON_SEARCH = (
    '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>'
)

_ICON_MOON = (
    '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>'
)

_ICON_SUN = (
    '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41'
    'M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>'
)


def _esc(val: object) -> str:
    return html.escape(str(val if val is not None else ""))


def _pill(text: str, tone: str, dot: bool = False) -> str:
    dot_html = '<span class="dot" aria-hidden="true"></span>' if dot else ""
    return f'<span class="pill {tone}">{dot_html}{_esc(text)}</span>'


def _module_tone(status: str) -> str:
    if status == "READY_FOR_MERGE":
        return "ok"
    if status == "BLOCKED":
        return "err"
    if status == "ACTIVE":
        return "info"
    return "neutral"


def _adr_tone(status: str) -> str:
    if status == "ACCEPTED":
        return "ok"
    if status == "PROPOSED":
        return "info"
    return "neutral"


def _cr_card(c: CrRecord) -> str:
    tone = "err" if c.priority == "P0" else ("warn" if c.priority == "P1" else "info")
    return (
        f'<article class="card pri-{tone} filter-item">'
        f'<div class="card-top"><code class="id">{_esc(c.id)}</code>{_pill(c.priority, tone)}</div>'
        f'<div class="card-title">{_esc(c.title)}</div>'
        f'<div class="card-meta">'
        f'<span>{_esc(c.from_module)}</span>'
        f'<span class="arrow">→</span>'
        f'<span>{_esc(c.to_module)}</span>'
        f'<span class="sep">·</span>'
        f'<span class="st">{_esc(c.status)}</span>'
        f"</div></article>"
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
                    _pill(f"NEEDS_SYNC {d.contract_id} {d.adapted_version}→{d.current_version}", "warn", dot=True)
                )
        else:
            badges.append(_pill("OK", "ok", dot=True))
        if msnap.strip_before_merge:
            badges.append(_pill(f"STRIP_PENDING ({len(msnap.strip_before_merge)})", "err", dot=True))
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
                badges.append(_pill(f"VERIFIED: {prof_txt}", "ok"))
            else:
                badges.append(_pill("VERIFY_STALE", "warn"))
        blockers_html = (
            "<div class=\"blocker-list\">"
            + "".join(f"<span>{_esc(b)}</span>" for b in msnap.blockers)
            + "</div>"
            if msnap.blockers
            else '<span class="muted">—</span>'
        )
        module_rows.append(
            '<tr class="filter-item">'
            f'<td><span class="mod-name">{_esc(mod_name)}</span></td>'
            f'<td>{_pill(msnap.status, _module_tone(msnap.status), dot=True)}</td>'
            f'<td><span class="ref"><code>{_esc(msnap.branch)}</code><span class="at">@</span><code class="sha">{_esc(msnap.head_sha)}</code></span></td>'
            f'<td><div class="badge-group">{"".join(badges)}</div></td>'
            f"<td>{blockers_html}</td></tr>"
        )

    shim_section = ""
    if snap.shims:
        srows = "".join(
            '<tr class="filter-item">'
            f'<td><span class="mod-name">{_esc(s.module)}</span></td>'
            f'<td><code>{_esc(s.cr_id)}</code></td>'
            f'<td>{_pill(s.cr_status, "ok" if s.cr_status == "RESOLVED" else "neutral")}</td>'
            f'<td><code class="path">{_esc(s.shim_path)}</code></td>'
            f'<td>{_pill("CLEANUP_DUE" if s.cleanup_due else "WAIT_CR", "warn" if s.cleanup_due else "info", dot=True)}</td></tr>'
            for s in snap.shims
        )
        shim_section = (
            '<section class="panel">'
            f'<div class="sec-head"><h2>{_esc(t["sec_shim"])}</h2><span class="count">{len(snap.shims)}</span></div>'
            '<div class="table-wrap"><table><thead><tr>'
            f'<th>{_esc(t["th_mod"])}</th><th>{_esc(t["th_cr"])}</th>'
            f'<th>{_esc(t["th_cr_st"])}</th><th>{_esc(t["th_path"])}</th><th>{_esc(t["th_act"])}</th>'
            f"</tr></thead><tbody>{srows}</tbody></table></div></section>"
        )

    open_list = [c for c in snap.crs if c.status in {"DRAFT", "OPEN"}]
    prog_list = [c for c in snap.crs if c.status in {"ACCEPTED", "IMPLEMENTING", "VERIFIED"}]
    done_list = [c for c in snap.crs if c.status in {"RESOLVED", "REJECTED", "DEFERRED"}]

    col_open = "".join(_cr_card(c) for c in open_list) or f'<p class="empty">{_esc(t["none"])}</p>'
    col_prog = "".join(_cr_card(c) for c in prog_list) or f'<p class="empty">{_esc(t["none"])}</p>'
    col_done = "".join(_cr_card(c) for c in done_list) or f'<p class="empty">{_esc(t["none"])}</p>'

    def _contract_files_cell(cs) -> str:
        items = [f'<div class="meta-line"><code class="path">{_esc(f)}</code></div>' for f in cs.files]
        if cs.linked_docs:
            items.append(f'<div class="meta-line muted">docs: {_esc(", ".join(cs.linked_docs))}</div>')
        if cs.verify_cmd:
            items.append(f'<div class="meta-line muted">verify: <code>{_esc(cs.verify_cmd)}</code></div>')
        return "".join(items)

    def _consumer_chips(cs) -> str:
        return "".join(f'<span class="micro-chip">{_esc(c)}</span>' for c in cs.consumers)

    contract_rows = "".join(
        '<tr class="filter-item">'
        f'<td><code class="id">{_esc(cid)}</code></td>'
        f'<td>{_pill("v" + cs.current_version, "info")}</td>'
        f'<td>{_esc(cs.owner)}</td>'
        f'<td><div class="chip-row">{_consumer_chips(cs)}</div></td>'
        f'<td>{_contract_files_cell(cs)}</td></tr>'
        for cid, cs in sorted(snap.contracts.items())
    )

    if snap.adrs:
        adr_items: List[str] = []
        for a in snap.adrs:
            mods_html = (
                '<div class="chip-row">'
                + "".join(f'<span class="micro-chip">{_esc(m)}</span>' for m in a.affected_modules)
                + "</div>"
                if a.affected_modules
                else ""
            )
            adr_items.append(
                '<li class="adr-row filter-item">'
                '<div class="adr-main">'
                f'<code class="id">{_esc(a.id)}</code>'
                f'{_pill(a.status, _adr_tone(a.status), dot=True)}'
                f'<span class="adr-title">{_esc(a.title)}</span>'
                f"</div>{mods_html}</li>"
            )
        adr_html = f'<ul class="adr-list">{"".join(adr_items)}</ul>'
    else:
        adr_html = f'<p class="empty">{_esc(t["no_adr"])}</p>'

    base_pill = (
        f'<span class="base-pill">base: <code>{_esc(snap.default_base_branch)}</code></span>'
        if snap.default_base_branch
        else ""
    )

    drift_cls = " kpi-warn" if snap.drifts else ""
    cr_cls = " kpi-err" if snap.active_high_crs else ""
    shim_cls = " kpi-warn" if snap.cleanup_due_shims else ""

    doc = f"""<!DOCTYPE html>
<html lang="{html_lang}" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_esc(snap.project)} — {_esc(t['page'])}</title>
<style>
  :root {{
    --bg:#f6f7f9;
    --surface:#ffffff;
    --surface-sub:#f1f3f6;
    --surface-hover:#f8f9fb;
    --border:#e4e7ec;
    --border-strong:#d0d5dd;
    --text:#101828;
    --text-2:#475467;
    --text-muted:#667085;
    --accent:#2563eb;
    --ok-bg:#ecfdf3; --ok-fg:#067647; --ok-dot:#12b76a;
    --warn-bg:#fffaeb; --warn-fg:#b54708; --warn-dot:#f79009;
    --err-bg:#fef3f2; --err-fg:#b42318; --err-dot:#f04438;
    --info-bg:#eff8ff; --info-fg:#175cd3; --info-dot:#2e90fa;
    --neutral-bg:#f2f4f7; --neutral-fg:#344054; --neutral-dot:#98a2b3;
    --shadow:0 1px 2px rgba(16,24,40,0.04);
  }}
  :root[data-theme="dark"] {{
    --bg:#0b0f17;
    --surface:#121826;
    --surface-sub:#0e131f;
    --surface-hover:#171f30;
    --border:#222c40;
    --border-strong:#2f3c56;
    --text:#f2f4f7;
    --text-2:#cbd5e1;
    --text-muted:#8a99b2;
    --accent:#60a5fa;
    --ok-bg:rgba(18,183,106,0.14); --ok-fg:#6ce9a6; --ok-dot:#32d583;
    --warn-bg:rgba(247,144,9,0.14); --warn-fg:#fec84b; --warn-dot:#fdb022;
    --err-bg:rgba(240,68,56,0.15); --err-fg:#fda29b; --err-dot:#f97066;
    --info-bg:rgba(46,144,250,0.14); --info-fg:#84caff; --info-dot:#53b1fd;
    --neutral-bg:rgba(148,163,184,0.14); --neutral-fg:#cbd5e1; --neutral-dot:#94a3b8;
    --shadow:0 1px 2px rgba(0,0,0,0.28);
  }}
  * {{ box-sizing:border-box; }}
  body {{
    margin:0;
    font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Inter,"PingFang SC","Microsoft YaHei",sans-serif;
    background:var(--bg);
    color:var(--text);
    line-height:1.5;
    -webkit-font-smoothing:antialiased;
  }}
  code {{
    font-family:ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace;
    font-size:12px;
    background:var(--surface-sub);
    color:var(--text);
    padding:2px 6px;
    border-radius:6px;
    border:1px solid var(--border);
  }}
  .wrap {{ max-width:1180px; margin:0 auto; padding:28px 24px 56px; }}
  header {{
    display:flex;
    flex-wrap:wrap;
    justify-content:space-between;
    align-items:flex-start;
    gap:16px;
    margin-bottom:20px;
  }}
  .brand-row {{ display:flex; align-items:center; gap:10px; flex-wrap:wrap; }}
  .logo {{
    display:inline-flex;
    align-items:center;
    justify-content:center;
    width:36px;
    height:36px;
    border-radius:10px;
    background:var(--surface);
    border:1px solid var(--border);
    color:var(--accent);
    box-shadow:var(--shadow);
  }}
  h1 {{ margin:0; font-size:22px; font-weight:700; letter-spacing:-0.02em; }}
  .sub {{ margin:6px 0 0; font-size:13px; color:var(--text-muted); }}
  .base-pill {{
    font-size:12px;
    color:var(--text-2);
    background:var(--surface);
    border:1px solid var(--border);
    border-radius:999px;
    padding:2px 9px;
    display:inline-flex;
    align-items:center;
    gap:4px;
  }}
  .base-pill code {{ border:none; background:transparent; padding:0; font-size:11.5px; color:var(--text); font-weight:600; }}
  .theme-btn {{
    display:inline-flex;
    align-items:center;
    gap:7px;
    padding:8px 13px;
    border-radius:9px;
    border:1px solid var(--border);
    background:var(--surface);
    color:var(--text-2);
    font-size:13px;
    font-weight:500;
    cursor:pointer;
    box-shadow:var(--shadow);
    transition:border-color 0.15s,color 0.15s,background 0.15s;
  }}
  .theme-btn:hover {{ border-color:var(--border-strong); color:var(--text); background:var(--surface-hover); }}
  .toolbar {{
    display:flex;
    flex-wrap:wrap;
    align-items:center;
    gap:10px;
    margin-bottom:20px;
  }}
  .search-box {{
    position:relative;
    flex:1;
    min-width:240px;
    display:flex;
    align-items:center;
  }}
  .search-icon {{
    position:absolute;
    left:12px;
    color:var(--text-muted);
    display:flex;
    pointer-events:none;
  }}
  .search-box input {{
    width:100%;
    padding:9px 40px 9px 36px;
    border-radius:10px;
    border:1px solid var(--border);
    background:var(--surface);
    color:var(--text);
    font-size:13px;
    outline:none;
    box-shadow:var(--shadow);
    transition:border-color 0.15s,box-shadow 0.15s;
  }}
  .search-box input:focus {{ border-color:var(--accent); box-shadow:0 0 0 3px rgba(37,99,235,0.12); }}
  .search-box input::placeholder {{ color:var(--text-muted); }}
  .kbd {{
    position:absolute;
    right:10px;
    font-size:11px;
    color:var(--text-muted);
    background:var(--surface-sub);
    border:1px solid var(--border);
    border-radius:5px;
    padding:1px 6px;
    pointer-events:none;
    font-family:ui-monospace,SFMono-Regular,Menlo,monospace;
  }}
  .quick-filters {{ display:flex; flex-wrap:wrap; gap:6px; }}
  .qchip {{
    padding:6px 11px;
    border-radius:999px;
    border:1px solid var(--border);
    background:var(--surface);
    color:var(--text-2);
    font-size:12px;
    font-weight:500;
    cursor:pointer;
    transition:all 0.15s;
  }}
  .qchip:hover {{ border-color:var(--border-strong); color:var(--text); }}
  .qchip.active {{ background:var(--text); color:var(--surface); border-color:var(--text); }}
  .kpis {{
    display:grid;
    grid-template-columns:repeat(5,minmax(0,1fr));
    gap:12px;
    margin-bottom:20px;
  }}
  .kpi {{
    background:var(--surface);
    border:1px solid var(--border);
    border-radius:12px;
    padding:14px 16px;
    box-shadow:var(--shadow);
  }}
  .kpi .lbl {{ font-size:12px; color:var(--text-muted); font-weight:500; }}
  .kpi .num {{
    margin-top:6px;
    font-size:26px;
    font-weight:700;
    letter-spacing:-0.02em;
    font-variant-numeric:tabular-nums;
    line-height:1.1;
  }}
  .kpi-warn .num {{ color:var(--warn-fg); }}
  .kpi-err .num {{ color:var(--err-fg); }}
  .panel {{
    background:var(--surface);
    border:1px solid var(--border);
    border-radius:14px;
    padding:18px 20px;
    margin-bottom:16px;
    box-shadow:var(--shadow);
  }}
  .sec-head {{
    display:flex;
    align-items:center;
    gap:8px;
    margin-bottom:14px;
  }}
  .sec-head h2 {{ margin:0; font-size:15px; font-weight:650; letter-spacing:-0.01em; }}
  .count {{
    font-size:11.5px;
    font-weight:600;
    color:var(--text-muted);
    background:var(--surface-sub);
    border:1px solid var(--border);
    border-radius:999px;
    padding:1px 8px;
    font-variant-numeric:tabular-nums;
  }}
  .table-wrap {{ overflow-x:auto; margin:0 -4px; padding:0 4px; }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  th {{
    text-align:left;
    padding:8px 10px 10px;
    font-size:11.5px;
    font-weight:600;
    color:var(--text-muted);
    border-bottom:1px solid var(--border);
    white-space:nowrap;
  }}
  td {{
    padding:12px 10px;
    border-bottom:1px solid var(--border);
    vertical-align:top;
    color:var(--text-2);
  }}
  tbody tr:last-child td {{ border-bottom:none; }}
  tbody tr:hover td {{ background:var(--surface-hover); }}
  .mod-name {{ font-weight:600; color:var(--text); }}
  .ref {{ display:inline-flex; align-items:center; gap:4px; white-space:nowrap; }}
  .ref .at {{ color:var(--text-muted); font-size:11px; }}
  .ref .sha {{ color:var(--text-2); }}
  .badge-group {{ display:flex; flex-wrap:wrap; gap:6px; }}
  .blocker-list {{ display:flex; flex-direction:column; gap:4px; font-size:12.5px; color:var(--text-2); }}
  .pill {{
    display:inline-flex;
    align-items:center;
    gap:5px;
    padding:2px 8px;
    border-radius:999px;
    font-size:11.5px;
    font-weight:600;
    line-height:1.4;
    white-space:nowrap;
  }}
  .pill .dot {{ width:6px; height:6px; border-radius:50%; flex-shrink:0; }}
  .pill.ok {{ background:var(--ok-bg); color:var(--ok-fg); }}
  .pill.ok .dot {{ background:var(--ok-dot); }}
  .pill.warn {{ background:var(--warn-bg); color:var(--warn-fg); }}
  .pill.warn .dot {{ background:var(--warn-dot); }}
  .pill.err {{ background:var(--err-bg); color:var(--err-fg); }}
  .pill.err .dot {{ background:var(--err-dot); }}
  .pill.info {{ background:var(--info-bg); color:var(--info-fg); }}
  .pill.info .dot {{ background:var(--info-dot); }}
  .pill.neutral {{ background:var(--neutral-bg); color:var(--neutral-fg); }}
  .pill.neutral .dot {{ background:var(--neutral-dot); }}
  .kanban {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; }}
  .col {{
    background:var(--surface-sub);
    border:1px solid var(--border);
    border-radius:11px;
    padding:12px;
    min-height:110px;
  }}
  .col-head {{
    display:flex;
    align-items:center;
    justify-content:space-between;
    margin-bottom:10px;
    padding:0 2px;
  }}
  .col-head h3 {{ margin:0; font-size:12.5px; font-weight:600; color:var(--text-2); }}
  .card {{
    background:var(--surface);
    border:1px solid var(--border);
    border-left:3px solid var(--border-strong);
    border-radius:9px;
    padding:11px 12px;
    margin-bottom:8px;
    box-shadow:var(--shadow);
  }}
  .card:last-child {{ margin-bottom:0; }}
  .card.pri-err {{ border-left-color:var(--err-dot); }}
  .card.pri-warn {{ border-left-color:var(--warn-dot); }}
  .card.pri-info {{ border-left-color:var(--info-dot); }}
  .card-top {{ display:flex; justify-content:space-between; align-items:center; gap:8px; margin-bottom:6px; }}
  .id {{ font-weight:600; font-size:11.5px; }}
  .card-title {{ font-size:13px; font-weight:550; color:var(--text); margin-bottom:6px; line-height:1.45; }}
  .card-meta {{ display:flex; flex-wrap:wrap; align-items:center; gap:4px; font-size:11.5px; color:var(--text-muted); }}
  .card-meta .arrow, .card-meta .sep {{ opacity:0.6; }}
  .card-meta .st {{ font-weight:600; color:var(--text-2); }}
  .chip-row {{ display:flex; flex-wrap:wrap; gap:5px; }}
  .micro-chip {{
    font-size:11.5px;
    color:var(--text-2);
    background:var(--surface-sub);
    border:1px solid var(--border);
    border-radius:6px;
    padding:1px 7px;
  }}
  .meta-line {{ margin-bottom:4px; }}
  .meta-line:last-child {{ margin-bottom:0; }}
  .path {{ word-break:break-all; }}
  .adr-list {{ list-style:none; margin:0; padding:0; display:flex; flex-direction:column; gap:8px; }}
  .adr-row {{
    display:flex;
    flex-wrap:wrap;
    align-items:center;
    justify-content:space-between;
    gap:10px;
    padding:11px 14px;
    border:1px solid var(--border);
    border-radius:10px;
    background:var(--surface-sub);
  }}
  .adr-main {{ display:flex; flex-wrap:wrap; align-items:center; gap:8px; }}
  .adr-title {{ font-size:13px; font-weight:500; color:var(--text); }}
  .muted {{ color:var(--text-muted); font-size:12px; }}
  .empty {{ margin:4px 0; font-size:12.5px; color:var(--text-muted); }}
  .hidden {{ display:none !important; }}
  @media (max-width:960px) {{
    .kpis {{ grid-template-columns:repeat(3,minmax(0,1fr)); }}
    .kanban {{ grid-template-columns:1fr; }}
  }}
  @media (max-width:600px) {{
    .wrap {{ padding:18px 14px 40px; }}
    .kpis {{ grid-template-columns:repeat(2,minmax(0,1fr)); }}
  }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <div class="brand-row">
        <span class="logo">{_ICON_HUB}</span>
        <h1>{_esc(snap.project)}</h1>
        {base_pill}
      </div>
      <p class="sub">{_esc(t['sub'])}</p>
    </div>
    <button id="themeBtn" class="theme-btn" type="button" aria-label="Toggle theme">
      <span id="themeIcon">{_ICON_MOON}</span>
      <span id="themeLabel">{_esc(t['theme_dark'])}</span>
    </button>
  </header>

  <div class="toolbar">
    <div class="search-box">
      <span class="search-icon">{_ICON_SEARCH}</span>
      <input id="filterInput" type="search" placeholder="{_esc(t['search'])}" aria-label="Filter dashboard">
      <span class="kbd">/</span>
    </div>
    <div class="quick-filters" role="group" aria-label="Quick filters">
      <button class="qchip active" type="button" data-q="">{_esc(t['chip_all'])}</button>
      <button class="qchip" type="button" data-q="NEEDS_SYNC">{_esc(t['chip_drift'])}</button>
      <button class="qchip" type="button" data-q="P0">{_esc(t['chip_p0'])}</button>
      <button class="qchip" type="button" data-q="CLEANUP_DUE">{_esc(t['chip_shim'])}</button>
    </div>
  </div>

  <div class="kpis">
    <div class="kpi"><div class="lbl">{_esc(t['kpi_mod'])}</div><div class="num">{len(snap.modules)}</div></div>
    <div class="kpi"><div class="lbl">{_esc(t['kpi_con'])}</div><div class="num">{len(snap.contracts)}</div></div>
    <div class="kpi{drift_cls}"><div class="lbl">{_esc(t['kpi_drift'])}</div><div class="num">{len(snap.drifts)}</div></div>
    <div class="kpi{cr_cls}"><div class="lbl">{_esc(t['kpi_cr'])}</div><div class="num">{len(snap.active_high_crs)}</div></div>
    <div class="kpi{shim_cls}"><div class="lbl">{_esc(t['kpi_shim'])}</div><div class="num">{len(snap.cleanup_due_shims)}</div></div>
  </div>

  <section class="panel">
    <div class="sec-head"><h2>{_esc(t['sec_mod'])}</h2><span class="count">{len(snap.modules)}</span></div>
    <div class="table-wrap">
      <table>
        <thead><tr><th>{_esc(t['th_mod'])}</th><th>{_esc(t['th_st'])}</th><th>{_esc(t['th_br'])}</th><th>{_esc(t['th_sync'])}</th><th>{_esc(t['th_blk'])}</th></tr></thead>
        <tbody>{''.join(module_rows)}</tbody>
      </table>
    </div>
  </section>

  <section class="panel">
    <div class="sec-head"><h2>{_esc(t['sec_cr'])}</h2><span class="count">{len(snap.crs)}</span></div>
    <div class="kanban">
      <div class="col"><div class="col-head"><h3>{_esc(t['col_open'])}</h3><span class="count">{len(open_list)}</span></div>{col_open}</div>
      <div class="col"><div class="col-head"><h3>{_esc(t['col_prog'])}</h3><span class="count">{len(prog_list)}</span></div>{col_prog}</div>
      <div class="col"><div class="col-head"><h3>{_esc(t['col_done'])}</h3><span class="count">{len(done_list)}</span></div>{col_done}</div>
    </div>
  </section>

  {shim_section}

  <section class="panel">
    <div class="sec-head"><h2>{_esc(t['sec_con'])}</h2><span class="count">{len(snap.contracts)}</span></div>
    <div class="table-wrap">
      <table>
        <thead><tr><th>{_esc(t['th_cid'])}</th><th>{_esc(t['th_ver'])}</th><th>{_esc(t['th_own'])}</th><th>{_esc(t['th_cons'])}</th><th>{_esc(t['th_files'])}</th></tr></thead>
        <tbody>{contract_rows}</tbody>
      </table>
    </div>
  </section>

  <section class="panel">
    <div class="sec-head"><h2>{_esc(t['sec_adr'])}</h2><span class="count">{len(snap.adrs)}</span></div>
    {adr_html}
  </section>
</div>

<script>
(function() {{
  var root = document.documentElement;
  var iconEl = document.getElementById("themeIcon");
  var labelEl = document.getElementById("themeLabel");
  var moonSvg = '{_ICON_MOON}';
  var sunSvg = '{_ICON_SUN}';
  var darkText = {t['theme_dark']!r};
  var lightText = {t['theme_light']!r};

  function applyTheme(theme) {{
    root.setAttribute("data-theme", theme);
    if (theme === "dark") {{
      iconEl.innerHTML = sunSvg;
      labelEl.textContent = lightText;
    }} else {{
      iconEl.innerHTML = moonSvg;
      labelEl.textContent = darkText;
    }}
  }}

  try {{
    var saved = localStorage.getItem("agent-hub-theme");
    if (saved === "dark" || saved === "light") {{ applyTheme(saved); }}
  }} catch (e) {{}}

  document.getElementById("themeBtn").addEventListener("click", function() {{
    var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    applyTheme(next);
    try {{ localStorage.setItem("agent-hub-theme", next); }} catch (e) {{}}
  }});

  var input = document.getElementById("filterInput");
  var chips = document.querySelectorAll(".qchip");
  var items = document.querySelectorAll(".filter-item");

  function runFilter(raw) {{
    var q = (raw || "").trim().toLowerCase();
    for (var i = 0; i < items.length; i++) {{
      var txt = (items[i].textContent || "").toLowerCase();
      items[i].classList.toggle("hidden", q !== "" && txt.indexOf(q) === -1);
    }}
    for (var j = 0; j < chips.length; j++) {{
      var cq = (chips[j].getAttribute("data-q") || "").toLowerCase();
      chips[j].classList.toggle("active", cq === q);
    }}
  }}

  input.addEventListener("input", function() {{ runFilter(input.value); }});
  for (var k = 0; k < chips.length; k++) {{
    chips[k].addEventListener("click", function() {{
      var q = this.getAttribute("data-q") || "";
      input.value = q;
      runFilter(q);
    }});
  }}
  document.addEventListener("keydown", function(ev) {{
    if (ev.key === "/" && document.activeElement !== input) {{
      ev.preventDefault();
      input.focus();
    }} else if (ev.key === "Escape" && (input.value !== "" || document.activeElement === input)) {{
      input.value = "";
      runFilter("");
      input.blur();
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
