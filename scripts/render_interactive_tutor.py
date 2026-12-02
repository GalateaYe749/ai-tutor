#!/usr/bin/env python3
"""Compile a structured textbook JSON spec into a self-contained Visual Interactive Textbook HTML app,
and optionally export a clean printable A4 PDF from the SAME single-source JSON spec.

v3.7 Upgrades (Multi-Source Slide Reconcile + Attention Allocation + Clickable PDF & Mobile + CourseHub):
- Static PDF Polish: strip cloze-mask prompts, native PDF clickable `id` formula links & Page-1 index, `--pdf-preset L1|L2|L3`.
- Mobile Portrait Mode (`@media (max-width: 640px)`): auto-collapsed sidebars + single-hand controls.
- Three-Source Reconcile (`source_reconcile`, `source_tags`, `attention_tier`) & Cross-Chapter Bridges (`chapter_links`).
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from render_handout_pdf import HTML_TEMPLATE as PDF_HTML_TEMPLATE  # noqa: E402
from render_handout_pdf import render_offline_math, render_pdf  # noqa: E402


GRADE_META = {
    "S": ("🔴S 必考", "badge-s"),
    "A": ("🟡A 常考", "badge-a"),
    "B": ("🔵B 地基", "badge-b"),
    "C": ("⚪C 选考", "badge-c"),
}

ATTN_META = {
    "high": ("🔥 高投入核心", "attn-high"),
    "mid": ("⚖️ 中段实践", "attn-mid"),
    "low": ("⚡ 轻扫收口", "attn-low"),
}


def render_grades(grades: list[str]) -> str:
    chips = []
    for g in grades:
        label, cls = GRADE_META.get(g.upper(), (g, "badge-c"))
        chips.append(f'<span class="badge {cls}">{html.escape(label)}</span>')
    return "".join(chips)


def render_attention_and_sources(sec: dict) -> str:
    chips = []
    tier = (sec.get("attention_tier") or "").lower()
    if tier in ATTN_META:
        lbl, cls = ATTN_META[tier]
        chips.append(f'<span class="attn-pill {cls}">{lbl}</span>')
    for tag in sec.get("source_tags", []) or []:
        chips.append(f'<span class="src-tag">{html.escape(str(tag))}</span>')
    return "".join(chips)


def render_source_reconcile(spec: dict) -> str:
    rec = spec.get("source_reconcile")
    if not rec:
        return ""
    mode_lbl = html.escape(rec.get("mode_label", "课本原版"))
    sources = " · ".join(html.escape(str(s)) for s in (rec.get("sources") or []))
    scope_note = render_offline_math(rec.get("scope_note", ""))
    sym_notes = rec.get("symbol_notes") or []
    sym_html = ""
    if sym_notes:
        sym_html = "<div><strong>符号/范围对账提醒：</strong>" + "；".join(render_offline_math(str(x)) for x in sym_notes) + "</div>"
    return (
        '<div class="card card-origin mod-reconcile">'
        f'<div class="card-title">📋 三源考纲与符号对账卡 <span class="badge badge-info">{mode_lbl}</span></div>'
        + (f'<div style="font-size:13.5px;margin-bottom:4px;"><strong>依据来源</strong>：{sources}</div>' if sources else "")
        + sym_html
        + (f'<div style="font-size:13px;color:var(--muted);margin-top:4px;">{scope_note}</div>' if scope_note else "")
        + "</div>"
    )


def render_chapter_links(links: dict) -> str:
    if not links:
        return ""
    prev_list = links.get("prev") or []
    next_list = links.get("next") or []
    if not prev_list and not next_list:
        return ""
    prev_html = "".join(
        f'<li><strong>{html.escape(x.get("chapter", ""))}</strong>（{render_offline_math(x.get("topic", ""))}）：{render_offline_math(x.get("how_used", ""))}</li>'
        for x in prev_list
    )
    next_html = "".join(
        f'<li><strong>{html.escape(x.get("chapter", ""))}</strong>（{render_offline_math(x.get("topic", ""))}）：{render_offline_math(x.get("how_linked", ""))}</li>'
        for x in next_list
    )
    return (
        '<section id="sec-bridge" class="module-block mod-bridge">'
        '<div class="sec-head-plain">'
        '<h2>🔗 跨章关联桥 <span class="badge badge-info">承前启后 · 防期末连考大题</span></h2>'
        '<span class="sec-hint">💡 考前花 1 分钟看清本章借了前面什么工具、后面哪一章会拿本章当基础拼压轴题。</span>'
        "</div>"
        '<div class="bridge-grid">'
        f'<div class="card card-origin" style="margin:0;"><div class="card-title">⬅️ 借用了前面哪几块地基</div><ul>{prev_html or "<li>本章独立成块</li>"}</ul></div>'
        f'<div class="card card-chain" style="margin:0;"><div class="card-title">➡️ 后面哪几章会拿它拼大题</div><ul>{next_html or "<li>本章为收官应用节</li>"}</ul></div>'
        "</div></section>"
    )


def render_symbol_table(symbols: list[dict[str, str]]) -> str:
    if not symbols:
        return ""
    rows = []
    for s in symbols:
        sym = render_offline_math(s.get("sym_math", s.get("sym", "")))
        rows.append(
            "<tr>"
            f'<td class="sym-cell"><strong>{sym}</strong></td>'
            f'<td>{html.escape(s.get("pron", ""))}</td>'
            f'<td>{render_offline_math(s.get("meaning", ""))}</td>'
            f'<td>{render_offline_math(s.get("unit", ""))}</td>'
            "</tr>"
        )
    return (
        '<section id="sec-glossary" class="module-block mod-glossary">'
        '<div class="sec-head-plain">'
        '<h2>📖 本章新符号定义与读音速查词典 <span class="badge badge-b">🔵B 必看地基</span></h2>'
        '<span class="sec-hint">💡 正文中带蓝色虚线下划线的符号，鼠标放上去可直接看概念定义与大白话解释！</span>'
        "</div>"
        '<table class="nowrap-first glossary-table">'
        "<thead><tr><th>符号</th><th>口语怎么念</th><th>大白话定义到底是个啥</th><th>单位 / 首次出场</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody>"
        "</table></section>"
    )


def render_triggers_table(triggers: list[dict[str, str]]) -> str:
    if not triggers:
        return ""
    rows = []
    for t in triggers:
        cue = render_offline_math(t.get("cue", ""))
        action = render_offline_math(t.get("action", ""))
        eq_id = html.escape(t.get("eq_id", ""))
        eq_lbl = render_offline_math(t.get("eq_label", ""))
        eq_cell = (
            f'<a class="eq-ref" data-eq="{eq_id}" href="#{eq_id}">{eq_lbl}</a>'
            if eq_id
            else eq_lbl
        )
        rows.append(
            "<tr>"
            f"<td><strong>{cue}</strong></td>"
            f"<td>{action}</td>"
            f"<td>{eq_cell}</td>"
            "</tr>"
        )
    return (
        '<section id="sec-triggers" class="module-block mod-triggers">'
        '<div class="sec-head-plain">'
        '<h2>⚡ 考场题眼触发雷达 <span class="badge badge-s">突击/下笔速查</span></h2>'
        '<span class="sec-hint">💡 读完题干不知道第一笔写啥？看下面题眼词；点右侧公式可悬停预览、点击直达原推导并支持↩返回！</span>'
        "</div>"
        '<table class="nowrap-first triggers-table">'
        "<thead><tr><th>题干出现这个词</th><th>第一笔动作与避坑</th><th>直达对应公式（可悬停/钉住）</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody>"
        "</table></section>"
    )


def build_formula_map(formulas: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for f in formulas:
        fid = f.get("id", "")
        if not fid:
            continue
        out[fid] = {
            "id": fid,
            "label": f.get("label", fid),
            "sec_id": f.get("sec_id", ""),
            "formula_html": render_offline_math(f.get("formula_math", "")),
            "meaning_html": render_offline_math(f.get("meaning", "")),
            "pitfall_html": render_offline_math(f.get("pitfall", "")),
        }
    return out


def build_quiz_list(quiz_items: list[dict]) -> list[dict]:
    out: list[dict] = []
    for q in quiz_items:
        out.append({
            "id": q.get("id", ""),
            "stem_html": render_offline_math(q.get("stem", "")),
            "answer_model": q.get("answer_model", ""),
            "options": q.get("options", []),
            "hint_html": render_offline_math(q.get("hint", "")),
            "eq_id": q.get("eq_id", ""),
            "sec_id": q.get("sec_id", ""),
        })
    return out


def render_whiteboard(sec_id: str, steps: list[dict[str, str]]) -> str:
    if not steps:
        return ""
    step_panels = []
    dots = []
    total = len(steps)
    for idx, st in enumerate(steps):
        active = " active" if idx == 0 else ""
        title = render_offline_math(st.get("title", f"第 {idx + 1} 步"))
        caption = render_offline_math(st.get("caption", ""))
        formula = render_offline_math(st.get("formula", ""))
        svg = st.get("svg", "")
        formula_html = f'<div class="wb-formula">{formula}</div>' if formula else ""
        step_panels.append(
            f'<div class="wb-slide{active}" data-step="{idx}">'
            f'<div class="wb-step-title"><span class="wb-num">{idx + 1}/{total}</span> {title}</div>'
            f'<div class="wb-grid">'
            f'<div class="wb-canvas">{svg}</div>'
            f'<div class="wb-explain"><p>{caption}</p>{formula_html}</div>'
            f"</div></div>"
        )
        dots.append(
            f'<button type="button" class="wb-dot{active}" data-wb="{sec_id}" data-goto="{idx}" '
            f'title="第 {idx + 1} 步">{idx + 1}</button>'
        )
    return (
        f'<div class="whiteboard-box" data-wb-id="{sec_id}" data-total="{total}" data-cur="0">'
        '<div class="wb-topbar">'
        '<div class="wb-label">🧑‍🏫 分步动态白板（支持 ▶ 自动播讲 / ⏸ 空格随时暂停追问）</div>'
        '<div class="wb-controls">'
        f'<button type="button" class="btn-mini wb-play" data-wb="{sec_id}" title="自动逐步演示，按空格可随时暂停">▶ 播讲</button>'
        f'<button type="button" class="btn-mini wb-prev" data-wb="{sec_id}">← 上一步</button>'
        f'<div class="wb-dots">{"".join(dots)}</div>'
        f'<button type="button" class="btn-mini btn-primary wb-next" data-wb="{sec_id}">下一步 →</button>'
        f'<button type="button" class="btn-mini wb-ask-step" data-wb="{sec_id}" title="暂停在这一步直接问学长">💬 问这步</button>'
        "</div>"
        f'<div class="wb-progress"><div class="wb-progress-fill" style="width:{100.0 / total:.1f}%"></div></div>'
        "</div>"
        f'<div class="wb-stage">{"".join(step_panels)}</div>'
        "</div>"
    )


def render_section(sec: dict, idx: int, all_secs: list[dict]) -> str:
    sid = html.escape(sec["id"])
    code = html.escape(sec.get("code", ""))
    title = html.escape(sec.get("title", ""))
    default_mode = sec.get("default_mode", "full")
    grades_html = render_grades(sec.get("grades", []))
    est_min = sec.get("est_min")
    est_html = f'<span class="est-badge">⏱️ 约 {int(est_min)} 分钟</span>' if est_min else ""
    meta_chips = render_attention_and_sources(sec)
    anchors_html = "".join(
        f'<span id="{html.escape(aid)}" data-eq-id="{html.escape(aid)}" class="eq-anchor"></span>'
        for aid in (sec.get("eq_anchors") or [])
    )
    branch_hint = render_offline_math(html.escape(sec.get("branch_relation", "")))
    branch_banner = (
        f'<div class="tree-lineage">🌿 <strong>知识树坐标</strong>：{branch_hint}</div>'
        if branch_hint
        else ""
    )

    overview_html = render_offline_math(sec.get("overview_html", ""))
    full_html = render_offline_math(sec.get("full_html", ""))
    wb_html = render_whiteboard(sid, sec.get("whiteboard_steps", []))

    lab_html = ""
    if sec.get("lab_html"):
        lab_title = render_offline_math(html.escape(sec.get("lab_title", "🔬 交互实验仿真")))
        lab_body = render_offline_math(sec["lab_html"])
        lab_task = render_offline_math(sec.get("lab_task", ""))
        task_html = f'<div class="lab-task"><strong>🎯 带着问题拖滑块：</strong>{lab_task}</div>' if lab_task else ""
        lab_html = (
            f'<div class="lab-box" id="{html.escape(sec.get("lab_id", sid + "-lab"))}">'
            f'<div class="lab-header"><span>{lab_title}</span>'
            '<span class="lab-tag">拖动滑块亲眼验证规律</span></div>'
            f'<div class="lab-body">{task_html}{lab_body}</div>'
            "</div>"
        )

    prev_btn = ""
    next_btn = ""
    if idx > 0:
        p = all_secs[idx - 1]
        prev_btn = (
            f'<button type="button" class="step-nav-btn" data-jump-node="{html.escape(p["id"])}">'
            f'← 上一节点：{html.escape(p.get("code", ""))} {html.escape(p.get("title", ""))}</button>'
        )
    if idx + 1 < len(all_secs):
        n = all_secs[idx + 1]
        next_btn = (
            f'<button type="button" class="step-nav-btn step-nav-next" data-jump-node="{html.escape(n["id"])}">'
            f'继续推进：{html.escape(n.get("code", ""))} {html.escape(n.get("title", ""))} →</button>'
        )
    step_footer = f'<div class="node-step-footer no-print">{prev_btn}<span></span>{next_btn}</div>'

    return f"""
<section class="chapter-section" id="{sid}" data-sec-id="{sid}" data-mode="{html.escape(default_mode)}" data-color="none">
  {anchors_html}
  <div class="sec-header-bar">
    <div class="sec-title-wrap">
      <h2><span class="sec-code">{code}</span> {title} {grades_html} {est_html} {meta_chips}</h2>
      <span class="mode-pill mode-pill-full">精讲模式</span>
      <span class="mode-pill mode-pill-overview">概览速览</span>
      <span class="mode-pill mode-pill-skip">已跳过</span>
    </div>
    <div class="sec-inline-tools no-print">
      <div class="seg-group" role="group" aria-label="显示深度">
        <button type="button" class="seg-btn" data-set-mode="full" data-target="{sid}">精讲</button>
        <button type="button" class="seg-btn" data-set-mode="overview" data-target="{sid}">概览</button>
        <button type="button" class="seg-btn" data-set-mode="skip" data-target="{sid}">跳过</button>
      </div>
      <div class="color-dots" title="标记掌握程度">
        <button type="button" class="c-dot c-none" data-set-color="none" data-target="{sid}" title="清除标记"></button>
        <button type="button" class="c-dot c-red" data-set-color="red" data-target="{sid}" title="薄弱/卡壳（会收入薄弱急救PDF）"></button>
        <button type="button" class="c-dot c-amber" data-set-color="amber" data-target="{sid}" title="考前重点（会收入薄弱急救PDF）"></button>
        <button type="button" class="c-dot c-green" data-set-color="green" data-target="{sid}" title="已经掌握"></button>
      </div>
    </div>
  </div>

  {branch_banner}

  <div class="sec-body-overview">
    <div class="card card-overview">
      <div class="card-title">⚡ 一眼抓重点（极简突击/概览版 · 点右上角随时切回“精讲”）</div>
      {overview_html}
    </div>
  </div>

  <div class="sec-body-full">
    {wb_html}
    {lab_html}
    <div class="sec-prose">
      {full_html}
    </div>
  </div>

  <div class="sec-body-skip no-print">
    <p>已按当前设置跳过 <strong>{code} {title}</strong>（导出 PDF 时将自动省略正文）。
    <button type="button" class="btn-link" data-set-mode="overview" data-target="{sid}">展开概览</button> ·
    <button type="button" class="btn-link" data-set-mode="full" data-target="{sid}">恢复精讲</button></p>
  </div>

  {step_footer}
</section>
"""


def render_sidebar_tree(sections: list[dict]) -> str:
    """Render textbook-ordered tree sidebar with visual parent->child indentation."""
    items = []
    for sec in sections:
        sid = html.escape(sec["id"])
        code = html.escape(sec.get("code", ""))
        title = html.escape(sec.get("title", ""))
        default_mode = html.escape(sec.get("default_mode", "full"))
        depth = int(sec.get("tree_depth", 0))
        tree_tag = html.escape(sec.get("tree_edge", ""))
        grades = "".join(
            f'<span class="mini-grade mg-{g.lower()}">{g.upper()}</span>' for g in sec.get("grades", [])
        )
        indent_cls = f" tree-d{min(max(depth, 0), 3)}"
        edge_html = f'<div class="tree-edge-lbl">↳ {tree_tag}</div>' if tree_tag else ""
        items.append(
            f'<div class="nav-item{indent_cls}" data-nav-id="{sid}" data-mode="{default_mode}" data-color="none">'
            f"{edge_html}"
            f'<button type="button" class="nav-link" data-jump-node="{sid}">'
            f'<span class="nav-dot"></span>'
            f'<span class="nav-text"><strong>{code}</strong> {title}</span>'
            f'<span class="nav-grades">{grades}</span>'
            f"</button>"
            f'<div class="nav-mode-row">'
            f'<button type="button" class="nm-btn" data-set-mode="full" data-target="{sid}">精讲</button>'
            f'<button type="button" class="nm-btn" data-set-mode="overview" data-target="{sid}">概览</button>'
            f'<button type="button" class="nm-btn" data-set-mode="skip" data-target="{sid}">跳过</button>'
            f"</div></div>"
        )
    return "".join(items)


def build_html(spec: dict) -> str:
    doc_id = html.escape(spec.get("id", "ai-tutor-interactive"))
    course = html.escape(spec.get("course", "大学课程"))
    title = html.escape(spec.get("title", "可视化互动课本"))
    subtitle = html.escape(spec.get("subtitle", "严格按课本原序 · 树状推进 + 公式互跳 + 突击/复盘三态"))
    persona = html.escape(spec.get("persona", "靠谱学长"))
    chain_html = render_offline_math(spec.get("chain_html", ""))
    skipped_note = html.escape(spec.get("skipped_note", ""))
    symbols = spec.get("symbols", [])
    triggers = spec.get("triggers", [])
    formulas_map = build_formula_map(spec.get("formulas", []))
    quiz_list = build_quiz_list(spec.get("quiz_items", []))
    sections = spec.get("sections", [])
    extra_script = spec.get("extra_script", "")

    sym_map = {
        s["sym"]: {
            "pron": s.get("pron", ""),
            "meaning": s.get("meaning_plain", s.get("meaning", "")),
            "unit": s.get("unit_plain", s.get("unit", "")),
            "first": s.get("first", ""),
        }
        for s in symbols
        if "sym" in s
    }

    sec_meta = [
        {
            "id": s["id"],
            "code": s.get("code", ""),
            "title": s.get("title", ""),
            "grades": s.get("grades", []),
            "default_mode": s.get("default_mode", "full"),
            "parent": s.get("parent"),
            "tree_depth": int(s.get("tree_depth", 0)),
            "tree_edge": s.get("tree_edge", ""),
            "short": s.get("short", s.get("title", "")),
        }
        for s in sections
    ]

    nav_html = render_sidebar_tree(sections)
    reconcile_html = render_source_reconcile(spec)
    glossary_html = render_symbol_table(symbols)
    triggers_html = render_triggers_table(triggers)
    sections_html = "\n".join(render_section(s, i, sections) for i, s in enumerate(sections))
    bridge_html = render_chapter_links(spec.get("chapter_links") or {})

    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="light">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{course} · {title}（可视化互动课本）</title>
<style>
  :root {{
    --bg: #f6f8fb;
    --surface: #ffffff;
    --surface-2: #f1f5f9;
    --border: #e2e8f0;
    --border-soft: #eef2f6;
    --text: #111827;
    --muted: #64748b;
    --primary: #2563eb;
    --primary-soft: #eff6ff;
    --purple: #7c3aed;
    --purple-soft: #f5f3ff;
    --amber: #d97706;
    --amber-soft: #fffbeb;
    --green: #059669;
    --green-soft: #ecfdf5;
    --red: #dc2626;
    --red-soft: #fef2f2;
    --sticky-bg: #fefce8;
    --sticky-bd: #eab308;
    --hl: #fde047;
    --shadow: 0 2px 14px rgba(15, 23, 42, 0.045);
  }}
  [data-theme="dark"] {{
    --bg: #0b1120;
    --surface: #111827;
    --surface-2: #1e293b;
    --border: #334155;
    --border-soft: #1e293b;
    --text: #f1f5f9;
    --muted: #94a3b8;
    --primary: #60a5fa;
    --primary-soft: #172554;
    --purple: #a78bfa;
    --purple-soft: #2e1065;
    --amber: #fbbf24;
    --amber-soft: #451a03;
    --green: #34d399;
    --green-soft: #064e3b;
    --red: #f87171;
    --red-soft: #450a0a;
    --sticky-bg: #422006;
    --sticky-bd: #ca8a04;
    --hl: #a16207;
    --shadow: 0 4px 22px rgba(0, 0, 0, 0.36);
  }}
  * {{ box-sizing: border-box; }}
  html {{ scroll-behavior: smooth; }}
  body {{
    margin: 0;
    font-family: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", -apple-system, BlinkMacSystemFont, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.86;
    font-size: 15.5px;
    -webkit-font-smoothing: antialiased;
  }}

  /* Primary Topbar */
  .topbar {{
    position: sticky;
    top: 0;
    z-index: 40;
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    padding: 9px 18px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }}
  .topbar-left, .topbar-mid, .topbar-right {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 7px;
  }}
  .brand-pill {{
    background: var(--primary);
    color: #fff;
    font-weight: 700;
    font-size: 11px;
    padding: 2px 8px;
    border-radius: 999px;
  }}
  .brand-title {{ font-weight: 700; font-size: 14.5px; }}
  .view-switch {{
    display: inline-flex;
    border: 1px solid var(--border);
    border-radius: 8px;
    overflow: hidden;
    background: var(--surface-2);
  }}
  .view-btn {{
    border: none;
    background: transparent;
    color: var(--muted);
    font-size: 12px;
    font-weight: 600;
    padding: 5px 10px;
    cursor: pointer;
    transition: all 0.15s;
  }}
  .view-btn.active {{ background: var(--primary); color: #fff; }}
  .study-switch .view-btn[data-study="sprint"].active {{ background: var(--amber); }}
  .study-switch .view-btn[data-study="review"].active {{ background: var(--purple); }}

  .btn {{
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--text);
    font-size: 12.2px;
    font-weight: 600;
    padding: 5px 10px;
    border-radius: 8px;
    cursor: pointer;
    transition: all 0.15s;
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }}
  .btn:hover {{ border-color: var(--primary); color: var(--primary); }}
  .btn.active-btn {{ background: var(--primary-soft); border-color: var(--primary); color: var(--primary); }}
  .btn-primary {{ background: var(--primary); border-color: var(--primary); color: #fff; }}
  .btn-primary:hover {{ opacity: 0.92; color: #fff; }}
  .btn-mini {{
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--text);
    font-size: 12px;
    padding: 4px 10px;
    border-radius: 7px;
    cursor: pointer;
  }}
  .btn-mini.btn-primary {{ background: var(--primary); border-color: var(--primary); color: #fff; }}
  .btn-link {{
    border: none;
    background: none;
    color: var(--primary);
    font-weight: 600;
    cursor: pointer;
    padding: 0 3px;
    font-size: 13.5px;
    text-decoration: underline;
  }}
  .timer-running {{ background: var(--green-soft) !important; border-color: var(--green) !important; color: var(--green) !important; }}

  /* Print dropdown */
  .print-menu-wrap {{ position: relative; }}
  #printPopover {{
    position: absolute;
    right: 0;
    top: calc(100% + 6px);
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 6px;
    min-width: 195px;
    box-shadow: 0 12px 28px rgba(15, 23, 42, 0.18);
    display: none;
    flex-direction: column;
    gap: 4px;
    z-index: 60;
  }}
  #printPopover.open {{ display: flex; }}
  #printPopover button {{
    border: none;
    background: transparent;
    color: var(--text);
    font-size: 12.5px;
    font-weight: 600;
    text-align: left;
    padding: 7px 10px;
    border-radius: 7px;
    cursor: pointer;
  }}
  #printPopover button:hover {{ background: var(--primary-soft); color: var(--primary); }}

  /* Secondary Module Switch Strip */
  .modbar {{
    background: var(--surface);
    border-bottom: 1px solid var(--border-soft);
    padding: 6px 18px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: center;
    gap: 7px;
  }}
  .modbar-label {{ font-size: 12px; color: var(--muted); font-weight: 600; margin-right: 4px; }}
  .toggle-chip {{
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 12px;
    padding: 3px 10px;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--surface-2);
    color: var(--muted);
    cursor: pointer;
    user-select: none;
    transition: all 0.15s;
  }}
  .toggle-chip.on {{
    background: var(--primary-soft);
    border-color: var(--primary);
    color: var(--primary);
    font-weight: 600;
  }}

  /* Collapsible 3-Pane Shell (Right notes collapsed by default!) */
  .app-shell {{ display: flex; min-height: calc(100vh - 94px); position: relative; }}
  .sidebar-left {{
    width: 288px;
    flex-shrink: 0;
    position: sticky;
    top: 52px;
    height: calc(100vh - 52px);
    overflow-y: auto;
    background: var(--surface);
    border-right: 1px solid var(--border);
    padding: 16px 14px 32px;
    transition: width 0.22s ease, padding 0.22s ease, opacity 0.2s ease, border-color 0.2s ease;
  }}
  body.left-collapsed .sidebar-left {{ width: 0; padding-left: 0; padding-right: 0; overflow: hidden; opacity: 0; border-right-color: transparent; }}
  .sidebar-right {{
    width: 296px;
    flex-shrink: 0;
    position: sticky;
    top: 52px;
    height: calc(100vh - 52px);
    overflow-y: auto;
    background: var(--surface);
    border-left: 1px solid var(--border);
    padding: 16px 14px 32px;
    transition: width 0.22s ease, padding 0.22s ease, opacity 0.2s ease, border-color 0.2s ease;
    display: flex;
    flex-direction: column;
  }}
  body.right-collapsed .sidebar-right {{ width: 0; padding-left: 0; padding-right: 0; overflow: hidden; opacity: 0; border-left-color: transparent; }}

  .main-pane {{
    flex: 1;
    min-width: 0;
    max-width: 900px;
    margin: 0 auto;
    padding: 30px 44px 96px;
    transition: max-width 0.22s ease, padding 0.22s ease;
  }}
  body.left-collapsed.right-collapsed .main-pane {{ max-width: 940px; padding: 34px 52px 104px; }}
  @media (max-width: 960px) {{
    .sidebar-left, .sidebar-right {{
      position: fixed; top: 52px; z-index: 35;
      box-shadow: 0 12px 32px rgba(15, 23, 42, 0.18);
    }}
    .sidebar-left {{ left: 0; }}
    .sidebar-right {{ right: 0; }}
    .main-pane {{ padding: 20px 18px 80px; }}
  }}
  @media (max-width: 640px) {{
    .topbar {{ padding: 7px 10px; gap: 5px; }}
    .brand-title {{ display: none; }}
    .modbar {{ justify-content: flex-start; flex-wrap: nowrap; overflow-x: auto; padding: 6px 10px; }}
    .modbar-label {{ display: none; }}
    .toggle-chip {{ white-space: nowrap; flex-shrink: 0; }}
    .main-pane {{ padding: 14px 12px 92px; }}
    .chapter-section, .module-block {{ padding: 16px 15px; border-radius: 11px; margin: 14px 0; }}
    .sec-title-wrap h2 {{ font-size: 17px; }}
    .bridge-grid, .lab-controls {{ grid-template-columns: 1fr !important; }}
    #pinnedEqBar {{ left: 10px; right: 10px; width: auto; max-width: none; bottom: 64px; }}
    #jumpBackPill {{ bottom: 14px; right: 14px; font-size: 12px; padding: 7px 13px; }}
  }}

  .edge-tab {{
    position: fixed; top: 50%; transform: translateY(-50%); z-index: 30;
    background: var(--surface); border: 1px solid var(--border); color: var(--muted);
    font-size: 12px; font-weight: 600; padding: 10px 7px; cursor: pointer;
    box-shadow: var(--shadow); writing-mode: vertical-rl; letter-spacing: 2px; display: none;
  }}
  .edge-tab:hover {{ color: var(--primary); border-color: var(--primary); }}
  .edge-tab-left {{ left: 0; border-left: none; border-radius: 0 8px 8px 0; }}
  .edge-tab-right {{ right: 0; border-right: none; border-radius: 8px 0 0 8px; }}
  body.left-collapsed .edge-tab-left {{ display: block; }}
  body.right-collapsed .edge-tab-right {{ display: block; }}

  /* Left sidebar tree */
  .sb-title {{ font-size: 12px; font-weight: 700; color: var(--muted); margin: 2px 0 10px; display: flex; justify-content: space-between; align-items: center; }}
  .preset-row {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; margin-bottom: 12px; }}
  .preset-btn {{ font-size: 11.5px; font-weight: 600; padding: 6px 4px; border-radius: 7px; border: 1px solid var(--border); background: var(--surface-2); color: var(--text); cursor: pointer; text-align: center; }}
  .preset-btn:hover {{ border-color: var(--primary); color: var(--primary); }}
  .progress-bar-wrap {{ background: var(--surface-2); border-radius: 999px; height: 7px; overflow: hidden; margin-bottom: 14px; }}
  .progress-bar-fill {{ height: 100%; background: linear-gradient(90deg, var(--primary), var(--green)); width: 0%; transition: width 0.25s; }}

  .nav-item {{ border: 1px solid var(--border); border-radius: 9px; padding: 8px 9px; margin-bottom: 9px; background: var(--surface); transition: all 0.15s; }}
  .nav-item.tree-d1 {{ margin-left: 12px; border-left: 2.5px solid var(--border); }}
  .nav-item.tree-d2 {{ margin-left: 22px; border-left: 2.5px solid var(--border); }}
  .nav-item.tree-d3 {{ margin-left: 30px; border-left: 2.5px solid var(--border); }}
  .nav-item.is-active {{ border-color: var(--primary); background: var(--primary-soft); box-shadow: 0 2px 8px rgba(37, 99, 235, 0.10); }}
  .nav-item[data-mode="skip"] {{ opacity: 0.52; }}
  .nav-item[data-color="red"] {{ border-left: 4px solid var(--red); }}
  .nav-item[data-color="amber"] {{ border-left: 4px solid var(--amber); }}
  .nav-item[data-color="green"] {{ border-left: 4px solid var(--green); }}
  .tree-edge-lbl {{ font-size: 10.5px; color: var(--muted); margin-bottom: 3px; padding-left: 2px; }}
  .nav-link {{ width: 100%; text-align: left; border: none; background: transparent; display: flex; align-items: flex-start; gap: 7px; color: var(--text); font-size: 13px; line-height: 1.45; padding: 0; margin-bottom: 7px; cursor: pointer; font-family: inherit; }}
  .nav-dot {{ width: 8px; height: 8px; border-radius: 999px; margin-top: 6px; flex-shrink: 0; background: var(--border); }}
  .nav-item.is-active .nav-dot {{ background: var(--primary); }}
  .nav-item[data-color="red"] .nav-dot {{ background: var(--red); }}
  .nav-item[data-color="amber"] .nav-dot {{ background: var(--amber); }}
  .nav-item[data-color="green"] .nav-dot {{ background: var(--green); }}
  .nav-text {{ flex: 1; }}
  .nav-grades {{ display: flex; gap: 3px; flex-shrink: 0; }}
  .mini-grade {{ font-size: 10px; font-weight: 700; padding: 1px 4px; border-radius: 4px; }}
  .mg-s {{ background: var(--red-soft); color: var(--red); }}
  .mg-a {{ background: var(--amber-soft); color: var(--amber); }}
  .mg-b {{ background: var(--primary-soft); color: var(--primary); }}
  .mg-c {{ background: var(--surface-2); color: var(--muted); }}
  .nav-mode-row {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px; }}
  .nm-btn {{ font-size: 11px; padding: 3px 0; border-radius: 5px; border: 1px solid var(--border); background: var(--surface-2); color: var(--muted); cursor: pointer; }}
  .nav-item[data-mode="full"] .nm-btn[data-set-mode="full"] {{ background: var(--primary); color: #fff; border-color: var(--primary); font-weight: 700; }}
  .nav-item[data-mode="overview"] .nm-btn[data-set-mode="overview"] {{ background: var(--amber); color: #fff; border-color: var(--amber); font-weight: 700; }}
  .nav-item[data-mode="skip"] .nm-btn[data-set-mode="skip"] {{ background: var(--muted); color: #fff; border-color: var(--muted); font-weight: 700; }}

  /* Interactive Visual Knowledge Tree Map Card */
  .tree-map-card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 16px 20px; margin: 16px 0 22px; box-shadow: var(--shadow); }}
  .tree-map-head {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 10px; }}
  .tree-map-title {{ font-weight: 700; font-size: 14.5px; color: var(--text); }}
  .tree-svg-wrap {{ overflow-x: auto; padding: 4px 2px; }}
  .tree-map-card.collapsed .tree-svg-wrap {{ display: none; }}
  .tree-node {{ cursor: pointer; transition: opacity 0.15s; }}
  .tree-node:hover rect {{ stroke-width: 2.4; }}

  /* Review & Spaced-Repetition Deck Panel (shown only in study-review mode!) */
  #reviewDeckPanel {{
    display: none;
    background: var(--surface);
    border: 2px solid var(--purple);
    border-radius: 14px;
    padding: 18px 22px;
    margin: 18px 0 24px;
    box-shadow: var(--shadow);
  }}
  body.study-review #reviewDeckPanel {{ display: block; }}
  .review-tabs {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; padding-bottom: 12px; border-bottom: 1px solid var(--border-soft); margin-bottom: 14px; }}
  .review-tab-btns {{ display: flex; gap: 8px; }}
  .r-tab {{ border: 1px solid var(--border); background: var(--surface-2); color: var(--text); font-size: 13px; font-weight: 600; padding: 6px 14px; border-radius: 8px; cursor: pointer; }}
  .r-tab.active {{ background: var(--purple); border-color: var(--purple); color: #fff; }}
  .quiz-box, .srs-box {{ background: var(--surface-2); border-radius: 12px; padding: 16px 20px; }}
  .quiz-options {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 9px; margin: 12px 0; }}
  .quiz-opt {{ border: 1.5px solid var(--border); background: var(--surface); color: var(--text); padding: 9px 12px; border-radius: 9px; cursor: pointer; font-size: 13.5px; font-weight: 600; text-align: left; }}
  .quiz-opt:hover {{ border-color: var(--primary); }}
  .quiz-opt.ok {{ background: var(--green-soft); border-color: var(--green); color: var(--green); }}
  .quiz-opt.bad {{ background: var(--red-soft); border-color: var(--red); color: var(--red); }}

  /* Breathable Reading Typography */
  .doc-hero {{ padding-bottom: 14px; margin-bottom: 18px; border-bottom: 2px solid var(--border); }}
  .doc-hero h1 {{ margin: 0 0 6px; font-size: 25px; line-height: 1.3; }}
  .doc-hero .sub {{ margin: 0; color: var(--muted); font-size: 13.5px; }}
  p {{ margin: 0 0 13px; }}
  h3 {{ font-size: 16.5px; margin: 22px 0 10px; color: var(--text); }}
  ul, ol {{ margin: 8px 0 16px; padding-left: 24px; }}
  li {{ margin-bottom: 7px; }}

  .badge {{ display: inline-block; font-size: 11.5px; font-weight: 700; padding: 2px 9px; border-radius: 999px; line-height: 1.5; vertical-align: middle; }}
  .badge-s, .badge-hot {{ background: var(--red-soft); color: var(--red); }}
  .badge-a, .badge-warn {{ background: var(--amber-soft); color: var(--amber); }}
  .badge-b, .badge-info {{ background: var(--primary-soft); color: var(--primary); }}
  .badge-c {{ background: var(--surface-2); color: var(--muted); }}
  .est-badge {{ font-size: 11.5px; font-weight: 600; padding: 2px 8px; border-radius: 999px; background: var(--surface-2); color: var(--muted); border: 1px solid var(--border); }}
  .attn-pill, .src-tag {{ font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 999px; line-height: 1.5; }}
  .attn-high {{ background: var(--red-soft); color: var(--red); border: 1px solid rgba(220,38,38,0.25); }}
  .attn-mid {{ background: var(--amber-soft); color: var(--amber); border: 1px solid rgba(217,119,6,0.25); }}
  .attn-low {{ background: var(--surface-2); color: var(--muted); border: 1px solid var(--border); }}
  .src-tag {{ background: var(--purple-soft); color: var(--purple); }}
  .eq-anchor {{ display: block; position: relative; top: -66px; height: 0; visibility: hidden; }}
  .bridge-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }}
  .bridge-grid ul {{ margin: 4px 0 0; padding-left: 20px; font-size: 13.8px; }}

  /* Cards */
  .card {{
    border-radius: 12px; padding: 16px 20px; margin: 18px 0;
    border: 1px solid var(--border); border-left: 4px solid var(--muted);
    background: var(--surface); break-inside: avoid; position: relative;
  }}
  .card-title {{ font-weight: 700; font-size: 14.5px; margin-bottom: 9px; display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; }}
  .card-chain {{ background: var(--purple-soft); border-left-color: var(--purple); }}
  .card-origin {{ background: var(--primary-soft); border-left-color: var(--primary); }}
  .card-formula {{ background: var(--amber-soft); border-left-color: var(--amber); }}
  .card-example {{ background: var(--green-soft); border-left-color: var(--green); }}
  .card-pitfall {{ background: var(--red-soft); border-left-color: var(--red); }}
  .card-overview {{ background: var(--primary-soft); border-left-color: var(--amber); }}
  .pin-inline-btn {{ border: 1px solid var(--border); background: var(--surface); color: var(--muted); font-size: 11.5px; font-weight: 600; padding: 2px 8px; border-radius: 6px; cursor: pointer; }}
  .pin-inline-btn:hover, .pin-inline-btn.pinned {{ border-color: var(--amber); color: var(--amber); background: var(--amber-soft); }}

  /* Progressive anti-spoiler exercise cards */
  .ex-toolbar {{ display: flex; justify-content: flex-end; gap: 8px; margin: 8px 0 12px; }}
  .ex-progressive .ex-hint, .ex-progressive .ex-sol {{ display: none; margin-top: 10px; padding-top: 8px; border-top: 1px dashed var(--border); }}
  .ex-progressive.show-hint .ex-hint {{ display: block; }}
  .ex-progressive.show-sol .ex-hint, .ex-progressive.show-sol .ex-sol {{ display: block; }}
  .ex-step-bar {{ display: flex; flex-wrap: wrap; gap: 7px; margin-top: 8px; }}

  /* Inline 2s Cloze Micro-Pause */
  .cloze-pill {{
    display: inline-block; padding: 1px 8px; border-radius: 6px; cursor: pointer;
    border: 1.5px dashed var(--purple); background: var(--purple-soft); font-size: 0.96em;
    transition: all 0.15s; user-select: none;
  }}
  .cloze-pill .cloze-mask {{ color: var(--purple); font-weight: 700; font-size: 12.5px; }}
  .cloze-pill .cloze-txt {{ display: none; font-weight: 700; color: var(--text); }}
  .cloze-pill.revealed {{ background: var(--green-soft); border-color: var(--green); border-style: solid; }}
  .cloze-pill.revealed .cloze-mask {{ display: none; }}
  .cloze-pill.revealed .cloze-txt {{ display: inline; }}

  /* Recall Mode (masks highlights until clicked) */
  body.recall-mode mark.hl:not(.peeked) {{
    background: var(--muted); color: transparent; border-radius: 4px; cursor: pointer;
    box-shadow: inset 0 0 0 1px var(--border);
  }}
  body.recall-mode mark.hl:not(.peeked):hover {{ opacity: 0.85; }}

  .sticky-note {{ background: var(--sticky-bg); border: 1.5px dashed var(--sticky-bd); border-radius: 12px; padding: 14px 18px; margin: 18px 0; font-size: 14.5px; break-inside: avoid; }}
  .sticky-title {{ font-weight: 700; margin-bottom: 6px; }}

  .checkpoint-box {{ background: var(--surface-2); border: 1px solid var(--border); border-radius: 12px; padding: 15px 19px; margin: 18px 0; font-size: 14.5px; break-inside: avoid; }}
  .cp-toggle {{ margin-top: 8px; font-size: 13px; color: var(--primary); cursor: pointer; font-weight: 600; background: none; border: none; padding: 0; }}
  .cp-answer {{ margin-top: 10px; padding: 10px 14px; border-radius: 8px; background: var(--surface); border: 1px solid var(--border); font-size: 14px; color: var(--text); display: none; }}
  .checkpoint-box.revealed .cp-answer {{ display: block; }}
  .srs-rate-row {{ margin-top: 8px; padding-top: 8px; border-top: 1px dashed var(--border); display: flex; flex-wrap: wrap; align-items: center; gap: 8px; font-size: 12.5px; color: var(--muted); }}

  mark.hl {{ background: linear-gradient(180deg, rgba(255,255,255,0) 50%, var(--hl) 50%); color: inherit; padding: 0 3px; border-radius: 2px; font-weight: 600; }}
  .user-hl {{ background: rgba(250, 204, 21, 0.45); border-bottom: 2px solid #eab308; border-radius: 2px; padding: 0 2px; }}

  /* Section blocks */
  .module-block {{ background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 20px 26px; margin: 20px 0; box-shadow: var(--shadow); }}
  .sec-head-plain {{ margin-bottom: 12px; }}
  .sec-head-plain h2 {{ margin: 0 0 6px; font-size: 18.5px; }}
  .sec-hint {{ font-size: 13px; color: var(--muted); }}

  .chapter-section {{ background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 24px 30px; margin: 24px 0; box-shadow: var(--shadow); }}
  body.view-tree .chapter-section {{ display: none; }}
  body.view-tree .chapter-section.node-active {{ display: block; }}
  body.view-scroll .node-step-footer {{ display: none; }}

  /* Sprint mode hides low-yield bloat cleanly */
  body.study-sprint #treeMapCard,
  body.study-sprint #customSummaryCard {{ display: none; }}

  .chapter-section[data-color="red"] {{ border-top: 4px solid var(--red); }}
  .chapter-section[data-color="amber"] {{ border-top: 4px solid var(--amber); }}
  .chapter-section[data-color="green"] {{ border-top: 4px solid var(--green); }}

  .sec-header-bar {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; padding-bottom: 13px; margin-bottom: 15px; border-bottom: 1.5px solid var(--border-soft); }}
  .sec-title-wrap h2 {{ margin: 0; font-size: 19.5px; display: inline-flex; flex-wrap: wrap; align-items: center; gap: 7px; }}
  .sec-code {{ color: var(--primary); }}
  .tree-lineage {{ font-size: 13px; color: var(--muted); background: var(--surface-2); border-radius: 8px; padding: 8px 14px; margin-bottom: 16px; }}

  .mode-pill {{ display: none; font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 6px; }}
  .mode-pill-full {{ background: var(--primary-soft); color: var(--primary); }}
  .mode-pill-overview {{ background: var(--amber-soft); color: var(--amber); }}
  .mode-pill-skip {{ background: var(--surface-2); color: var(--muted); }}
  .chapter-section[data-mode="full"] .mode-pill-full {{ display: inline-block; }}
  .chapter-section[data-mode="overview"] .mode-pill-overview {{ display: inline-block; }}
  .chapter-section[data-mode="skip"] .mode-pill-skip {{ display: inline-block; }}

  .chapter-section .sec-body-full, .chapter-section .sec-body-overview, .chapter-section .sec-body-skip {{ display: none; }}
  .chapter-section[data-mode="full"] .sec-body-full {{ display: block; }}
  .chapter-section[data-mode="overview"] .sec-body-overview {{ display: block; }}
  .chapter-section[data-mode="skip"] .sec-body-skip {{ display: block; color: var(--muted); font-size: 14px; padding: 10px 0; }}

  .sec-inline-tools {{ display: flex; align-items: center; gap: 10px; }}
  .seg-group {{ display: inline-flex; border: 1px solid var(--border); border-radius: 8px; overflow: hidden; }}
  .seg-btn {{ border: none; background: var(--surface-2); color: var(--muted); font-size: 12px; padding: 4px 9px; cursor: pointer; }}
  .chapter-section[data-mode="full"] .seg-btn[data-set-mode="full"] {{ background: var(--primary); color: #fff; font-weight: 700; }}
  .chapter-section[data-mode="overview"] .seg-btn[data-set-mode="overview"] {{ background: var(--amber); color: #fff; font-weight: 700; }}
  .chapter-section[data-mode="skip"] .seg-btn[data-set-mode="skip"] {{ background: var(--muted); color: #fff; font-weight: 700; }}
  .color-dots {{ display: inline-flex; gap: 6px; align-items: center; }}
  .c-dot {{ width: 15px; height: 15px; border-radius: 999px; border: 2px solid var(--border); cursor: pointer; padding: 0; }}
  .c-none {{ background: var(--surface-2); }}
  .c-red {{ background: var(--red); border-color: var(--red); }}
  .c-amber {{ background: var(--amber); border-color: var(--amber); }}
  .c-green {{ background: var(--green); border-color: var(--green); }}

  .node-step-footer {{ margin-top: 26px; padding-top: 16px; border-top: 1px solid var(--border-soft); display: flex; flex-wrap: wrap; justify-content: space-between; gap: 10px; }}
  .step-nav-btn {{ border: 1px solid var(--border); background: var(--surface-2); color: var(--text); font-size: 13.5px; font-weight: 600; padding: 8px 15px; border-radius: 10px; cursor: pointer; }}
  .step-nav-btn:hover {{ border-color: var(--primary); color: var(--primary); }}
  .step-nav-next {{ background: var(--primary); border-color: var(--primary); color: #fff; }}
  .step-nav-next:hover {{ opacity: 0.92; color: #fff; }}

  /* Whiteboard & Lab */
  .whiteboard-box {{ border: 1.5px solid var(--primary); border-radius: 12px; background: var(--surface-2); margin: 18px 0 22px; overflow: hidden; }}
  .wb-topbar {{ background: var(--primary-soft); padding: 10px 16px 6px; display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; border-bottom: 1px solid var(--border); }}
  .wb-label {{ font-weight: 700; font-size: 13.5px; color: var(--primary); }}
  .wb-controls {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }}
  .wb-play.playing {{ background: var(--amber); border-color: var(--amber); color: #fff; font-weight: 700; }}
  .wb-progress {{ width: 100%; height: 4px; background: var(--border); border-radius: 999px; overflow: hidden; margin-top: 4px; }}
  .wb-progress-fill {{ height: 100%; background: linear-gradient(90deg, var(--primary), var(--green)); transition: width 0.25s; }}
  .wb-dots {{ display: flex; gap: 5px; }}
  .wb-dot {{ width: 24px; height: 24px; border-radius: 999px; border: 1px solid var(--border); background: var(--surface); color: var(--muted); font-size: 11.5px; font-weight: 700; cursor: pointer; }}
  .wb-dot.active {{ background: var(--primary); color: #fff; border-color: var(--primary); }}
  .wb-stage {{ padding: 18px 20px; background: var(--surface); }}
  .wb-slide {{ display: none; }}
  .wb-slide.active {{ display: block; }}
  .wb-step-title {{ font-weight: 700; font-size: 15px; margin-bottom: 12px; display: flex; align-items: center; gap: 8px; }}
  .wb-num {{ background: var(--primary); color: #fff; font-size: 11.5px; padding: 2px 8px; border-radius: 999px; }}
  .wb-grid {{ display: grid; grid-template-columns: 1.15fr 1fr; gap: 18px; align-items: center; }}
  @media (max-width: 720px) {{ .wb-grid {{ grid-template-columns: 1fr; }} }}
  .wb-canvas svg {{ width: 100%; height: auto; background: #fff; border: 1px solid var(--border); border-radius: 9px; display: block; }}
  .wb-explain p {{ margin: 0 0 10px; font-size: 14.5px; }}
  .wb-formula {{ padding: 8px 12px; border-radius: 8px; background: var(--amber-soft); border-left: 3px solid var(--amber); font-size: 14px; }}

  .lab-box {{ border: 1.5px solid var(--green); border-radius: 12px; margin: 18px 0 22px; overflow: hidden; background: var(--surface); }}
  .lab-header {{ background: var(--green-soft); padding: 10px 16px; font-weight: 700; font-size: 14px; color: var(--green); display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid var(--border); }}
  .lab-tag {{ font-size: 12px; font-weight: 600; opacity: 0.9; }}
  .lab-body {{ padding: 16px 18px; }}
  .lab-task {{ background: var(--amber-soft); border-left: 3.5px solid var(--amber); border-radius: 7px; padding: 8px 12px; font-size: 13.5px; margin-bottom: 12px; }}
  .lab-controls {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(185px, 1fr)); gap: 12px; margin-bottom: 12px; }}
  .ctrl {{ background: var(--surface-2); border: 1px solid var(--border); border-radius: 9px; padding: 9px 12px; font-size: 13px; }}
  .ctrl label {{ display: flex; justify-content: space-between; font-weight: 600; margin-bottom: 5px; }}
  .ctrl input[type="range"] {{ width: 100%; accent-color: var(--primary); cursor: pointer; }}
  .ctrl select {{ width: 100%; padding: 5px 7px; border-radius: 6px; border: 1px solid var(--border); background: var(--surface); color: var(--text); }}
  .lab-canvas {{ width: 100%; height: auto; border-radius: 9px; border: 1px solid var(--border); background: #0f172a; display: block; }}
  .lab-readout {{ margin-top: 10px; padding: 10px 14px; border-radius: 8px; background: var(--surface-2); font-size: 13.5px; display: flex; flex-wrap: wrap; gap: 12px; justify-content: space-between; }}

  /* Module toggles */
  body.hide-glossary .mod-glossary {{ display: none !important; }}
  body.hide-derivation .mod-derivation {{ display: none !important; }}
  body.hide-examples .mod-example {{ display: none !important; }}
  body.hide-sticky .sticky-note {{ display: none !important; }}
  body.hide-checkpoint .checkpoint-box {{ display: none !important; }}
  body.hide-interactive .whiteboard-box, body.hide-interactive .lab-box {{ display: none !important; }}

  /* Equation Hyperlink + Hover Card + Bidirectional Return + Pinned Bar */
  .eq-ref {{
    color: var(--purple);
    border-bottom: 1.5px dashed var(--purple);
    text-decoration: none;
    font-weight: 600;
    padding: 0 2px;
    cursor: pointer;
  }}
  .eq-ref:hover {{ background: var(--purple-soft); border-radius: 3px; }}
  @keyframes eqPulse {{
    0% {{ box-shadow: 0 0 0 0 rgba(217, 119, 6, 0.55); }}
    50% {{ box-shadow: 0 0 0 8px rgba(217, 119, 6, 0.18); }}
    100% {{ box-shadow: 0 0 0 0 rgba(217, 119, 6, 0); }}
  }}
  .eq-flash {{ animation: eqPulse 1.6s ease 2; }}

  #eqTooltip {{
    position: fixed; z-index: 82; max-width: 370px; background: var(--surface); color: var(--text);
    border: 1.5px solid var(--purple); border-radius: 12px; padding: 12px 15px;
    box-shadow: 0 14px 36px rgba(15, 23, 42, 0.24); font-size: 13px; line-height: 1.55;
    pointer-events: auto; display: none;
  }}
  #eqTooltip .eqt-head {{ font-weight: 700; color: var(--purple); margin-bottom: 6px; font-size: 13.5px; }}
  #eqTooltip .eqt-math {{ padding: 6px 10px; background: var(--amber-soft); border-radius: 7px; margin-bottom: 7px; font-size: 14px; text-align: center; }}
  #eqTooltip .eqt-pit {{ font-size: 12.2px; color: var(--red); margin-top: 5px; }}
  #eqTooltip .eqt-actions {{ display: flex; justify-content: space-between; gap: 8px; margin-top: 9px; padding-top: 8px; border-top: 1px solid var(--border-soft); }}

  #jumpBackPill {{
    position: fixed; bottom: 22px; right: 24px; z-index: 75; display: none;
    background: #0f172a; color: #fff; border: 1.5px solid var(--amber); border-radius: 999px;
    padding: 8px 16px; font-size: 13px; font-weight: 700; cursor: pointer;
    box-shadow: 0 10px 26px rgba(0, 0, 0, 0.28);
  }}
  #jumpBackPill:hover {{ background: var(--primary); border-color: var(--primary); }}

  #pinnedEqBar {{
    position: fixed; bottom: 20px; left: 20px; z-index: 72; max-width: 380px; width: calc(100vw - 48px);
    background: var(--surface); border: 1.5px solid var(--amber); border-radius: 12px;
    padding: 10px 13px; box-shadow: 0 12px 32px rgba(15, 23, 42, 0.22); display: none;
  }}
  .pinned-head {{ display: flex; justify-content: space-between; align-items: center; font-size: 12px; font-weight: 700; color: var(--amber); margin-bottom: 6px; }}
  .pinned-item {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; background: var(--surface-2); border-radius: 8px; padding: 6px 9px; margin-top: 5px; font-size: 12.8px; }}
  .pinned-item-main {{ flex: 1; min-width: 0; }}
  .pinned-item-lbl {{ font-size: 11px; color: var(--muted); font-weight: 600; }}

  /* Symbol hover concept tooltip */
  .sym-tip {{ border-bottom: 1.5px dashed var(--primary); cursor: help; font-weight: 600; padding: 0 2px; color: var(--primary); }}
  #symTooltip {{
    position: fixed; z-index: 80; max-width: 300px; background: var(--surface); color: var(--text);
    border: 1.5px solid var(--primary); border-radius: 10px; padding: 10px 14px;
    box-shadow: 0 12px 30px rgba(15, 23, 42, 0.22); font-size: 13px; line-height: 1.55; pointer-events: none; display: none;
  }}
  #symTooltip .tt-head {{ font-weight: 700; color: var(--primary); margin-bottom: 4px; font-size: 13.8px; }}
  #symTooltip .tt-unit {{ margin-top: 5px; font-size: 12px; color: var(--muted); }}

  /* Selection popover */
  #selPopover {{
    position: fixed; z-index: 85; background: #0f172a; color: #fff; border-radius: 9px;
    padding: 5px 6px; display: none; gap: 5px; box-shadow: 0 8px 24px rgba(0, 0, 0, 0.28);
  }}
  #selPopover button {{ background: transparent; color: #fff; border: none; font-size: 12.5px; font-weight: 600; padding: 5px 9px; border-radius: 6px; cursor: pointer; }}
  #selPopover button:hover {{ background: rgba(255, 255, 255, 0.16); }}

  /* Right sidebar notes + live AI chat tabs */
  .drawer-tabs {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6px; margin-bottom: 10px; }}
  .drawer-tab {{ border: 1px solid var(--border); background: var(--surface-2); color: var(--muted); font-size: 12.2px; font-weight: 700; padding: 6px 4px; border-radius: 8px; cursor: pointer; text-align: center; }}
  .drawer-tab.active {{ background: var(--primary); border-color: var(--primary); color: #fff; }}
  #notesPane, #chatPane {{ display: none; flex-direction: column; flex: 1; min-height: 0; }}
  #notesPane.active, #chatPane.active {{ display: flex; }}
  .chat-status {{ font-size: 11.5px; padding: 6px 9px; border-radius: 8px; background: var(--surface-2); border: 1px solid var(--border); margin-bottom: 8px; color: var(--muted); }}
  .chat-chips {{ display: flex; flex-wrap: wrap; gap: 5px; margin-bottom: 8px; }}
  .chat-msgs {{ flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 8px; padding-right: 2px; margin-bottom: 10px; min-height: 180px; }}
  .chat-msg {{ padding: 8px 10px; border-radius: 9px; font-size: 12.8px; line-height: 1.55; border: 1px solid var(--border); }}
  .chat-msg.user {{ background: var(--primary-soft); border-color: rgba(37,99,235,0.28); align-self: flex-end; max-width: 92%; }}
  .chat-msg.assistant {{ background: var(--surface-2); align-self: stretch; }}
  .chat-msg-actions {{ display: flex; justify-content: flex-end; gap: 6px; margin-top: 5px; }}
  .chat-input-row {{ display: grid; grid-template-columns: 1fr auto; gap: 6px; padding-top: 8px; border-top: 1px solid var(--border); }}
  .chat-input-row textarea {{ resize: none; height: 54px; padding: 7px 9px; border-radius: 8px; border: 1px solid var(--border); background: var(--surface-2); color: var(--text); font-family: inherit; font-size: 12.8px; }}

  .notes-scroll {{ flex: 1; overflow-y: auto; }}
  .note-card {{ background: var(--surface-2); border: 1px solid var(--border); border-left: 3.5px solid var(--primary); border-radius: 9px; padding: 10px 12px; margin-bottom: 10px; font-size: 13px; }}
  .note-quote {{ color: var(--muted); font-style: italic; border-bottom: 1px dashed var(--border); padding-bottom: 5px; margin-bottom: 6px; font-size: 12px; }}
  .note-meta {{ display: flex; justify-content: space-between; align-items: center; margin-top: 7px; font-size: 11.5px; color: var(--muted); }}
  .note-del {{ border: none; background: none; color: var(--red); cursor: pointer; font-size: 11.5px; }}
  .assets-footer {{ margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--border); display: grid; gap: 7px; }}

  /* Tables & math typography */
  table {{ width: 100%; border-collapse: collapse; margin: 14px 0 18px; font-size: 14px; }}
  th, td {{ border: 1px solid var(--border); padding: 9px 12px; text-align: left; vertical-align: top; }}
  th {{ background: var(--surface-2); font-weight: 700; }}
  table.nowrap-first td:first-child, table.nowrap-first th:first-child {{ white-space: nowrap; }}
  thead {{ display: table-header-group; }}
  tr {{ break-inside: avoid; }}

  .math-inline {{ font-family: "Times New Roman", "STIXGeneral", Georgia, serif; font-size: 1.06em; padding: 0 2px; }}
  .math-display {{ font-family: "Times New Roman", "STIXGeneral", Georgia, serif; font-size: 1.15em; text-align: center; margin: 14px 0; padding: 10px 12px; background: var(--surface-2); border-radius: 8px; overflow-x: auto; }}
  .math-frac {{ display: inline-flex; flex-direction: column; align-items: center; vertical-align: middle; margin: 0 3px; line-height: 1.12; font-size: 0.92em; }}
  .math-frac .num {{ border-bottom: 1px solid currentColor; padding: 0 3px 1px; }}
  .math-frac .den {{ padding: 1px 3px 0; }}
  .math-sqrt {{ display: inline-flex; align-items: baseline; }}
  .math-sqrt .rad {{ border-top: 1px solid currentColor; padding: 0 2px; margin-left: 1px; }}
  .math-bar {{ text-decoration: overline; }}
  .math-fn {{ font-style: normal; padding: 0 1px; }}
  .math-rm {{ font-style: normal; font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 0.92em; }}
  .figure-row {{ display: grid; grid-template-columns: 1.15fr 1fr; gap: 16px; align-items: start; border: 1px solid var(--border); border-radius: 10px; padding: 14px; margin: 18px 0; background: var(--surface); }}
  @media (max-width: 720px) {{ .figure-row {{ grid-template-columns: 1fr; }} }}
  .figure-row svg {{ width: 100%; height: auto; display: block; }}
  .figure-caption {{ font-size: 12.5px; color: var(--muted); text-align: center; margin-top: 6px; }}
  .figure-cues {{ background: var(--surface-2); border-radius: 8px; padding: 12px 14px; font-size: 14px; }}

  #toast {{
    position: fixed; bottom: 22px; left: 50%; transform: translateX(-50%); background: #0f172a; color: #fff;
    padding: 9px 18px; border-radius: 999px; font-size: 13px; font-weight: 600; z-index: 95; display: none;
    box-shadow: 0 6px 20px rgba(0,0,0,0.25);
  }}

  /* WYSIWYG Print to Custom A4 PDF (prints ALL active sections OR weak-only急救版!) */
  @media print {{
    @page {{ size: A4; margin: 14mm 13mm 16mm 13mm; }}
    body {{ background: #fff !important; color: #111827 !important; font-size: 12.8px; line-height: 1.7; }}
    .no-print, .topbar, .modbar, .sidebar-left, .sidebar-right, .edge-tab,
    #selPopover, #symTooltip, #eqTooltip, #jumpBackPill, #pinnedEqBar, #reviewDeckPanel,
    #printPopover, #toast, .wb-controls, .cp-toggle, .ex-step-bar, .ex-toolbar,
    .pin-inline-btn, .srs-rate-row {{ display: none !important; }}
    .app-shell {{ display: block !important; }}
    .main-pane {{ max-width: none !important; padding: 0 !important; }}
    .chapter-section {{ display: block !important; box-shadow: none; border: none; border-bottom: 1.5px dashed #cbd5e1; border-radius: 0; padding: 12px 0; margin: 12px 0; }}
    .chapter-section[data-mode="skip"] {{ display: none !important; }}
    body.print-weak-only .chapter-section[data-color="green"],
    body.print-weak-only .chapter-section[data-color="none"]:not(#sec-cheatsheet):not(#sec-exercises) {{ display: none !important; }}
    .wb-slide, .cp-answer, .ex-progressive .ex-hint, .ex-progressive .ex-sol {{ display: block !important; margin-bottom: 8px; break-inside: avoid; }}
    .cloze-pill {{ border: none; background: transparent; padding: 0; }}
    .cloze-pill .cloze-mask {{ display: none !important; }}
    .cloze-pill .cloze-txt {{ display: inline !important; }}
    mark.hl {{ color: inherit !important; }}
  }}
</style>
</head>
<body class="view-tree right-collapsed study-learn">
  <!-- Clean Topbar with 3-Mode Study Switch -->
  <div class="topbar no-print">
    <div class="topbar-left">
      <button type="button" class="btn active-btn" id="btnToggleLeft" title="收起或展开左侧目录 (快捷键 [)">◧ 目录</button>
      <span class="brand-pill">AI Tutor</span>
      <span class="brand-title">{course} · {title}</span>
    </div>

    <div class="topbar-mid">
      <div class="view-switch study-switch" title="切换学习节奏：精学零省略 / 突击提纲 / 复盘抽测">
        <button type="button" class="view-btn active" id="btnStudyLearn" data-study="learn">📖 精学</button>
        <button type="button" class="view-btn" id="btnStudySprint" data-study="sprint">⚡ 突击</button>
        <button type="button" class="view-btn" id="btnStudyReview" data-study="review">🔁 复盘</button>
      </div>
      <div class="view-switch" title="切换树状单节推进 vs 全章连读">
        <button type="button" class="view-btn active" id="btnViewTree">🌲 树状</button>
        <button type="button" class="view-btn" id="btnViewScroll">📄 连读</button>
      </div>
      <button type="button" class="btn" id="btnFocusMode" title="一键收起双侧栏纯享宽屏 (快捷键 F)">🧘 专注</button>
      <button type="button" class="btn" id="btnTimer" title="点击开始/暂停 25分钟专注钟；双击重置">⏱️ 25:00</button>
    </div>

    <div class="topbar-right">
      <button type="button" class="btn" id="btnToggleRight" title="收起或展开右侧笔记与存档 (快捷键 ])">◨ 笔记 (<span id="noteCount">0</span>)</button>
      <button type="button" class="btn" id="btnTheme" title="切换浅色/深色主题">🌙 深色</button>
      <div class="print-menu-wrap">
        <button type="button" class="btn btn-primary" id="btnPrintMenu">🖨️ 导出 PDF ▾</button>
        <div id="printPopover">
          <button type="button" id="btnPrintFull">📄 导出当前定制全版 PDF</button>
          <button type="button" id="btnPrintWeak">🎯 仅导出薄弱点急救 PDF</button>
        </div>
      </div>
    </div>
  </div>

  <!-- Secondary Module Switch Strip -->
  <div class="modbar no-print" aria-label="配套模块开关">
    <span class="modbar-label">模块开关：</span>
    <button type="button" class="toggle-chip on" data-mod="glossary">📖 符号词典</button>
    <button type="button" class="toggle-chip on" data-mod="derivation">🧮 推导过程</button>
    <button type="button" class="toggle-chip on" data-mod="examples">✍️ 课本例题</button>
    <button type="button" class="toggle-chip on" data-mod="sticky">🗣️ {persona}便利贴</button>
    <button type="button" class="toggle-chip on" data-mod="checkpoint">⏱️ 30秒自检</button>
    <button type="button" class="toggle-chip on" data-mod="interactive">🔬 白板/仿真</button>
    <button type="button" class="toggle-chip" data-mod="recall" title="蒙住荧光考点自测回忆 (快捷键 M)">🙈 遮罩自测</button>
  </div>

  <button type="button" class="edge-tab edge-tab-left no-print" id="edgeOpenLeft">展开目录</button>
  <button type="button" class="edge-tab edge-tab-right no-print" id="edgeOpenRight">划词笔记</button>

  <div class="app-shell">
    <aside class="sidebar-left no-print">
      <div class="sb-title">
        <span>🌲 课本原序知识树</span>
        <span id="masteryStat" style="color:var(--green);">0% 已掌握</span>
      </div>
      <div class="progress-bar-wrap"><div class="progress-bar-fill" id="progressFill"></div></div>

      <div class="preset-row" title="一键套用预设，再逐块微调">
        <button type="button" class="preset-btn" data-preset="L1">L1 零基础</button>
        <button type="button" class="preset-btn" data-preset="L2">L2 均衡混排</button>
        <button type="button" class="preset-btn" data-preset="L3">L3 极速突击</button>
      </div>

      <div id="sidebarNav">
        {nav_html}
      </div>
    </aside>

    <main class="main-pane" id="mainPane">
      <div class="doc-hero">
        <h1>{course} · {title}</h1>
        <p class="sub">{subtitle} ｜ 助教人设：{persona} ｜ 快捷键：←/→ 切节点 · B 退回公式 · M 遮罩 · F 专注</p>
      </div>

      <!-- Interactive Review & Spaced-Repetition Deck (only shown in 🔁 复盘 mode!) -->
      <section id="reviewDeckPanel" class="no-print">
        <div class="review-tabs">
          <div class="review-tab-btns">
            <button type="button" class="r-tab active" data-rtab="srs">🔁 遗忘回炉队列 (<span id="srsDueCount">0</span>)</button>
            <button type="button" class="r-tab" data-rtab="quiz">🎲 跨节随机辨模型抽测</button>
          </div>
          <span style="font-size:12.5px;color:var(--muted);">已同步开启「🙈 遮罩自测」：点击正文高亮块可核对！</span>
        </div>
        <div id="srsStage" class="srs-box"></div>
        <div id="quizStage" class="quiz-box" style="display:none;"></div>
      </section>

      <!-- Branching Knowledge Tree SVG -->
      <div class="tree-map-card no-print" id="treeMapCard">
        <div class="tree-map-head">
          <div class="tree-map-title">🌲 知识树推进地图（点击任意节点直接进入学习，连线表示分支生长关系）</div>
          <button type="button" class="btn-mini" id="btnToggleTreeMap">收起导图</button>
        </div>
        <div class="tree-svg-wrap" id="treeSvgWrap"></div>
      </div>

      <!-- Live Customization Summary Card -->
      <div class="card card-origin" id="customSummaryCard">
        <div class="card-title">📌 透明范围与当前个性化点菜清单（导出 PDF 时自动印在首页）</div>
        <div id="liveSummaryText" style="font-size:13.8px;"></div>
        <p style="font-size:13px;color:var(--muted);margin:8px 0 0;">{skipped_note}</p>
      </div>

      <div class="card card-chain">
        <div class="card-title">🧭 30 秒看穿整章逻辑演化链（严格按课本原序）</div>
        {chain_html}
      </div>

      {reconcile_html}

      {triggers_html}

      {glossary_html}

      {sections_html}

      {bridge_html}
    </main>

    <!-- Right Collapsible Sidebar: Notes & Offline Study Assets -->
    <aside class="sidebar-right no-print" id="notesDrawer">
      <div id="notesPane" class="active">
        <div class="sb-title">
          <span>📝 划词笔记与复习资产</span>
          <button type="button" class="btn-mini" id="btnClearNotes" title="清空全部笔记">清空</button>
        </div>
        <div class="notes-scroll">
          <p style="font-size:12.5px;color:var(--muted);margin:0 0 12px;">
            在正文里<strong>鼠标划选任意文字或公式</strong>，即可弹出浮窗标亮、记笔记，或一键复制上下文发回主对话问{persona}！
          </p>
          <div id="notesList"></div>
          <div id="emptyNotes" style="text-align:center;color:var(--muted);font-size:13px;padding:22px 10px;border:1px dashed var(--border);border-radius:10px;">
            还没有划词笔记～<br/>划选任意句子试试！
          </div>
        </div>
        <div class="assets-footer">
          <button type="button" class="btn" id="btnCopyWeakPrompt">🎯 复制薄弱点给{persona}补弱</button>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;">
            <button type="button" class="btn" id="btnExportSave">💾 导出存档</button>
            <button type="button" class="btn" id="btnImportSave">📂 恢复存档</button>
          </div>
          <input type="file" id="importSaveInput" accept=".json" style="display:none;" />
        </div>
      </div>
    </aside>
  </div>

  <!-- Hover Concept Tooltip -->
  <div id="symTooltip" role="tooltip">
    <div class="tt-head" id="ttHead"></div>
    <div id="ttBody"></div>
    <div class="tt-unit" id="ttUnit"></div>
  </div>

  <!-- Equation Preview Hover Card (with Pin + Jump to Proof!) -->
  <div id="eqTooltip" role="tooltip">
    <div class="eqt-head" id="eqtHead"></div>
    <div class="eqt-math" id="eqtMath"></div>
    <div id="eqtMeaning"></div>
    <div class="eqt-pit" id="eqtPit"></div>
    <div class="eqt-actions">
      <button type="button" class="btn-mini" id="eqtBtnPin">📌 钉在角落</button>
      <button type="button" class="btn-mini btn-primary" id="eqtBtnJump">↗ 直达推导原处</button>
    </div>
  </div>

  <!-- Pinned Formula Floating Tray -->
  <div id="pinnedEqBar" class="no-print">
    <div class="pinned-head">
      <span>📌 已钉住公式小抄（刷题不用翻页）</span>
      <button type="button" class="btn-mini" id="btnClearPins">全清</button>
    </div>
    <div id="pinnedEqList"></div>
  </div>

  <!-- Bidirectional Jump-Back Stack Capsule -->
  <button type="button" id="jumpBackPill" class="no-print"></button>

  <!-- Selection Action Popover -->
  <div id="selPopover" class="no-print">
    <button type="button" id="actHighlight">🟨 标亮</button>
    <button type="button" id="actNote">📝 挂笔记</button>
    <button type="button" id="actAsk">🤖 问{persona}</button>
  </div>

  <div id="toast"></div>

<script>
window.AITutorLab = {{
  wavelengthToRGB(nm) {{
    let r = 0, g = 0, b = 0;
    if (nm >= 380 && nm < 440) {{ r = -(nm - 440) / 60; b = 1; }}
    else if (nm < 490) {{ g = (nm - 440) / 50; b = 1; }}
    else if (nm < 510) {{ g = 1; b = -(nm - 510) / 20; }}
    else if (nm < 580) {{ r = (nm - 510) / 70; g = 1; }}
    else if (nm < 645) {{ r = 1; g = -(nm - 645) / 65; }}
    else if (nm <= 750) {{ r = 1; }}
    return [Math.round(r * 255), Math.round(g * 255), Math.round(b * 255)];
  }},
  wavelengthColorName(nm) {{
    if (nm < 440) return "紫";
    if (nm < 490) return "蓝";
    if (nm < 515) return "青";
    if (nm < 570) return "绿";
    if (nm < 595) return "黄";
    if (nm < 630) return "橙";
    return "红";
  }}
}};

(function() {{
  const DOC_ID = {json.dumps(doc_id, ensure_ascii=False)};
  const PERSONA = {json.dumps(persona, ensure_ascii=False)};
  const SYM_DICT = {json.dumps(sym_map, ensure_ascii=False)};
  const FORMULAS_MAP = {json.dumps(formulas_map, ensure_ascii=False)};
  const QUIZ_ITEMS = {json.dumps(quiz_list, ensure_ascii=False)};
  const SEC_META = {json.dumps(sec_meta, ensure_ascii=False)};
  const STORAGE_KEY = "ai_tutor_visual_v38_" + DOC_ID;
  const LEGACY_KEYS = ["ai_tutor_visual_v37_" + DOC_ID, "ai_tutor_visual_v36_" + DOC_ID, "ai_tutor_visual_v35_" + DOC_ID];
  const SRS_INTERVALS_MS = [10 * 60e3, 24 * 3600e3, 3 * 24 * 3600e3, 7 * 24 * 3600e3, 14 * 24 * 3600e3];

  window.AI_TUTOR_API = window.AI_TUTOR_API || null;
  const IS_MOBILE = window.innerWidth <= 640;

  const defaultState = {{
    theme: "light",
    studyMode: "learn",
    viewMode: "tree",
    activeNode: SEC_META.length ? SEC_META[0].id : "",
    leftCollapsed: IS_MOBILE,
    rightCollapsed: true,
    treeMapCollapsed: IS_MOBILE,
    modes: Object.fromEntries(SEC_META.map(s => [s.id, s.default_mode])),
    colors: Object.fromEntries(SEC_META.map(s => [s.id, "none"])),
    modules: {{ glossary: true, derivation: true, examples: true, sticky: true, checkpoint: true, interactive: true, recall: false }},
    pinnedEqs: [],
    srs: {{}},
    notes: []
  }};

  function loadState() {{
    try {{
      let raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) {{
        for (const lk of LEGACY_KEYS) {{ raw = localStorage.getItem(lk); if (raw) break; }}
      }}
      if (!raw) return structuredClone(defaultState);
      const parsed = JSON.parse(raw);
      return {{
        ...structuredClone(defaultState),
        ...parsed,
        modes: {{ ...defaultState.modes, ...(parsed.modes || {{}}) }},
        colors: {{ ...defaultState.colors, ...(parsed.colors || {{}}) }},
        modules: {{ ...defaultState.modules, ...(parsed.modules || {{}}) }},
        pinnedEqs: Array.isArray(parsed.pinnedEqs) ? parsed.pinnedEqs : [],
        srs: (parsed.srs && typeof parsed.srs === "object") ? parsed.srs : {{}},
        notes: Array.isArray(parsed.notes) ? parsed.notes : []
      }};
    }} catch (e) {{
      return structuredClone(defaultState);
    }}
  }}

  const state = loadState();
  function saveState() {{
    try {{ localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); }} catch (e) {{}}
  }}

  function showToast(msg) {{
    const el = document.getElementById("toast");
    el.textContent = msg;
    el.style.display = "block";
    clearTimeout(el._t);
    el._t = setTimeout(() => {{ el.style.display = "none"; }}, 2500);
  }}

  function escapeHtml(str) {{
    return String(str).replace(/[&<>"']/g, m => ({{ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }})[m]);
  }}

  // Inject inline Pin buttons onto formula cards & SRS self-rate rows onto checkpoints
  document.querySelectorAll("[data-eq-id]").forEach(el => {{
    const eqId = el.dataset.eqId;
    if (!FORMULAS_MAP[eqId]) return;
    const titleEl = el.querySelector(".card-title");
    if (titleEl && !titleEl.querySelector(".pin-inline-btn")) {{
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "pin-inline-btn";
      btn.dataset.pinEq = eqId;
      btn.textContent = "📌 钉住此式";
      titleEl.appendChild(btn);
    }}
  }});
  document.querySelectorAll(".checkpoint-box").forEach((box, i) => {{
    const ans = box.querySelector(".cp-answer");
    const sec = box.closest(".chapter-section");
    if (!ans || ans.querySelector(".srs-rate-row")) return;
    const sid = sec ? sec.id : "general";
    const srsId = "cp_" + sid + "_" + i;
    const qText = box.childNodes[0] ? (box.textContent.split("👀")[0] || "").trim().slice(0, 140) : "30秒自检";
    const row = document.createElement("div");
    row.className = "srs-rate-row";
    row.innerHTML =
      '<span>自评掌握度：</span>' +
      '<button type="button" class="btn-mini" data-cp-ok="' + srsId + '">✅ 稳了</button>' +
      '<button type="button" class="btn-mini" data-cp-weak="' + srsId + '" data-srs-sec="' + sid + '" data-srs-title="' + escapeHtml(qText.slice(0, 40)) + '">😵 卡壳·进回炉</button>';
    ans.appendChild(row);
  }});

  // Render Interactive 4-Column Branching Knowledge Tree SVG
  function renderKnowledgeTreeSvg() {{
    const wrap = document.getElementById("treeSvgWrap");
    if (!wrap || !SEC_META.length) return;
    const levels = [[], [], [], []];
    SEC_META.forEach(s => {{
      const d = Math.min(Math.max(s.tree_depth || 0, 0), 3);
      levels[d].push(s);
    }});
    const usedLevels = levels.filter(l => l.length > 0);
    const colW = 215, nodeW = 178, nodeH = 44, rowGap = 14, padX = 16, padY = 16;
    const maxRows = Math.max(...usedLevels.map(l => l.length));
    const svgW = Math.max(720, padX * 2 + usedLevels.length * colW - (colW - nodeW));
    const svgH = Math.max(165, padY * 2 + maxRows * (nodeH + rowGap) - rowGap);

    const pos = {{}};
    usedLevels.forEach((col, ci) => {{
      const totalH = col.length * (nodeH + rowGap) - rowGap;
      const startY = (svgH - totalH) / 2;
      col.forEach((s, ri) => {{
        pos[s.id] = {{ x: padX + ci * colW, y: startY + ri * (nodeH + rowGap) }};
      }});
    }});

    const isDark = state.theme === "dark";
    const edgeColor = isDark ? "#475569" : "#94a3b8";
    const activeEdge = isDark ? "#60a5fa" : "#2563eb";
    const fillBase = isDark ? "#1e293b" : "#f8fafc";
    const fillAct = isDark ? "#172554" : "#eff6ff";
    const textCol = isDark ? "#f1f5f9" : "#0f172a";
    const subCol = isDark ? "#94a3b8" : "#64748b";

    const activeChain = new Set([state.activeNode]);
    let cur = SEC_META.find(s => s.id === state.activeNode);
    while (cur && cur.parent) {{
      activeChain.add(cur.parent);
      cur = SEC_META.find(s => s.id === cur.parent);
    }}

    let edgesSvg = "";
    SEC_META.forEach(s => {{
      if (!s.parent || !pos[s.parent] || !pos[s.id]) return;
      const p1 = pos[s.parent], p2 = pos[s.id];
      const x1 = p1.x + nodeW, y1 = p1.y + nodeH / 2;
      const x2 = p2.x, y2 = p2.y + nodeH / 2;
      const mx = (x1 + x2) / 2;
      const hi = activeChain.has(s.id) && activeChain.has(s.parent);
      edgesSvg += `<path d="M ${{x1}} ${{y1}} C ${{mx}} ${{y1}}, ${{mx}} ${{y2}}, ${{x2}} ${{y2}}" fill="none" stroke="${{hi ? activeEdge : edgeColor}}" stroke-width="${{hi ? 2.4 : 1.5}}" ${{state.modes[s.id] === "skip" ? 'stroke-dasharray="4,3"' : ""}} />`;
    }});

    let nodesSvg = "";
    SEC_META.forEach(s => {{
      const p = pos[s.id];
      if (!p) return;
      const isAct = s.id === state.activeNode;
      const mode = state.modes[s.id] || s.default_mode;
      const color = state.colors[s.id] || "none";
      const stroke = isAct ? activeEdge : (color === "green" ? "#059669" : (color === "red" ? "#dc2626" : (color === "amber" ? "#d97706" : edgeColor)));
      const modeTag = mode === "full" ? "精讲" : (mode === "overview" ? "概览" : "已跳过");
      const opacity = mode === "skip" ? "0.5" : "1";
      const label = (s.code ? s.code + " " : "") + s.short;
      const shortLbl = label.length > 13 ? label.slice(0, 13) + "…" : label;
      const subTxt = (s.tree_edge || "核心节点") + " · " + modeTag;
      const shortSub = subTxt.length > 16 ? subTxt.slice(0, 15) + "…·" + modeTag : subTxt;
      nodesSvg += `<g class="tree-node" data-jump-node="${{s.id}}" opacity="${{opacity}}">`
        + `<rect x="${{p.x}}" y="${{p.y}}" width="${{nodeW}}" height="${{nodeH}}" rx="9" fill="${{isAct ? fillAct : fillBase}}" stroke="${{stroke}}" stroke-width="${{isAct ? 2.4 : 1.3}}" />`
        + `<text x="${{p.x + 10}}" y="${{p.y + 18}}" font-size="11.5" font-weight="700" fill="${{textCol}}">${{escapeHtml(shortLbl)}}</text>`
        + `<text x="${{p.x + 10}}" y="${{p.y + 34}}" font-size="10" fill="${{subCol}}">${{escapeHtml(shortSub)}}</text>`
        + `</g>`;
    }});

    wrap.innerHTML = `<svg viewBox="0 0 ${{svgW}} ${{svgH}}" style="width:100%;max-width:${{svgW}}px;height:auto;display:block;margin:0 auto;">${{edgesSvg}}${{nodesSvg}}</svg>`;
  }}

  function renderPinnedEqs() {{
    const bar = document.getElementById("pinnedEqBar");
    const list = document.getElementById("pinnedEqList");
    const valid = state.pinnedEqs.filter(id => FORMULAS_MAP[id]);
    if (!valid.length) {{ bar.style.display = "none"; list.innerHTML = ""; return; }}
    bar.style.display = "block";
    list.innerHTML = valid.map(id => {{
      const f = FORMULAS_MAP[id];
      return (
        '<div class="pinned-item">' +
        '<div class="pinned-item-main">' +
        '<div class="pinned-item-lbl">' + escapeHtml(f.label) + '</div>' +
        '<div>' + f.formula_html + '</div>' +
        '</div>' +
        '<button type="button" class="btn-mini" data-eq-jump-only="' + id + '" title="跳回原推导">↗</button>' +
        '<button type="button" class="btn-mini" data-unpin-eq="' + id + '" title="取消钉住">×</button>' +
        '</div>'
      );
    }}).join("");
    document.querySelectorAll(".pin-inline-btn[data-pin-eq]").forEach(b => {{
      const on = valid.includes(b.dataset.pinEq);
      b.classList.toggle("pinned", on);
      b.textContent = on ? "📌 已钉住" : "📌 钉住此式";
    }});
  }}

  function getDueSrsList() {{
    const now = Date.now();
    const list = Object.values(state.srs || {{}});
    // Auto-include red-marked sections if user hasn't explicitly tracked items yet
    const trackedIds = new Set(list.map(x => x.id));
    SEC_META.forEach(s => {{
      if (state.colors[s.id] === "red" && !trackedIds.has("sec_" + s.id)) {{
        list.push({{
          id: "sec_" + s.id, secId: s.id, title: (s.code ? s.code + " " : "") + s.title + "（标红薄弱节）",
          promptHtml: "你在目录里把 <strong>" + escapeHtml((s.code ? s.code + " " : "") + s.title) + "</strong> 标成了薄弱节。闭眼口述这一节最核心的 1 条公式与 1 个防坑点！",
          answerHtml: "点下方按钮直达该小节复查核心结论或展开概览。", level: 0, nextDue: 0, isVirtual: true
        }});
      }}
    }});
    return list.sort((a, b) => (a.nextDue || 0) - (b.nextDue || 0)).filter(x => (x.nextDue || 0) <= now || x.isVirtual);
  }}

  function renderSrsDeck() {{
    const box = document.getElementById("srsStage");
    const due = getDueSrsList();
    document.getElementById("srsDueCount").textContent = String(due.length);
    if (!due.length) {{
      const total = Object.keys(state.srs || {{}}).length;
      box.innerHTML =
        '<div style="text-align:center;padding:12px;">' +
        '🎉 <strong>当前没有到期要回炉的易忘点！</strong>（已入库追踪 ' + total + ' 项，全部还在安全记忆周期内）<br/>' +
        '<span style="font-size:13px;color:var(--muted);">平时遇到卡壳的例题/自检/错题点一下“😵 卡壳·进回炉”，系统就会按 10分→1天→3天→7天自动拉你回来复查。</span>' +
        '</div>';
      return;
    }}
    const item = due[0];
    box.innerHTML =
      '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">' +
      '<span class="badge badge-a">待回炉第 1 / ' + due.length + ' 项（当前第 ' + (item.level + 1) + ' 轮记忆）</span>' +
      '<button type="button" class="btn-mini" data-jump-node="' + escapeHtml(item.secId || "") + '">↗ 去看原节</button>' +
      '</div>' +
      '<div style="font-weight:700;margin-bottom:6px;">' + escapeHtml(item.title) + '</div>' +
      '<div style="margin-bottom:10px;">' + item.promptHtml + '</div>' +
      '<div id="srsAnsWrap" style="display:none;padding:10px 12px;background:var(--surface);border-radius:8px;border:1px solid var(--border);margin-bottom:10px;">' + item.answerHtml + '</div>' +
      '<div style="display:flex;flex-wrap:wrap;gap:8px;">' +
      '<button type="button" class="btn-mini btn-primary" id="btnSrsReveal">👀 先自己回想，点我看核对</button>' +
      '<button type="button" class="btn-mini" data-srs-grade="fail" data-srs-id="' + escapeHtml(item.id) + '" style="display:none;">😵 还是忘 (10分钟后再考)</button>' +
      '<button type="button" class="btn-mini btn-primary" data-srs-grade="pass" data-srs-id="' + escapeHtml(item.id) + '" style="display:none;">✅ 想起来了 (拉长间隔)</button>' +
      '</div>';
  }}

  let quizOrder = QUIZ_ITEMS.map((_, i) => i);
  let quizCursor = 0;
  function shuffleQuiz() {{
    for (let i = quizOrder.length - 1; i > 0; i--) {{
      const j = Math.floor(Math.random() * (i + 1));
      [quizOrder[i], quizOrder[j]] = [quizOrder[j], quizOrder[i]];
    }}
    quizCursor = 0;
  }}
  if (quizOrder.length) shuffleQuiz();

  function renderQuizCard() {{
    const box = document.getElementById("quizStage");
    if (!QUIZ_ITEMS.length) {{
      box.innerHTML = '<div style="color:var(--muted);">当前章节未配置随机辨模型题库。</div>';
      return;
    }}
    const q = QUIZ_ITEMS[quizOrder[quizCursor % quizOrder.length]];
    const eqBtn = q.eq_id && FORMULAS_MAP[q.eq_id]
      ? '<a class="eq-ref" data-eq="' + q.eq_id + '" href="#' + q.eq_id + '">' + escapeHtml(FORMULAS_MAP[q.eq_id].label) + '</a>'
      : '';
    box.innerHTML =
      '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">' +
      '<span class="badge badge-info">随机抽测 · 第 ' + ((quizCursor % quizOrder.length) + 1) + ' / ' + quizOrder.length + ' 题（已隐藏章节号防猜题）</span>' +
      '<button type="button" class="btn-mini" id="btnQuizShuffle">🔀 重新洗牌</button>' +
      '</div>' +
      '<div style="font-weight:600;margin-bottom:8px;">' + q.stem_html + '</div>' +
      '<div style="font-size:12.5px;color:var(--muted);margin-bottom:6px;">第一步：考场拿到这题，你立刻认出它套哪个模型？</div>' +
      '<div class="quiz-options">' +
      q.options.map(opt => '<button type="button" class="quiz-opt" data-quiz-pick="' + escapeHtml(opt) + '">' + escapeHtml(opt) + '</button>').join("") +
      '</div>' +
      '<div id="quizFeedback" style="display:none;padding:10px 12px;border-radius:8px;background:var(--surface);border:1px solid var(--border);margin-top:8px;">' +
      '<div id="quizVerdict" style="font-weight:700;margin-bottom:4px;"></div>' +
      '<div style="font-size:13.5px;">' + q.hint_html + (eqBtn ? ' ｜ 相关公式：' + eqBtn : '') + '</div>' +
      '<div style="margin-top:9px;display:flex;flex-wrap:wrap;gap:8px;">' +
      '<button type="button" class="btn-mini" data-quiz-srs="' + escapeHtml(q.id) + '">😵 加入遗忘回炉</button>' +
      '<button type="button" class="btn-mini btn-primary" id="btnQuizNext">下一道 →</button>' +
      '</div></div>';
  }}

  function applyState() {{
    document.documentElement.setAttribute("data-theme", state.theme);
    document.getElementById("btnTheme").textContent = state.theme === "dark" ? "☀️ 浅色" : "🌙 深色";

    document.body.classList.toggle("study-learn", state.studyMode === "learn");
    document.body.classList.toggle("study-sprint", state.studyMode === "sprint");
    document.body.classList.toggle("study-review", state.studyMode === "review");
    document.querySelectorAll(".study-switch .view-btn").forEach(b => b.classList.toggle("active", b.dataset.study === state.studyMode));

    const isTree = state.viewMode === "tree";
    document.body.classList.toggle("view-tree", isTree);
    document.body.classList.toggle("view-scroll", !isTree);
    document.getElementById("btnViewTree").classList.toggle("active", isTree);
    document.getElementById("btnViewScroll").classList.toggle("active", !isTree);

    document.body.classList.toggle("left-collapsed", !!state.leftCollapsed);
    document.body.classList.toggle("right-collapsed", !!state.rightCollapsed);
    document.getElementById("btnToggleLeft").classList.toggle("active-btn", !state.leftCollapsed);
    document.getElementById("btnToggleRight").classList.toggle("active-btn", !state.rightCollapsed);
    const inFocus = state.leftCollapsed && state.rightCollapsed;
    document.getElementById("btnFocusMode").classList.toggle("active-btn", inFocus);
    document.getElementById("btnFocusMode").textContent = inFocus ? "✨ 退出专注" : "🧘 专注";

    const tmCard = document.getElementById("treeMapCard");
    if (tmCard) {{
      tmCard.classList.toggle("collapsed", !!state.treeMapCollapsed);
      document.getElementById("btnToggleTreeMap").textContent = state.treeMapCollapsed ? "展开导图" : "收起导图";
    }}

    document.body.classList.toggle("recall-mode", !!state.modules.recall);
    Object.entries(state.modules).forEach(([mod, on]) => {{
      if (mod !== "recall") document.body.classList.toggle("hide-" + mod, !on);
      const chip = document.querySelector('.toggle-chip[data-mod="' + mod + '"]');
      if (chip) chip.classList.toggle("on", !!on);
    }});

    let mastered = 0, activeCount = 0;
    const fullList = [], ovList = [], skipList = [];
    SEC_META.forEach(s => {{
      const mode = state.modes[s.id] || s.default_mode;
      const color = state.colors[s.id] || "none";
      const isActive = s.id === state.activeNode;
      const secEl = document.getElementById(s.id);
      const navEl = document.querySelector('.nav-item[data-nav-id="' + s.id + '"]');
      if (secEl) {{
        secEl.dataset.mode = mode;
        secEl.dataset.color = color;
        secEl.classList.toggle("node-active", isActive);
      }}
      if (navEl) {{
        navEl.dataset.mode = mode;
        navEl.dataset.color = color;
        navEl.classList.toggle("is-active", isActive);
      }}
      if (mode !== "skip") {{
        activeCount++;
        if (color === "green") mastered++;
      }}
      const label = (s.code ? s.code + " " : "") + s.title;
      if (mode === "full") fullList.push(label);
      else if (mode === "overview") ovList.push(label);
      else skipList.push(label);
    }});

    const pct = activeCount ? Math.round((mastered / activeCount) * 100) : 0;
    document.getElementById("masteryStat").textContent = pct + "% 已掌握";
    document.getElementById("progressFill").style.width = pct + "%";

    const modLabels = [];
    if (state.modules.glossary) modLabels.push("符号词典");
    if (state.modules.derivation) modLabels.push("公式推导");
    if (state.modules.examples) modLabels.push("课本例题");
    if (state.modules.sticky) modLabels.push(PERSONA + "便利贴");
    if (state.modules.checkpoint) modLabels.push("30秒自检");
    if (state.modules.interactive) modLabels.push("白板/仿真");

    document.getElementById("liveSummaryText").innerHTML =
      "<strong>精讲板块</strong>：" + (fullList.length ? fullList.join("、") : "无") + "<br/>" +
      "<strong>概览速览</strong>：" + (ovList.length ? ovList.join("、") : "无") + "<br/>" +
      "<strong>已跳过</strong>：" + (skipList.length ? skipList.join("、") : "无") + "<br/>" +
      "<strong>已开启模块</strong>：" + (modLabels.length ? modLabels.join(" + ") : "仅核心干货") +
      (!state.modules.glossary ? "（符号词典：按需求略过）" : "");

    renderKnowledgeTreeSvg();
    renderPinnedEqs();
    renderSrsDeck();
    if (!document.getElementById("quizStage").innerHTML) renderQuizCard();
    renderNotes();
    window.dispatchEvent(new CustomEvent("aitutor-theme", {{ detail: state.theme }}));
  }}

  // Bidirectional jump stack for formula cross-links
  const jumpStack = [];
  function updateJumpBackPill() {{
    const pill = document.getElementById("jumpBackPill");
    if (!jumpStack.length) {{ pill.style.display = "none"; return; }}
    const top = jumpStack[jumpStack.length - 1];
    pill.style.display = "block";
    pill.textContent = "↩ 返回刚才看的：" + top.label + " (按 B)";
  }}

  function jumpToNode(sid, skipScroll) {{
    if (!sid || !document.getElementById(sid)) return;
    state.activeNode = sid;
    saveState();
    applyState();
    if (!skipScroll) {{
      const target = document.getElementById(sid);
      if (target) target.scrollIntoView({{ behavior: "smooth", block: "start" }});
    }}
  }}

  function jumpToEquation(eqId) {{
    const f = FORMULAS_MAP[eqId];
    if (!f) return;
    const curSec = SEC_META.find(s => s.id === state.activeNode);
    jumpStack.push({{
      secId: state.activeNode,
      scrollY: window.scrollY,
      label: curSec ? ((curSec.code || "") + " " + curSec.short).trim() : "上一位置"
    }});
    updateJumpBackPill();

    if (f.sec_id && document.getElementById(f.sec_id)) {{
      if (state.modes[f.sec_id] === "skip") state.modes[f.sec_id] = "full";
      state.activeNode = f.sec_id;
      saveState();
      applyState();
    }}
    const targetCard = document.querySelector('[data-eq-id="' + eqId + '"]') || document.getElementById(f.sec_id);
    if (targetCard) {{
      targetCard.scrollIntoView({{ behavior: "smooth", block: "center" }});
      targetCard.classList.remove("eq-flash");
      void targetCard.offsetWidth;
      targetCard.classList.add("eq-flash");
    }}
    showToast("已定位至【" + f.label + "】，右上或右下可随时一键返回");
  }}

  function popJumpBack() {{
    if (!jumpStack.length) return;
    const prev = jumpStack.pop();
    updateJumpBackPill();
    if (prev.secId) {{
      state.activeNode = prev.secId;
      saveState();
      applyState();
    }}
    setTimeout(() => window.scrollTo({{ top: prev.scrollY, behavior: "smooth" }}), 30);
  }}
  document.getElementById("jumpBackPill").addEventListener("click", popJumpBack);

  // Study mode switcher (📖 精学 / ⚡ 突击 / 🔁 复盘)
  function switchStudyMode(mode) {{
    state.studyMode = mode;
    if (mode === "learn") {{
      SEC_META.forEach(s => {{ state.modes[s.id] = s.default_mode; }});
      state.modules = {{ glossary: true, derivation: true, examples: true, sticky: true, checkpoint: true, interactive: true, recall: false }};
      showToast("已切至【📖 精学】：全量 L1 零省略 + 白板与物理实验");
    }} else if (mode === "sprint") {{
      SEC_META.forEach(s => {{
        if (s.id === "sec-exercises" || s.id === "sec-cheatsheet") state.modes[s.id] = "full";
        else if ((s.grades || []).includes("S") || (s.grades || []).includes("A")) state.modes[s.id] = "overview";
        else state.modes[s.id] = "skip";
      }});
      state.modules = {{ glossary: false, derivation: false, examples: true, sticky: false, checkpoint: true, interactive: false, recall: false }};
      showToast("已切至【⚡ 突击】：已收起长推导与白板，直出题眼雷达 + 核心速览 + 习题 + 速记卡！");
    }} else if (mode === "review") {{
      state.modules.recall = true;
      showToast("已切至【🔁 复盘】：已开启遮罩自测 + 遗忘回炉 + 跨节抽测！");
      window.scrollTo({{ top: 0, behavior: "smooth" }});
    }}
    saveState();
    applyState();
  }}
  document.querySelectorAll(".study-switch .view-btn").forEach(btn => {{
    btn.addEventListener("click", () => switchStudyMode(btn.dataset.study));
  }});

  // Quiet Focus Timer (25 min Pomodoro)
  let timerSec = 25 * 60, timerId = null;
  const btnTimer = document.getElementById("btnTimer");
  function renderTimer() {{
    const m = String(Math.floor(timerSec / 60)).padStart(2, "0");
    const s = String(timerSec % 60).padStart(2, "0");
    btnTimer.textContent = (timerId ? "⏸️ " : "⏱️ ") + m + ":" + s;
    btnTimer.classList.toggle("timer-running", !!timerId);
  }}
  btnTimer.addEventListener("click", () => {{
    if (timerId) {{ clearInterval(timerId); timerId = null; renderTimer(); return; }}
    timerId = setInterval(() => {{
      if (timerSec <= 0) {{ clearInterval(timerId); timerId = null; timerSec = 25 * 60; renderTimer(); showToast("⏱️ 一轮 25 分钟专注完成！休息 3 分钟或继续推进下一节点"); return; }}
      timerSec--; renderTimer();
    }}, 1000);
    renderTimer();
  }});
  btnTimer.addEventListener("dblclick", () => {{
    if (timerId) {{ clearInterval(timerId); timerId = null; }}
    timerSec = 25 * 60; renderTimer(); showToast("已重置专注计时器");
  }});

  // Delegated click handler
  document.addEventListener("click", (e) => {{
    const eqLink = e.target.closest(".eq-ref[data-eq]");
    if (eqLink) {{ e.preventDefault(); hideEqTooltipNow(); jumpToEquation(eqLink.dataset.eq); return; }}

    const eqJumpOnly = e.target.closest("[data-eq-jump-only]");
    if (eqJumpOnly) {{ jumpToEquation(eqJumpOnly.dataset.eqJumpOnly); return; }}

    const pinBtn = e.target.closest("[data-pin-eq]");
    if (pinBtn) {{
      const fid = pinBtn.dataset.pinEq;
      if (state.pinnedEqs.includes(fid)) state.pinnedEqs = state.pinnedEqs.filter(x => x !== fid);
      else state.pinnedEqs = [fid, ...state.pinnedEqs.filter(x => x !== fid)].slice(0, 3);
      saveState(); renderPinnedEqs();
      showToast(state.pinnedEqs.includes(fid) ? "已钉到左下角！刷题时不用来回翻了" : "已取消钉住");
      return;
    }}
    const unpinBtn = e.target.closest("[data-unpin-eq]");
    if (unpinBtn) {{
      state.pinnedEqs = state.pinnedEqs.filter(x => x !== unpinBtn.dataset.unpinEq);
      saveState(); renderPinnedEqs(); return;
    }}

    const jump = e.target.closest("[data-jump-node]");
    if (jump) {{ jumpToNode(jump.dataset.jumpNode); return; }}

    const modeBtn = e.target.closest("[data-set-mode]");
    if (modeBtn) {{ state.modes[modeBtn.dataset.target] = modeBtn.dataset.setMode; saveState(); applyState(); return; }}

    const colBtn = e.target.closest("[data-set-color]");
    if (colBtn) {{ state.colors[colBtn.dataset.target] = colBtn.dataset.setColor; saveState(); applyState(); return; }}

    const chip = e.target.closest(".toggle-chip[data-mod]");
    if (chip) {{ state.modules[chip.dataset.mod] = !state.modules[chip.dataset.mod]; saveState(); applyState(); return; }}

    const cloze = e.target.closest(".cloze-pill");
    if (cloze) {{ cloze.classList.toggle("revealed"); return; }}

    if (document.body.classList.contains("recall-mode")) {{
      const hl = e.target.closest("mark.hl");
      if (hl) {{ hl.classList.toggle("peeked"); return; }}
    }}

    const exHintBtn = e.target.closest(".btn-ex-hint");
    if (exHintBtn) {{ const card = exHintBtn.closest(".ex-progressive"); if (card) card.classList.toggle("show-hint"); return; }}
    const exSolBtn = e.target.closest(".btn-ex-sol");
    if (exSolBtn) {{ const card = exSolBtn.closest(".ex-progressive"); if (card) card.classList.toggle("show-sol"); return; }}
    if (e.target.closest("#btnExExpandAll")) {{
      document.querySelectorAll(".ex-progressive").forEach(c => c.classList.add("show-hint", "show-sol"));
      showToast("已全部展开题解"); return;
    }}
    if (e.target.closest("#btnExCollapseAll")) {{
      document.querySelectorAll(".ex-progressive").forEach(c => c.classList.remove("show-hint", "show-sol"));
      showToast("已收起为防剧透模式"); return;
    }}

    const addExSrs = e.target.closest("[data-ex-srs]");
    if (addExSrs) {{
      const card = addExSrs.closest(".ex-progressive");
      const title = card?.querySelector(".card-title")?.textContent?.split("📌")[0]?.trim() || "课后难题";
      const hintHtml = card?.querySelector(".ex-hint")?.innerHTML || "自查列式思路";
      const solHtml = card?.querySelector(".ex-sol")?.innerHTML || "";
      state.srs[addExSrs.dataset.exSrs] = {{
        id: addExSrs.dataset.exSrs, secId: "sec-exercises", title,
        promptHtml: "还记得这道题的【第一笔破局思路】吗？<br/>" + hintHtml,
        answerHtml: solHtml || hintHtml, level: 0, nextDue: Date.now()
      }};
      saveState(); renderSrsDeck();
      showToast("已收入【🔁 遗忘回炉队列】！"); return;
    }}

    const cpWeak = e.target.closest("[data-cp-weak]");
    if (cpWeak) {{
      const box = cpWeak.closest(".checkpoint-box");
      const ans = box?.querySelector(".cp-answer")?.innerHTML?.split('<div class="srs-rate-row">')[0] || "";
      state.srs[cpWeak.dataset.cpWeak] = {{
        id: cpWeak.dataset.cpWeak, secId: cpWeak.dataset.srsSec || "sec-16-1",
        title: cpWeak.dataset.srsTitle || "自检卡壳点",
        promptHtml: box?.childNodes[0]?.textContent || "自检问题",
        answerHtml: ans, level: 0, nextDue: Date.now()
      }};
      saveState(); renderSrsDeck();
      showToast("已记入遗忘回炉，10 分钟后会自动提醒你复查"); return;
    }}
    const cpOk = e.target.closest("[data-cp-ok]");
    if (cpOk) {{
      if (state.srs[cpOk.dataset.cpOk]) delete state.srs[cpOk.dataset.cpOk];
      saveState(); renderSrsDeck(); showToast("✅ 这条已稳！"); return;
    }}

    // Review deck actions
    const rTab = e.target.closest(".r-tab[data-rtab]");
    if (rTab) {{
      document.querySelectorAll(".r-tab").forEach(b => b.classList.toggle("active", b === rTab));
      document.getElementById("srsStage").style.display = rTab.dataset.rtab === "srs" ? "block" : "none";
      document.getElementById("quizStage").style.display = rTab.dataset.rtab === "quiz" ? "block" : "none";
      return;
    }}
    if (e.target.closest("#btnSrsReveal")) {{
      const w = document.getElementById("srsAnsWrap");
      if (w) w.style.display = "block";
      document.querySelectorAll("[data-srs-grade]").forEach(b => b.style.display = "inline-block");
      e.target.style.display = "none"; return;
    }}
    const srsGrade = e.target.closest("[data-srs-grade]");
    if (srsGrade) {{
      const id = srsGrade.dataset.srsId;
      const item = state.srs[id];
      if (srsGrade.dataset.srsGrade === "pass") {{
        if (item) {{
          item.level = Math.min((item.level || 0) + 1, SRS_INTERVALS_MS.length - 1);
          item.nextDue = Date.now() + SRS_INTERVALS_MS[item.level];
        }} else if (id.startsWith("sec_")) {{
          state.colors[id.slice(4)] = "amber";
        }}
        showToast("✅ 已拉长复习间隔！");
      }} else {{
        if (item) {{ item.level = 0; item.nextDue = Date.now() + SRS_INTERVALS_MS[0]; }}
        showToast("😵 已重置到 10 分钟后回炉");
      }}
      saveState(); applyState(); return;
    }}
    const qOpt = e.target.closest(".quiz-opt[data-quiz-pick]");
    if (qOpt) {{
      const q = QUIZ_ITEMS[quizOrder[quizCursor % quizOrder.length]];
      const picked = qOpt.dataset.quizPick;
      const ok = picked === q.answer_model;
      document.querySelectorAll(".quiz-opt").forEach(b => {{
        b.disabled = true;
        if (b.dataset.quizPick === q.answer_model) b.classList.add("ok");
        else if (b === qOpt) b.classList.add("bad");
      }});
      document.getElementById("quizVerdict").textContent = ok
        ? "✅ 秒选正确！就是【" + q.answer_model + "】"
        : "❌ 选偏了，正确模型是【" + q.answer_model + "】";
      document.getElementById("quizVerdict").style.color = ok ? "var(--green)" : "var(--red)";
      document.getElementById("quizFeedback").style.display = "block";
      return;
    }}
    const qSrs = e.target.closest("[data-quiz-srs]");
    if (qSrs) {{
      const q = QUIZ_ITEMS.find(x => x.id === qSrs.dataset.quizSrs);
      if (q) {{
        state.srs["q_" + q.id] = {{
          id: "q_" + q.id, secId: q.sec_id || "", title: "跨节抽测：" + q.answer_model,
          promptHtml: q.stem_html, answerHtml: "<strong>模型：" + escapeHtml(q.answer_model) + "</strong><br/>" + q.hint_html,
          level: 0, nextDue: Date.now()
        }};
        saveState(); renderSrsDeck(); showToast("已把这道抽测题加入回炉队列！");
      }}
      return;
    }}
    if (e.target.closest("#btnQuizNext")) {{ quizCursor++; renderQuizCard(); return; }}
    if (e.target.closest("#btnQuizShuffle")) {{ shuffleQuiz(); renderQuizCard(); showToast("已重新随机洗牌"); return; }}

    const preset = e.target.closest(".preset-btn[data-preset]");
    if (preset) {{
      const p = preset.dataset.preset;
      if (p === "L1") {{
        state.studyMode = "learn";
        SEC_META.forEach(s => {{ state.modes[s.id] = s.default_mode === "skip" ? "skip" : "full"; }});
        state.modules = {{ glossary: true, derivation: true, examples: true, sticky: true, checkpoint: true, interactive: true, recall: false }};
        showToast("已切换：L1 零基础全量保姆预设");
      }} else if (p === "L2") {{
        state.studyMode = "learn";
        SEC_META.forEach((s, i) => {{ state.modes[s.id] = i === 0 ? "overview" : (s.default_mode === "skip" ? "skip" : "full"); }});
        state.modules = {{ glossary: true, derivation: true, examples: true, sticky: true, checkpoint: true, interactive: true, recall: false }};
        showToast("已切换：L2 均衡混排预设");
      }} else if (p === "L3") {{
        switchStudyMode("sprint"); return;
      }}
      saveState(); applyState(); return;
    }}

    const cpBtn = e.target.closest(".cp-toggle");
    if (cpBtn) {{
      const box = cpBtn.closest(".checkpoint-box");
      if (box) {{
        box.classList.toggle("revealed");
        cpBtn.textContent = box.classList.contains("revealed") ? "🙈 收起参考答案" : "👀 点我看参考答案";
      }}
      return;
    }}

    // Whiteboard step, Play/Pause & Ask current step
    const wbPlay = e.target.closest(".wb-play");
    if (wbPlay) {{ toggleWbPlay(wbPlay.dataset.wb); return; }}
    const wbAsk = e.target.closest(".wb-ask-step");
    if (wbAsk) {{
      pauseAllWhiteboards();
      const wbId = wbAsk.dataset.wb;
      const box = document.querySelector('.whiteboard-box[data-wb-id="' + wbId + '"]');
      const title = box?.querySelector(".wb-slide.active .wb-step-title")?.textContent?.trim() || "当前推导步骤";
      copyQuestionContext("⏸ 我停在了【" + title + "】，能再用更直白的话给我拆一下这一步怎么变过来的吗？", "");
      return;
    }}

    const wbPrev = e.target.closest(".wb-prev");
    const wbNext = e.target.closest(".wb-next");
    const wbDot = e.target.closest(".wb-dot");
    if (wbPrev || wbNext || wbDot) {{
      const wbId = (wbPrev || wbNext || wbDot).dataset.wb;
      pauseWb(wbId);
      const box = document.querySelector('.whiteboard-box[data-wb-id="' + wbId + '"]');
      if (!box) return;
      const total = parseInt(box.dataset.total, 10);
      let cur = parseInt(box.dataset.cur, 10);
      if (wbPrev) cur = (cur - 1 + total) % total;
      else if (wbNext) cur = (cur + 1) % total;
      else cur = parseInt(wbDot.dataset.goto, 10);
      setWbStep(box, cur);
    }}
  }});

  // Whiteboard Play / Pause state & controller
  const wbTimers = {{}};
  function setWbStep(box, cur) {{
    const total = parseInt(box.dataset.total, 10) || 1;
    box.dataset.cur = String(cur);
    box.querySelectorAll(".wb-slide").forEach(el => el.classList.toggle("active", parseInt(el.dataset.step, 10) === cur));
    box.querySelectorAll(".wb-dot").forEach(el => el.classList.toggle("active", parseInt(el.dataset.goto, 10) === cur));
    const fill = box.querySelector(".wb-progress-fill");
    if (fill) fill.style.width = (((cur + 1) / total) * 100).toFixed(1) + "%";
  }}
  function pauseWb(wbId) {{
    if (wbTimers[wbId]) {{ clearInterval(wbTimers[wbId]); delete wbTimers[wbId]; }}
    const box = document.querySelector('.whiteboard-box[data-wb-id="' + wbId + '"]');
    const btn = box?.querySelector(".wb-play");
    if (btn) {{ btn.classList.remove("playing"); btn.textContent = "▶ 播讲"; }}
  }}
  function pauseAllWhiteboards() {{ Object.keys(wbTimers).forEach(pauseWb); }}
  function toggleWbPlay(wbId) {{
    if (wbTimers[wbId]) {{ pauseWb(wbId); showToast("⏸ 已暂停播讲（按 Space 或点 ▶ 继续）"); return; }}
    const box = document.querySelector('.whiteboard-box[data-wb-id="' + wbId + '"]');
    if (!box) return;
    const total = parseInt(box.dataset.total, 10) || 1;
    const btn = box.querySelector(".wb-play");
    if (btn) {{ btn.classList.add("playing"); btn.textContent = "⏸ 暂停"; }}
    showToast("▶ 已开始逐步播讲（每 6 秒推进，按空格或随时点暂停提问）");
    wbTimers[wbId] = setInterval(() => {{
      let cur = parseInt(box.dataset.cur, 10) || 0;
      if (cur + 1 >= total) {{ pauseWb(wbId); showToast("✅ 本组白板已播讲完！可以拖下面滑块亲自验证"); return; }}
      setWbStep(box, cur + 1);
    }}, 6000);
  }}

  // Clean offline context packer (copies section + step + pinned formulas to paste straight into Harness / AI chat)
  async function copyQuestionContext(question, quoteText) {{
    const q = (question || "").trim();
    if (!q) return;
    const curSec = SEC_META.find(s => s.id === state.activeNode);
    const secLabel = curSec ? ((curSec.code ? curSec.code + " " : "") + curSec.title) : "当前章节";
    const activeSecEl = document.getElementById(state.activeNode);
    const stepTitle = activeSecEl?.querySelector(".wb-slide.active .wb-step-title")?.textContent?.trim() || "";
    const pinnedLabels = state.pinnedEqs.map(id => FORMULAS_MAP[id]?.label || id).join("；");
    const packed = `我在学【${{secLabel}}】${{stepTitle ? "（停在：" + stepTitle + "）" : ""}}${{pinnedLabels ? "，钉住公式：" + pinnedLabels : ""}}${{quoteText ? "，划选：“" + quoteText + "”" : ""}}。问题：${{q}}（请按${{PERSONA}}风格大白话一步步讲透，别跳步）`;
    try {{ await navigator.clipboard.writeText(packed); }} catch (e) {{}}
    showToast("📋 已复制当前步骤与公式上下文，直接粘贴回主 AI 对话窗即可追问！");
  }}

  document.getElementById("btnViewTree").addEventListener("click", () => {{ state.viewMode = "tree"; saveState(); applyState(); }});
  document.getElementById("btnViewScroll").addEventListener("click", () => {{ state.viewMode = "scroll"; saveState(); applyState(); }});
  document.getElementById("btnToggleLeft").addEventListener("click", () => {{ state.leftCollapsed = !state.leftCollapsed; saveState(); applyState(); }});
  document.getElementById("edgeOpenLeft").addEventListener("click", () => {{ state.leftCollapsed = false; saveState(); applyState(); }});
  document.getElementById("btnToggleRight").addEventListener("click", () => {{ state.rightCollapsed = !state.rightCollapsed; saveState(); applyState(); }});
  document.getElementById("edgeOpenRight").addEventListener("click", () => {{ state.rightCollapsed = false; saveState(); applyState(); }});
  document.getElementById("btnFocusMode").addEventListener("click", () => {{
    const turnOn = !(state.leftCollapsed && state.rightCollapsed);
    state.leftCollapsed = turnOn;
    state.rightCollapsed = turnOn;
    saveState(); applyState();
    showToast(turnOn ? "已开启极简专注模式（按 F 或点边缘拉回）" : "已恢复目录侧栏");
  }});
  document.getElementById("btnToggleTreeMap").addEventListener("click", () => {{ state.treeMapCollapsed = !state.treeMapCollapsed; saveState(); applyState(); }});
  document.getElementById("btnTheme").addEventListener("click", () => {{ state.theme = state.theme === "dark" ? "light" : "dark"; saveState(); applyState(); }});
  document.getElementById("btnClearPins").addEventListener("click", () => {{ state.pinnedEqs = []; saveState(); renderPinnedEqs(); }});

  // Print dropdown menu
  const printPop = document.getElementById("printPopover");
  document.getElementById("btnPrintMenu").addEventListener("click", (e) => {{
    e.stopPropagation();
    printPop.classList.toggle("open");
  }});
  document.getElementById("btnPrintFull").addEventListener("click", () => {{
    printPop.classList.remove("open");
    document.body.classList.remove("print-weak-only");
    showToast("正在排版：请在打印面板选“另存为 PDF”");
    setTimeout(() => window.print(), 180);
  }});
  document.getElementById("btnPrintWeak").addEventListener("click", () => {{
    printPop.classList.remove("open");
    const hasMarked = Object.values(state.colors).some(c => c === "red" || c === "amber");
    if (!hasMarked) showToast("提示：你还没给任何小节标红/标黄，将保留习题与速记卡生成急救版");
    document.body.classList.add("print-weak-only");
    setTimeout(() => {{
      window.print();
      setTimeout(() => document.body.classList.remove("print-weak-only"), 500);
    }}, 180);
  }});
  document.addEventListener("click", (e) => {{ if (!e.target.closest(".print-menu-wrap")) printPop.classList.remove("open"); }});

  // Personal learning assets export / import / copy digest
  document.getElementById("btnExportSave").addEventListener("click", () => {{
    const blob = new Blob([JSON.stringify(state, null, 2)], {{ type: "application/json" }});
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = DOC_ID + "_学习存档.json";
    a.click();
    showToast("已导出学习进度与笔记存档 .json");
  }});
  document.getElementById("btnImportSave").addEventListener("click", () => document.getElementById("importSaveInput").click());
  document.getElementById("importSaveInput").addEventListener("change", (e) => {{
    const file = e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {{
      try {{
        const imported = JSON.parse(reader.result);
        Object.assign(state, imported);
        saveState(); applyState();
        showToast("已成功恢复历史笔记、标色与复习队列！");
      }} catch (err) {{ showToast("存档文件格式无效"); }}
    }};
    reader.readAsText(file);
  }});
  document.getElementById("btnCopyWeakPrompt").addEventListener("click", async () => {{
    const weakSecs = SEC_META.filter(s => state.colors[s.id] === "red" || state.colors[s.id] === "amber").map(s => (s.code ? s.code + " " : "") + s.title);
    const srsTitles = Object.values(state.srs || {{}}).map(x => x.title);
    const noteLines = state.notes.slice(0, 6).map(n => `- [${{n.sec}}] ${{n.body}}（原文：${{n.quote}}）`);
    const digest = [
      `请用${{PERSONA}}风格针对我在【${{document.title}}】里的薄弱点定向开小灶：`,
      `1. 目录标红/重点小节：${{weakSecs.length ? weakSecs.join("、") : "暂无"}}`,
      `2. 卡壳进回炉的坑：${{srsTitles.length ? srsTitles.join("、") : "暂无"}}`,
      `3. 我的划词疑问：\\n${{noteLines.length ? noteLines.join("\\n") : "暂无"}}`,
    ].join("\\n");
    try {{
      await navigator.clipboard.writeText(digest);
      showToast("已复制薄弱点摘要！直接粘贴回对话发给" + PERSONA + "就行");
    }} catch (err) {{ window.prompt("复制下面这段发给" + PERSONA + "：", digest); }}
  }});

  // Hover Equation Tooltip with Pin & Jump buttons
  const eqTt = document.getElementById("eqTooltip");
  let activeHoverEqId = "", eqHideTimer = null;
  function hideEqTooltipNow() {{ clearTimeout(eqHideTimer); eqTt.style.display = "none"; }}
  function scheduleHideEqTooltip() {{ eqHideTimer = setTimeout(() => {{ eqTt.style.display = "none"; }}, 220); }}

  document.addEventListener("mouseover", (e) => {{
    const link = e.target.closest(".eq-ref[data-eq]");
    if (link) {{
      clearTimeout(eqHideTimer);
      const fid = link.dataset.eq;
      const f = FORMULAS_MAP[fid];
      if (!f) return;
      activeHoverEqId = fid;
      document.getElementById("eqtHead").textContent = "📐 " + f.label;
      document.getElementById("eqtMath").innerHTML = f.formula_html;
      document.getElementById("eqtMeaning").innerHTML = f.meaning_html;
      document.getElementById("eqtPit").innerHTML = f.pitfall_html ? ("🚨 " + f.pitfall_html) : "";
      eqTt.style.display = "block";
      const r = link.getBoundingClientRect();
      const top = r.top > 180 ? r.top - eqTt.offsetHeight - 8 : r.bottom + 8;
      const left = Math.min(Math.max(12, r.left - 24), window.innerWidth - eqTt.offsetWidth - 12);
      eqTt.style.top = Math.max(56, top) + "px";
      eqTt.style.left = left + "px";
      return;
    }}
    if (e.target.closest("#eqTooltip")) clearTimeout(eqHideTimer);
  }});
  document.addEventListener("mouseout", (e) => {{
    if (e.target.closest(".eq-ref[data-eq]") || e.target.closest("#eqTooltip")) scheduleHideEqTooltip();
  }});
  document.getElementById("eqtBtnPin").addEventListener("click", () => {{
    if (!activeHoverEqId) return;
    state.pinnedEqs = [activeHoverEqId, ...state.pinnedEqs.filter(x => x !== activeHoverEqId)].slice(0, 3);
    saveState(); renderPinnedEqs(); hideEqTooltipNow();
    showToast("已把公式钉到左下角！");
  }});
  document.getElementById("eqtBtnJump").addEventListener("click", () => {{
    if (!activeHoverEqId) return;
    hideEqTooltipNow();
    jumpToEquation(activeHoverEqId);
  }});

  // Hover Symbol Concept Tooltip
  const tt = document.getElementById("symTooltip");
  document.addEventListener("mouseover", (e) => {{
    const el = e.target.closest(".sym-tip[data-sym]");
    if (!el) return;
    const key = el.dataset.sym;
    const info = SYM_DICT[key];
    if (!info) return;
    document.getElementById("ttHead").textContent = key + " · 概念定义（读作：" + info.pron + "）";
    document.getElementById("ttBody").textContent = info.meaning;
    document.getElementById("ttUnit").textContent = (info.unit ? "常见单位：" + info.unit : "") + (info.first ? " ｜ 首次出现：" + info.first : "");
    tt.style.display = "block";
    const r = el.getBoundingClientRect();
    const top = r.top > 120 ? r.top - tt.offsetHeight - 8 : r.bottom + 8;
    const left = Math.min(Math.max(12, r.left - 20), window.innerWidth - tt.offsetWidth - 12);
    tt.style.top = top + "px";
    tt.style.left = left + "px";
  }});
  document.addEventListener("mouseout", (e) => {{
    if (e.target.closest(".sym-tip[data-sym]")) tt.style.display = "none";
  }});

  // Selection popover
  const pop = document.getElementById("selPopover");
  let pendingSelText = "", pendingSecLabel = "", pendingRange = null;
  document.getElementById("mainPane").addEventListener("mouseup", () => {{
    setTimeout(() => {{
      const sel = window.getSelection();
      if (!sel || sel.isCollapsed) {{ pop.style.display = "none"; return; }}
      const text = sel.toString().trim();
      if (text.length < 2 || text.length > 400) {{ pop.style.display = "none"; return; }}
      const range = sel.getRangeAt(0);
      const sec = range.startContainer.parentElement ? range.startContainer.parentElement.closest(".chapter-section") : null;
      pendingSelText = text;
      pendingRange = range.cloneRange();
      pendingSecLabel = sec ? (sec.querySelector("h2")?.textContent?.slice(0, 26) || "正文") : "本章概览";
      const rect = range.getBoundingClientRect();
      pop.style.display = "flex";
      pop.style.top = Math.max(60, rect.top - 42) + "px";
      pop.style.left = Math.min(Math.max(12, rect.left + rect.width / 2 - 110), window.innerWidth - 240) + "px";
    }}, 10);
  }});
  document.addEventListener("mousedown", (e) => {{ if (!e.target.closest("#selPopover")) pop.style.display = "none"; }});

  document.getElementById("actHighlight").addEventListener("click", () => {{
    if (pendingRange) {{
      try {{
        const span = document.createElement("span");
        span.className = "user-hl";
        pendingRange.surroundContents(span);
        showToast("已荧光标亮！");
      }} catch (e) {{ showToast("跨段落选区建议直接“挂笔记”记录～"); }}
    }}
    pop.style.display = "none";
    window.getSelection()?.removeAllRanges();
  }});

  document.getElementById("actNote").addEventListener("click", () => {{
    pop.style.display = "none";
    const comment = window.prompt("写下你的疑问、白话理解或备忘：", "这里没太懂，回头重点看");
    if (comment === null) return;
    state.notes.unshift({{
      id: Date.now(), sec: pendingSecLabel, quote: pendingSelText.slice(0, 90),
      body: comment.trim() || "重点标记",
      time: new Date().toLocaleTimeString([], {{ hour: "2-digit", minute: "2-digit" }})
    }});
    state.rightCollapsed = false;
    saveState(); applyState();
    showToast("已挂到右侧笔记栏！");
  }});

  document.getElementById("actAsk").addEventListener("click", async () => {{
    pop.style.display = "none";
    copyQuestionContext("请用大白话+1个最简例子给我讲透上面划选这段到底在说啥", pendingSelText);
  }});

  document.getElementById("btnClearNotes").addEventListener("click", () => {{
    if (!state.notes.length) return;
    state.notes = []; saveState(); renderNotes(); showToast("已清空侧边笔记");
  }});

  function renderNotes() {{
    const list = document.getElementById("notesList");
    const empty = document.getElementById("emptyNotes");
    document.getElementById("noteCount").textContent = String(state.notes.length);
    if (!state.notes.length) {{ list.innerHTML = ""; empty.style.display = "block"; return; }}
    empty.style.display = "none";
    list.innerHTML = state.notes.map(n =>
      '<div class="note-card">' +
      '<div class="note-quote">“' + escapeHtml(n.quote) + '”</div>' +
      '<div>' + escapeHtml(n.body) + '</div>' +
      '<div class="note-meta"><span>' + escapeHtml(n.sec) + ' · ' + escapeHtml(n.time) + '</span>' +
      '<button type="button" class="note-del" data-del-note="' + n.id + '">删除</button></div>' +
      '</div>'
    ).join("");
  }}
  document.getElementById("notesList").addEventListener("click", (e) => {{
    const del = e.target.closest("[data-del-note]");
    if (!del) return;
    state.notes = state.notes.filter(n => n.id !== Number(del.dataset.delNote));
    saveState(); renderNotes();
  }});

  // Single-hand Keyboard Shortcuts (ignore inputs & modifiers)
  document.addEventListener("keydown", (e) => {{
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.target.closest("input, textarea, select")) return;
    if (e.key === "Escape") {{
      hideEqTooltipNow();
      pop.style.display = "none";
      printPop.classList.remove("open");
      return;
    }}
    if (e.key === " ") {{
      const wbBox = document.getElementById(state.activeNode)?.querySelector(".whiteboard-box");
      if (wbBox) {{ e.preventDefault(); toggleWbPlay(wbBox.dataset.wbId); }}
    }} else if (e.key === "[") {{ state.leftCollapsed = !state.leftCollapsed; saveState(); applyState(); }}
    else if (e.key === "]") {{ state.rightCollapsed = !state.rightCollapsed; saveState(); applyState(); }}
    else if (e.key === "f" || e.key === "F") {{ document.getElementById("btnFocusMode").click(); }}
    else if (e.key === "b" || e.key === "B") {{ popJumpBack(); }}
    else if (e.key === "m" || e.key === "M") {{
      state.modules.recall = !state.modules.recall;
      saveState(); applyState();
      showToast(state.modules.recall ? "🙈 已开启遮罩自测（点击高亮文字核对）" : "👀 已恢复直接显示");
    }} else if (e.key === "ArrowLeft" || e.key === "ArrowRight") {{
      const idx = SEC_META.findIndex(s => s.id === state.activeNode);
      if (idx < 0) return;
      const nextIdx = e.key === "ArrowRight" ? Math.min(SEC_META.length - 1, idx + 1) : Math.max(0, idx - 1);
      if (nextIdx !== idx) jumpToNode(SEC_META[nextIdx].id);
    }}
  }});

  applyState();
}})();
</script>
<script>
{extra_script}
</script>
</body>
</html>
"""


PDF_EXTRA_HEAD = """<style>
  .cloze-pill { border: none; background: transparent; padding: 0; font-weight: 700; }
  .cloze-pill .cloze-mask { display: none !important; }
  .ex-progressive .ex-hint, .ex-progressive .ex-sol { display: block !important; margin-top: 8px; }
  .card-overview { background: #eff6ff; border-left-color: #d97706; }
  .eq-ref { color: #6d28d9; text-decoration: none; border-bottom: 1px dashed #7c3aed; font-weight: 600; }
  .pdf-toc-grid { display: flex; flex-wrap: wrap; gap: 6px 8px; margin-top: 6px; font-size: 12.5px; }
  .pdf-toc-grid a {
    color: #1d4ed8; text-decoration: none; background: #eff6ff; border: 1px solid #bfdbfe;
    padding: 2px 9px; border-radius: 6px; font-weight: 600;
  }
  .pdf-toc-grid a.eq-pill { color: #6d28d9; background: #f5f3ff; border-color: #ddd6fe; }
  .attn-pill, .src-tag { font-size: 11px; padding: 1px 7px; border-radius: 999px; font-weight: 600; margin-left: 4px; vertical-align: middle; }
  .attn-high { background: #fee2e2; color: #b91c1c; }
  .attn-mid { background: #fef3c7; color: #b45309; }
  .attn-low { background: #f3f4f6; color: #4b5563; }
  .src-tag { background: #f5f3ff; color: #6d28d9; }
  .est-badge { font-size: 11px; color: #4b5563; background: #f3f4f6; padding: 1px 7px; border-radius: 999px; margin-left: 4px; }
  .bridge-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  .bridge-grid ul { margin: 4px 0 0; padding-left: 18px; font-size: 13px; }
  .pdf-back-toc {
    float: right; font-size: 11px; font-weight: 600; color: #2563eb; text-decoration: none;
    background: #eff6ff; border: 1px solid #bfdbfe; padding: 1px 8px; border-radius: 999px;
  }
  .pdf-eq-strip {
    background: #fffbeb; border: 1px solid #fde68a; border-left: 3.5px solid #d97706;
    border-radius: 8px; padding: 8px 12px; margin: 8px 0 12px; font-size: 12.5px;
    break-inside: avoid; page-break-inside: avoid;
  }
  .pdf-eq-strip-title { font-weight: 700; color: #b45309; margin-bottom: 4px; font-size: 12px; }
  .pdf-eq-strip-item { margin: 3px 0; line-height: 1.55; }
  .pdf-eq-strip-item a { color: #6d28d9; font-weight: 700; text-decoration: none; border-bottom: 1px dashed #7c3aed; }
  .pdf-notes-item { border-bottom: 1px dashed #e2e8f0; padding: 6px 0; font-size: 12.5px; }
  .pdf-notes-item:last-child { border-bottom: none; }
</style>"""


def _strip_interactive_controls(body_html: str) -> str:
    """Clean interactive-only buttons/toolbars and cloze masks for clean static PDF printing."""
    cleaned = re.sub(r'<div><button type="button" class="cp-toggle">.*?</button></div>', "", body_html, flags=re.DOTALL)
    cleaned = re.sub(r'<div class="ex-toolbar[^"]*">.*?</div>', "", cleaned, flags=re.DOTALL)
    cleaned = re.sub(r'<div class="ex-step-bar">.*?</div>', "", cleaned, flags=re.DOTALL)
    cleaned = re.sub(r'<span class="cloze-mask">.*?</span>', "", cleaned, flags=re.DOTALL)
    return cleaned


def render_pdf_toc(active_secs: list[dict], formulas: list[dict], *, include_eq_pills: bool) -> str:
    sec_links = "".join(
        f'<a href="#{html.escape(s["id"])}">{html.escape(s.get("code", ""))} {html.escape(s.get("short", s.get("title", "")))}</a>'
        for s in active_secs
    )
    eq_links = ""
    if include_eq_pills and formulas:
        eq_pills = "".join(
            f'<a class="eq-pill" href="#{html.escape(f["id"])}">📐 {html.escape(f.get("label", "").split("·")[0].strip())}</a>'
            for f in formulas
        )
        eq_links = (
            '<div style="font-size:12px;color:#4b5563;margin-top:8px;">'
            '<strong>公式页内直达索引</strong>（每节开头已自带“免翻页随手公式小抄”，点公式号可直达原推导；'
            '每节右上角均有 <strong>↑ 回目录</strong>，也可按阅读器原生返回键：Mac 预览 <code>Cmd+[</code> ｜ Win/Adobe <code>Alt+←</code> ｜ GoodNotes 左上角返回）：'
            f'</div><div class="pdf-toc-grid">{eq_pills}</div>'
        )
    return (
        '<div class="card card-origin" id="pdf-toc">'
        '<div class="card-title">📑 本份 PDF 目录与公式页内跳转索引（点击直达）</div>'
        f'<div class="pdf-toc-grid">{sec_links}</div>'
        f"{eq_links}"
        "</div>"
    )


def _resolve_pdf_sec_mode(sec: dict, pdf_preset: str) -> str:
    default_mode = sec.get("default_mode", "full")
    grades = {g.upper() for g in (sec.get("grades") or [])}
    sid = sec.get("id", "")
    if pdf_preset == "L1":
        return default_mode
    if pdf_preset == "L2":
        if "C" in grades and default_mode == "skip":
            return "skip"
        if "B" in grades and "S" not in grades:
            return "overview"
        return "full"
    # L3 Exam Sprint Thin PDF: crisp high-yield overview + exercises + cheatsheet, zero derivation bloat!
    if sid in ("sec-exercises", "sec-cheatsheet"):
        return "full"
    if "S" in grades or "A" in grades:
        return "overview"
    return "skip"


def _render_pdf_eq_strip(
    body_html: str,
    formulas_by_id: dict[str, dict],
    own_sec_id: str,
    *,
    include_self: bool = False,
) -> str:
    """Auto-collect formulas referenced inside a section so PDF readers don't have to flip pages."""
    refs = []
    seen: set[str] = set()
    for eq_id in re.findall(r'data-eq="([^"]+)"', body_html):
        if eq_id in seen or eq_id not in formulas_by_id:
            continue
        f = formulas_by_id[eq_id]
        if not include_self and f.get("sec_id") == own_sec_id:
            continue
        seen.add(eq_id)
        refs.append(f)
    if not refs:
        return ""
    items = []
    for f in refs[:6]:
        fid = html.escape(f["id"])
        lbl = html.escape(f.get("label", fid).split("·")[0].strip())
        math_html = render_offline_math(f.get("formula_math", ""))
        meaning = render_offline_math(f.get("meaning", ""))
        items.append(f'<div class="pdf-eq-strip-item"><a href="#{fid}">{lbl}</a>：{math_html} <span style="color:#6b7280;">（{meaning}）</span></div>')
    return (
        '<div class="pdf-eq-strip">'
        '<div class="pdf-eq-strip-title">📌 本节用到公式随手小抄（免翻页直接看，点公式号可直达原推导）</div>'
        + "".join(items)
        + "</div>"
    )


def build_print_pdf_html(spec: dict, pdf_preset: str = "L1", save_data: dict | None = None) -> str:
    """Build a clean static A4 print-ready HTML from the SAME JSON spec (Single Source of Truth!)."""
    title = f"{spec.get('course', '')} · {spec.get('title', '')}".strip(" ·")
    if save_data is not None:
        preset_label = "🎯 个人薄弱点急救 PDF（基于学习存档自动筛出）"
    else:
        preset_label = {"L1": "L1 零基础保姆全解版", "L2": "L2 均衡提分精讲版", "L3": "L3 考前极速突击精简版"}.get(pdf_preset, pdf_preset)
    subtitle = f"{preset_label} ｜ 每节内置免翻页公式小抄 + 点击右上角 ↑ 回目录"
    formulas = spec.get("formulas", [])
    formulas_by_id = {f["id"]: f for f in formulas if f.get("id")}
    sections = spec.get("sections", [])

    weak_sec_ids: set[str] | None = None
    if save_data is not None:
        colors = save_data.get("colors") or {}
        weak_sec_ids = {sid for sid, c in colors.items() if c in ("red", "amber")}
        for item in (save_data.get("srs") or {}).values():
            if isinstance(item, dict) and item.get("sec_id"):
                weak_sec_ids.add(item["sec_id"])
        if not weak_sec_ids:
            weak_sec_ids = {s["id"] for s in sections if "S" in {g.upper() for g in (s.get("grades") or [])}}

    # Map every formula to its home section so we can ensure native PDF id anchors exist even in overview/L3 mode
    sec_to_all_eqs: dict[str, list[str]] = {}
    for f in formulas:
        sid = f.get("sec_id")
        if sid and f.get("id"):
            sec_to_all_eqs.setdefault(sid, []).append(f["id"])

    active_secs: list[dict] = []
    sec_blocks: list[str] = []
    present_anchor_ids: set[str] = set()
    referenced_eq_ids: set[str] = set()

    for sec in sections:
        if weak_sec_ids is not None:
            if sec["id"] not in weak_sec_ids:
                continue
            mode = "full"
        else:
            mode = _resolve_pdf_sec_mode(sec, pdf_preset)
            if mode == "skip":
                continue
        active_secs.append(sec)
        sid = html.escape(sec["id"])
        code = html.escape(sec.get("code", ""))
        stitle = html.escape(sec.get("title", ""))
        meta_chips = render_attention_and_sources(sec)
        raw = sec.get("full_html" if mode == "full" else "overview_html", "")
        body = render_offline_math(_strip_interactive_controls(raw))
        eq_strip = _render_pdf_eq_strip(body, formulas_by_id, sec["id"], include_self=(sec["id"] == "sec-exercises" or mode == "overview"))

        # Ensure native HTML id anchors exist once per formula belonging to this section
        anchor_ids = sec_to_all_eqs.get(sec["id"], []) if mode == "overview" else (sec.get("eq_anchors") or [])
        anchors_html = "".join(f'<span id="{html.escape(aid)}"></span>' for aid in anchor_ids if f'id="{aid}"' not in body)
        for aid in anchor_ids:
            present_anchor_ids.add(aid)
        for existing_id in re.findall(r'(?<![A-Za-z0-9_-])id="([^"]+)"', body):
            present_anchor_ids.add(existing_id)
        for ref_id in re.findall(r'data-eq="([^"]+)"', body):
            referenced_eq_ids.add(ref_id)

        sec_blocks.append(
            f'<div class="topic-block" id="{sid}">{anchors_html}'
            f'<h2><a class="pdf-back-toc" href="#pdf-toc">↑ 回目录</a>{code} {stitle} {render_grades(sec.get("grades", []))} {meta_chips}</h2>'
            f"{eq_strip}{body}</div>"
        )

    chain_block = f'<div class="card card-chain"><div class="card-title">🧭 整章逻辑演化链</div>{render_offline_math(spec.get("chain_html", ""))}</div>'
    triggers_block = render_triggers_table(spec.get("triggers", []))
    for extra_chunk in (chain_block, triggers_block):
        for ref_id in re.findall(r'(?:data-eq="|href="#)([^"]+)"', extra_chunk):
            if ref_id in formulas_by_id:
                referenced_eq_ids.add(ref_id)

    # In weak-only rescue PDFs, provide a compact anchor card for any formula whose home section was filtered out
    missing_eqs = [formulas_by_id[eid] for eid in sorted(referenced_eq_ids) if eid not in present_anchor_ids and eid in formulas_by_id]
    rescue_eq_card = ""
    if missing_eqs:
        rows = "".join(
            f'<div class="pdf-eq-strip-item" id="{html.escape(f["id"])}"><strong>{html.escape(f.get("label", f["id"]))}</strong>：'
            f'{render_offline_math(f.get("formula_math", ""))} — {render_offline_math(f.get("meaning", ""))}'
            f'{" ｜ ⚠️ " + render_offline_math(f.get("pitfall", "")) if f.get("pitfall") else ""}</div>'
            for f in missing_eqs
        )
        rescue_eq_card = f'<div class="card card-formula"><div class="card-title"><a class="pdf-back-toc" href="#pdf-toc">↑ 回目录</a>📌 关联前置公式速查（免回翻课本）</div>{rows}</div>'
        for f in missing_eqs:
            present_anchor_ids.add(f["id"])

    toc_formulas = [f for f in formulas if f.get("id") in present_anchor_ids]
    notes_card = ""
    if save_data and (save_data.get("notes") or []):
        n_rows = "".join(
            f'<div class="pdf-notes-item"><strong>[{html.escape(str(n.get("sec", "")))}]</strong> '
            f'<span style="color:#6b7280;">“{html.escape(str(n.get("quote", "")))}”</span> → {html.escape(str(n.get("body", "")))}</div>'
            for n in save_data["notes"]
        )
        notes_card = f'<div class="card card-origin"><div class="card-title"><a class="pdf-back-toc" href="#pdf-toc">↑ 回目录</a>📝 我的划词笔记汇总（共 {len(save_data["notes"])} 条）</div>{n_rows}</div>'

    parts = [
        render_pdf_toc(active_secs, toc_formulas, include_eq_pills=True),
        chain_block,
        render_source_reconcile(spec),
        triggers_block,
    ]
    if pdf_preset != "L3" and save_data is None:
        parts.append(render_symbol_table(spec.get("symbols", [])))
    if rescue_eq_card:
        parts.append(rescue_eq_card)
    parts.extend(sec_blocks)
    if notes_card:
        parts.append(notes_card)
    parts.append(render_chapter_links(spec.get("chapter_links") or {}))

    return PDF_HTML_TEMPLATE.format(
        title=html.escape(title),
        subtitle=html.escape(subtitle),
        extra_head=PDF_EXTRA_HEAD,
        body="\n".join(p for p in parts if p),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Compile an ai-tutor JSON spec into a single-file Visual Interactive Textbook HTML app (and optional A4 PDF).")
    parser.add_argument("--spec", required=True, help="Path to chapter JSON specification.")
    parser.add_argument("--output", default=None, help="Output .html path.")
    parser.add_argument("--export-pdf", default=None, help="Optional: also render a static A4 PDF from the same JSON spec (Single Source of Truth!).")
    parser.add_argument("--pdf-preset", choices=["L1", "L2", "L3"], default="L1", help="Preset thickness for --export-pdf: L1 full, L2 balanced, L3 exam sprint.")
    parser.add_argument("--from-save", default=None, help="Optional: path to exported student archive .json to generate a silent Weak-Only Rescue A4 PDF.")
    parser.add_argument("--no-qa", action="store_true", help="Skip automatic post-compile QA inspection.")
    args = parser.parse_args()

    spec_path = Path(args.spec).expanduser().resolve()
    if not spec_path.is_file():
        print(f"[ERROR] Spec JSON not found: {spec_path}", file=sys.stderr)
        return 1

    save_data = None
    if args.from_save:
        save_path = Path(args.from_save).expanduser().resolve()
        if not save_path.is_file():
            print(f"[ERROR] Save archive JSON not found: {save_path}", file=sys.stderr)
            return 1
        save_data = json.loads(save_path.read_text(encoding="utf-8"))

    from qa_check_handout import run_auto_qa  # noqa: E402

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    if args.output:
        out_html = build_html(spec)
        out_path = Path(args.output).expanduser().resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(out_html, encoding="utf-8")
        print(f"Saved Visual Interactive Textbook: {out_path} ({out_path.stat().st_size} bytes)")
        if not args.no_qa and not run_auto_qa(out_path):
            return 1

    if args.export_pdf:
        pdf_path = Path(args.export_pdf).expanduser().resolve()
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_html = pdf_path.with_suffix(".print.html")
        tmp_html.write_text(build_print_pdf_html(spec, pdf_preset=args.pdf_preset, save_data=save_data), encoding="utf-8")
        pdf_ok = render_pdf(tmp_html, pdf_path, wait_js=False)
        mode_tag = "WEAK-RESCUE" if save_data is not None else args.pdf_preset
        if pdf_ok:
            print(f"Saved Single-Source A4 PDF ({mode_tag}): {pdf_path} ({pdf_path.stat().st_size} bytes)")
        else:
            print(f"[INFO] Static print HTML saved at {tmp_html}; open and Cmd/Ctrl+P -> Save as PDF.")
        if not args.no_qa and not run_auto_qa(tmp_html, pdf_path=(pdf_path if pdf_ok else None), no_glossary=(args.pdf_preset == "L3" or save_data is not None)):
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
