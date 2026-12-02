#!/usr/bin/env python3
"""Generate a Course Hub HTML page linking multiple chapter interactive textbooks, L1/L3 PDFs,
live localStorage mastery/SRS stats, and cross-chapter exam dependency bridges."""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_handout_pdf import render_offline_math


def discover_chapters(directory: Path) -> list[dict]:
    chapters: list[dict] = []
    html_files = {p.name: p for p in directory.glob("*.html")}
    pdf_files = list(directory.glob("*.pdf"))

    for spec_path in sorted(directory.glob("*_interactive_data.json")):
        try:
            spec = json.loads(spec_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        title = spec.get("title", spec_path.stem)
        doc_id = spec.get("id", "ai-tutor-interactive")
        course = spec.get("course", "课程")
        sections = spec.get("sections", [])
        sec_ids = [s["id"] for s in sections if "id" in s]
        est_total = sum(int(s.get("est_min", 0) or 0) for s in sections if s.get("default_mode") != "skip")

        # Match sibling HTML & L1/L3 PDFs cleanly across Chinese/Arabic numerals & chapter topic keywords
        import re as _re
        tokens = [t for t in _re.split(r"[\s·:：]+", title) if len(t) >= 2]
        m_num = _re.search(r"ch(\d+)|(\d+)", spec_path.stem)
        ch_num = (m_num.group(1) or m_num.group(2)) if m_num else ""
        if ch_num:
            tokens.append(f"第{ch_num}章")

        def _matches(fname: str) -> bool:
            return any(tok in fname for tok in tokens)

        interactive_html = ""
        for hname in sorted(html_files):
            if "可视化互动课本" in hname and _matches(hname):
                interactive_html = hname
                break

        l1_pdf = ""
        l3_pdf = ""
        other_pdf = ""
        for p in sorted(pdf_files, key=lambda x: ("v3.8" in x.name or "v3.7" in x.name, x.stat().st_mtime), reverse=True):
            if not _matches(p.name):
                continue
            if ("L3" in p.name or "突击" in p.name) and not l3_pdf:
                l3_pdf = p.name
            elif ("L1" in p.name or "保姆全解" in p.name) and not l1_pdf:
                l1_pdf = p.name
            elif not other_pdf:
                other_pdf = p.name

        chapters.append({
            "id": doc_id,
            "course": course,
            "title": title,
            "subtitle": spec.get("subtitle", ""),
            "sec_count": len(sections),
            "sec_ids": sec_ids,
            "est_min": est_total,
            "interactive_html": interactive_html,
            "l1_pdf": l1_pdf or other_pdf,
            "l3_pdf": l3_pdf,
            "chapter_links": spec.get("chapter_links", {}),
            "source_reconcile": spec.get("source_reconcile", {}),
        })
    return chapters


def render_hub_html(chapters: list[dict], course_name: str) -> str:
    cards_html = []
    meta_js = []
    for ch in chapters:
        cid = ch["id"]
        meta_js.append({"id": cid, "title": ch["title"], "sec_ids": ch["sec_ids"]})

        btns = []
        if ch["interactive_html"]:
            btns.append(
                f'<a class="hub-btn hub-btn-primary" href="{html.escape(ch["interactive_html"])}">📖 打开互动课本</a>'
            )
        if ch["l1_pdf"]:
            btns.append(
                f'<a class="hub-btn" href="{html.escape(ch["l1_pdf"])}">📄 L1 全解 PDF</a>'
            )
        if ch["l3_pdf"]:
            btns.append(
                f'<a class="hub-btn hub-btn-sprint" href="{html.escape(ch["l3_pdf"])}">⚡ L3 突击 PDF</a>'
            )

        links = ch.get("chapter_links") or {}
        prev_items = links.get("prev", [])
        next_items = links.get("next", [])
        bridge_parts = []
        if prev_items:
            p_txt = " · ".join(f'{html.escape(x.get("chapter", ""))}（{render_offline_math(html.escape(x.get("topic", "")))}）' for x in prev_items)
            bridge_parts.append(f'<div class="bridge-line">⬅️ <strong>前置依赖</strong>：{p_txt}</div>')
        if next_items:
            n_txt = " · ".join(f'{html.escape(x.get("chapter", ""))}（{render_offline_math(html.escape(x.get("topic", "")))}）' for x in next_items)
            bridge_parts.append(f'<div class="bridge-line">➡️ <strong>后续连考伏笔</strong>：{n_txt}</div>')

        rec = ch.get("source_reconcile") or {}
        rec_lbl = html.escape(rec.get("mode_label", "课本原版精编"))

        cards_html.append(
            f'<article class="ch-card" data-doc-id="{html.escape(cid)}">'
            f'<div class="ch-head">'
            f'<div><span class="ch-badge">{rec_lbl}</span><h2>{html.escape(ch["title"])}</h2></div>'
            f'<div class="ch-stat" id="stat-{html.escape(cid)}">尚未读取本地进度</div>'
            f"</div>"
            f'<p class="ch-meta">共 {ch["sec_count"]} 个模块 ｜ 预计精学约 {ch["est_min"]} 分钟</p>'
            f'<div class="pbar"><div class="pbar-fill" id="bar-{html.escape(cid)}"></div></div>'
            f'<div class="ch-bridges">{"".join(bridge_parts)}</div>'
            f'<div class="ch-actions">{"".join(btns)}</div>'
            f"</article>"
        )

    cards_joined = "\n".join(cards_html) if cards_html else '<p class="empty">当前目录还没有找到章节数据，生成一章互动课本后重跑本脚本即可自动收录！</p>'

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{html.escape(course_name)} · AI Tutor 课程总导航</title>
<style>
  :root {{
    --bg: #f6f8fb; --surface: #fff; --surface-2: #f1f5f9; --border: #e2e8f0;
    --text: #0f172a; --muted: #64748b; --primary: #2563eb; --primary-soft: #eff6ff;
    --amber: #d97706; --amber-soft: #fffbeb; --green: #059669; --purple: #7c3aed;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; font-family: "PingFang SC", "Microsoft YaHei", sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.75; padding: 28px 18px 64px;
  }}
  .wrap {{ max-width: 920px; margin: 0 auto; }}
  .hero {{
    background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
    padding: 22px 26px; margin-bottom: 22px; box-shadow: 0 2px 12px rgba(15,23,42,0.04);
  }}
  .hero h1 {{ margin: 0 0 6px; font-size: 24px; }}
  .hero p {{ margin: 0; color: var(--muted); font-size: 14px; }}
  .summary-strip {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
    gap: 12px; margin-top: 16px;
  }}
  .stat-tile {{
    background: var(--surface-2); border-radius: 10px; padding: 10px 14px;
    border: 1px solid var(--border);
  }}
  .stat-num {{ font-size: 22px; font-weight: 800; color: var(--primary); }}
  .stat-lbl {{ font-size: 12px; color: var(--muted); }}
  .ch-card {{
    background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
    padding: 20px 24px; margin-bottom: 18px; box-shadow: 0 2px 12px rgba(15,23,42,0.04);
  }}
  .ch-head {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 10px; }}
  .ch-head h2 {{ margin: 4px 0 0; font-size: 19px; }}
  .ch-badge {{
    display: inline-block; font-size: 11.5px; font-weight: 700; padding: 2px 9px;
    border-radius: 999px; background: var(--primary-soft); color: var(--primary);
  }}
  .ch-stat {{ font-size: 13px; font-weight: 700; color: var(--green); }}
  .ch-meta {{ margin: 8px 0 10px; font-size: 13.5px; color: var(--muted); }}
  .pbar {{ background: var(--surface-2); height: 7px; border-radius: 999px; overflow: hidden; margin-bottom: 12px; }}
  .pbar-fill {{ height: 100%; width: 0%; background: linear-gradient(90deg, var(--primary), var(--green)); transition: width 0.25s; }}
  .ch-bridges {{ font-size: 13.5px; color: var(--text); background: var(--surface-2); border-radius: 9px; padding: 10px 14px; margin-bottom: 14px; }}
  .bridge-line {{ margin: 3px 0; }}
  .ch-actions {{ display: flex; flex-wrap: wrap; gap: 9px; }}
  .hub-btn {{
    display: inline-block; padding: 7px 14px; border-radius: 8px; border: 1px solid var(--border);
    background: var(--surface); color: var(--text); text-decoration: none; font-size: 13px; font-weight: 600;
  }}
  .hub-btn:hover {{ border-color: var(--primary); color: var(--primary); }}
  .hub-btn-primary {{ background: var(--primary); border-color: var(--primary); color: #fff; }}
  .hub-btn-primary:hover {{ opacity: 0.92; color: #fff; }}
  .hub-btn-sprint {{ background: var(--amber-soft); border-color: var(--amber); color: var(--amber); }}
  .empty {{ color: var(--muted); text-align: center; padding: 36px; background: var(--surface); border-radius: 12px; }}
  .math-inline {{ font-family: "STIX Two Math", "Cambria Math", "Times New Roman", serif; font-style: italic; }}
  .math-fn {{ font-style: normal; }}
</style>
</head>
<body>
  <div class="wrap">
    <header class="hero">
      <h1>🧭 {html.escape(course_name)} · 课程总导航工作台</h1>
      <p>自动聚合各章可视化互动课本、L1 全解 / L3 突击 PDF 与跨章连考关系，并实时读取各章本地掌握进度。</p>
      <div class="summary-strip">
        <div class="stat-tile"><div class="stat-num" id="totalChapters">{len(chapters)}</div><div class="stat-lbl">已收录章节数</div></div>
        <div class="stat-tile"><div class="stat-num" id="avgMastery">0%</div><div class="stat-lbl">课程总体掌握度</div></div>
        <div class="stat-tile"><div class="stat-num" id="totalDueSrs">0</div><div class="stat-lbl">全课程待回炉易忘点</div></div>
      </div>
    </header>
    {cards_joined}
  </div>
<script>
(function() {{
  const CHAPTERS = {json.dumps(meta_js, ensure_ascii=False)};
  let totalMastered = 0, totalActive = 0, dueSrsSum = 0;
  const now = Date.now();
  CHAPTERS.forEach(ch => {{
    let raw = null;
    ["ai_tutor_visual_v38_", "ai_tutor_visual_v37_", "ai_tutor_visual_v36_", "ai_tutor_visual_v35_"].forEach(prefix => {{
      if (!raw) raw = localStorage.getItem(prefix + ch.id);
    }});
    if (!raw && ch.id.startsWith("physics-ch16")) {{
      ["ai_tutor_visual_v38_physics-ch16-v38", "ai_tutor_visual_v37_physics-ch16-v37", "ai_tutor_visual_v36_physics-ch16-v36", "ai_tutor_visual_v35_physics-ch16-v35"].forEach(k => {{
        if (!raw) raw = localStorage.getItem(k);
      }});
    }}
    const statEl = document.getElementById("stat-" + ch.id);
    const barEl = document.getElementById("bar-" + ch.id);
    if (!raw) {{
      if (statEl) statEl.textContent = "等待开启学习";
      totalActive += ch.sec_ids.length;
      return;
    }}
    try {{
      const st = JSON.parse(raw);
      const colors = st.colors || {{}};
      const modes = st.modes || {{}};
      let act = 0, mast = 0;
      ch.sec_ids.forEach(sid => {{
        if (modes[sid] !== "skip") {{
          act++;
          if (colors[sid] === "green") mast++;
        }}
      }});
      const due = Object.values(st.srs || {{}}).filter(x => (x.nextDue || 0) <= now).length;
      dueSrsSum += due;
      totalActive += act;
      totalMastered += mast;
      const pct = act ? Math.round((mast / act) * 100) : 0;
      if (barEl) barEl.style.width = pct + "%";
      if (statEl) statEl.textContent = pct + "% 已掌握" + (due ? (" ｜ 🔁 " + due + " 项待回炉") : "");
    }} catch (e) {{}}
  }});
  const avg = totalActive ? Math.round((totalMastered / totalActive) * 100) : 0;
  document.getElementById("avgMastery").textContent = avg + "%";
  document.getElementById("totalDueSrs").textContent = String(dueSrsSum);
}})();
</script>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Build multi-chapter Course Hub HTML for ai-tutor outputs.")
    parser.add_argument("--dir", required=True, help="Directory containing chapter JSONs, HTMLs, and PDFs.")
    parser.add_argument("--output", required=True, help="Output CourseHub .html path.")
    parser.add_argument("--course", default=None, help="Course title override.")
    parser.add_argument("--no-qa", action="store_true", help="Skip automatic post-render QA inspection.")
    args = parser.parse_args()

    src_dir = Path(args.dir).expanduser().resolve()
    chapters = discover_chapters(src_dir)
    course_name = args.course or (chapters[0]["course"] if chapters else "大学课程")
    out_path = Path(args.output).expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(render_hub_html(chapters, course_name), encoding="utf-8")
    print(f"Saved Course Hub ({len(chapters)} chapters): {out_path} ({out_path.stat().st_size} bytes)")
    if not args.no_qa:
        import sys as _sys
        _sys.path.insert(0, str(Path(__file__).resolve().parent))
        from qa_check_handout import run_auto_qa
        if not run_auto_qa(out_path, no_glossary=True):
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
