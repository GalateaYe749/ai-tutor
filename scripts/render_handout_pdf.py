#!/usr/bin/env python3
"""Render an ai-tutor study handout (HTML body or Markdown) into a print-ready PDF & portable HTML.

Key upgrades (v3.1.1):
- Built-in ZERO-NETWORK LaTeX-to-HTML math renderer (default): converts `$...$` and `$$...$$`
  into crisp textbook HTML typography (fractions, super/subscripts, Greek, trig/log/lim functions,
  phasor dots & angles, vectors, integrals, HTML-safe `<`/`>` escaping) with zero CDN failure!
- Optional `--katex-cdn` mode for online environments with complex matrices/multi-line alignments.
- Zero-dependency Markdown converter supporting headings, tables, blockquotes, ordered/unordered lists,
  code blocks, highlighter `==...==`, and inline images.
- Mayer Multimedia Learning + Bestselling Study Guide CSS (`.figure-row`, `<mark class="hl">`,
  `.sticky-note`, `.checkpoint-box`, `.badge`).
"""

from __future__ import annotations

import argparse
import base64
import html
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

KATEX_HEAD = """
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css" />
  <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>
  <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"
    onload="renderMathInElement(document.body, {delimiters: [{left: '$$', right: '$$', display: true}, {left: '$', right: '$', display: false}, {left: '\\\\[', right: '\\\\]', display: true}, {left: '\\\\(', right: '\\\\)', display: false}]});"></script>
"""

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title}</title>
  {extra_head}
  <style>
    @page {{
      size: A4;
      margin: 15mm 14mm 17mm 14mm;
    }}
    :root {{
      --text: #1f2937;
      --muted: #4b5563;
      --border: #e5e7eb;
      --bg-page: #ffffff;
      --blue-bg: #eff6ff;
      --blue-bd: #2563eb;
      --amber-bg: #fffbeb;
      --amber-bd: #d97706;
      --green-bg: #ecfdf5;
      --green-bd: #059669;
      --red-bg: #fef2f2;
      --red-bd: #dc2626;
      --purple-bg: #f5f3ff;
      --purple-bd: #7c3aed;
      --sticky-bg: #fef9c3;
      --sticky-bd: #eab308;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      font-family: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Noto Sans CJK SC", -apple-system, BlinkMacSystemFont, sans-serif;
      color: var(--text);
      background: var(--bg-page);
      line-height: 1.72;
      font-size: 14.5px;
      max-width: 840px;
      margin: 0 auto;
      padding: 24px 20px 48px;
    }}
    header.doc-header {{
      border-bottom: 2.5px solid #111827;
      padding-bottom: 12px;
      margin-bottom: 20px;
    }}
    header.doc-header h1 {{
      margin: 0 0 6px;
      font-size: 24px;
      line-height: 1.3;
      color: #111827;
    }}
    header.doc-header .subtitle {{
      margin: 0;
      font-size: 13px;
      color: var(--muted);
    }}
    h2 {{
      font-size: 18px;
      color: #111827;
      margin: 24px 0 10px;
      padding: 4px 0 4px 10px;
      border-left: 4px solid #111827;
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px;
      page-break-inside: avoid;
      break-inside: avoid;
      page-break-after: avoid;
      break-after: avoid;
    }}
    h3 {{
      font-size: 15.5px;
      color: #1f2937;
      margin: 14px 0 8px;
      page-break-inside: avoid;
      break-inside: avoid;
      page-break-after: avoid;
      break-after: avoid;
    }}
    p {{ margin: 0 0 9px; }}
    ul, ol {{ margin: 6px 0 11px; padding-left: 22px; }}
    li {{ margin-bottom: 4px; }}
    blockquote {{
      margin: 10px 0;
      padding: 8px 14px;
      border-left: 3.5px solid #9ca3af;
      background: #f9fafb;
      color: #374151;
      border-radius: 0 6px 6px 0;
      break-inside: avoid;
    }}
    mark.hl, mark {{
      background: linear-gradient(180deg, rgba(255,255,255,0) 45%, #fde047 45%);
      color: #111827;
      padding: 0 3px;
      border-radius: 2px;
      font-weight: 600;
    }}
    code {{
      font-family: "SFMono-Regular", Menlo, Consolas, monospace;
      background: #f3f4f6;
      padding: 1px 5px;
      border-radius: 4px;
      font-size: 13px;
    }}
    pre {{
      background: #f9fafb;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 12px 14px;
      overflow-x: auto;
      font-size: 13px;
      line-height: 1.55;
      break-inside: avoid;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      margin: 12px 0 16px;
      font-size: 13.5px;
      break-inside: auto;
    }}
    thead {{ display: table-header-group; }}
    tr {{ break-inside: avoid; page-break-inside: avoid; }}
    th, td {{
      border: 1px solid var(--border);
      padding: 8px 10px;
      text-align: left;
      vertical-align: top;
    }}
    th {{ background: #f3f4f6; font-weight: 700; color: #111827; }}
    /* Built-in Offline Textbook Math Typography */
    .math-inline {{
      font-family: "Times New Roman", "STIXGeneral", "Cambria Math", Georgia, serif;
      font-size: 1.05em;
      padding: 0 2px;
    }}
    .math-display {{
      font-family: "Times New Roman", "STIXGeneral", "Cambria Math", Georgia, serif;
      font-size: 1.15em;
      text-align: center;
      margin: 10px 0;
      padding: 6px 10px;
      background: rgba(255, 255, 255, 0.7);
      border-radius: 6px;
      break-inside: avoid;
    }}
    .math-frac {{
      display: inline-flex;
      flex-direction: column;
      align-items: center;
      vertical-align: middle;
      margin: 0 3px;
      line-height: 1.1;
      font-size: 0.92em;
    }}
    .math-frac .num {{
      border-bottom: 1px solid currentColor;
      padding: 0 3px 1px;
    }}
    .math-frac .den {{
      padding: 1px 3px 0;
    }}
    .math-sqrt {{
      display: inline-flex;
      align-items: baseline;
    }}
    .math-sqrt .rad {{
      border-top: 1px solid currentColor;
      padding: 0 2px;
      margin-left: 1px;
    }}
    .math-dot {{
      position: relative;
      display: inline-block;
    }}
    .math-dot::before {{
      content: "·";
      position: absolute;
      top: -0.58em;
      left: 50%;
      transform: translateX(-50%);
      font-weight: 700;
    }}
    .math-bar {{
      display: inline-block;
      border-top: 1.4px solid currentColor;
      padding-top: 1px;
      margin: 0 1px;
      line-height: 1.05;
      vertical-align: bottom;
    }}
    .math-fn {{
      font-style: normal;
      padding: 0 1px;
    }}
    .math-rm {{
      font-style: normal;
      font-family: "PingFang SC", "Microsoft YaHei", sans-serif;
      font-size: 0.92em;
    }}
    .exam-tags {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin: 10px 0 16px;
    }}
    .badge {{
      display: inline-block;
      font-size: 12px;
      font-weight: 600;
      padding: 2px 8px;
      border-radius: 999px;
      line-height: 1.5;
    }}
    .badge-hot {{ background: #fee2e2; color: #b91c1c; }}
    .badge-warn {{ background: #fef3c7; color: #b45309; }}
    .badge-info {{ background: #dbeafe; color: #1d4ed8; }}
    .badge-b {{ background: #e0f2fe; color: #0369a1; }}
    .badge-c {{ background: #f3f4f6; color: #4b5563; }}
    table.nowrap-first td:first-child, table.nowrap-first th:first-child {{ white-space: nowrap; }}
    .topic-block {{
      margin-bottom: 24px;
      padding-bottom: 14px;
      border-bottom: 1.5px dashed #d1d5db;
    }}
    .card {{
      border-radius: 8px;
      padding: 11px 15px;
      margin: 11px 0;
      border-left: 4px solid #6b7280;
      background: #f9fafb;
      break-inside: avoid;
    }}
    .card-title {{
      font-weight: 700;
      font-size: 14px;
      margin-bottom: 5px;
    }}
    .card-chain {{ background: var(--purple-bg); border-left-color: var(--purple-bd); }}
    .card-origin {{ background: var(--blue-bg); border-left-color: var(--blue-bd); }}
    .card-formula {{ background: var(--amber-bg); border-left-color: var(--amber-bd); }}
    .card-example {{ background: var(--green-bg); border-left-color: var(--green-bd); }}
    .card-pitfall {{ background: var(--red-bg); border-left-color: var(--red-bd); }}
    .sticky-note {{
      background: var(--sticky-bg);
      border: 1.5px dashed var(--sticky-bd);
      border-radius: 8px;
      padding: 10px 14px;
      margin: 12px 0;
      font-size: 13.5px;
      color: #422006;
      break-inside: avoid;
    }}
    .sticky-note .sticky-title {{
      font-weight: 700;
      margin-bottom: 4px;
    }}
    .checkpoint-box {{
      background: #f8fafc;
      border: 1.5px solid #cbd5e1;
      border-radius: 8px;
      padding: 10px 14px;
      margin: 12px 0;
      font-size: 13.5px;
      break-inside: avoid;
    }}
    .checkpoint-box .cp-answer {{
      margin-top: 6px;
      font-size: 12px;
      color: #9ca3af;
    }}
    .figure-row {{
      display: grid;
      grid-template-columns: 1.15fr 1fr;
      gap: 14px;
      align-items: start;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 12px;
      margin: 13px 0;
      background: #ffffff;
      break-inside: avoid;
    }}
    .figure-row img {{
      width: 100%;
      height: auto;
      border-radius: 6px;
      border: 1px solid var(--border);
      display: block;
    }}
    .figure-caption {{
      font-size: 12.5px;
      color: var(--muted);
      margin-top: 6px;
      text-align: center;
    }}
    .figure-cues {{
      background: #f9fafb;
      border-radius: 6px;
      padding: 10px 12px;
      font-size: 13.5px;
    }}
    img.inline-figure {{
      max-width: 100%;
      height: auto;
      border: 1px solid var(--border);
      border-radius: 6px;
      margin: 10px 0;
      display: block;
    }}
    @media print {{
      body {{ max-width: none; padding: 0; font-size: 13px; }}
      .no-print {{ display: none; }}
    }}
  </style>
</head>
<body>
  <header class="doc-header">
    <h1>{title}</h1>
    <p class="subtitle">{subtitle}</p>
  </header>
  <main>
{body}
  </main>
</body>
</html>
"""

LATEX_SYMBOLS = {
    r"\alpha": "α", r"\beta": "β", r"\gamma": "γ", r"\delta": "δ", r"\epsilon": "ε",
    r"\varepsilon": "ε", r"\zeta": "ζ", r"\eta": "η", r"\theta": "θ", r"\lambda": "λ",
    r"\mu": "μ", r"\nu": "ν", r"\xi": "ξ", r"\pi": "π", r"\rho": "ρ", r"\sigma": "σ",
    r"\tau": "τ", r"\phi": "φ", r"\varphi": "φ", r"\psi": "ψ", r"\omega": "ω",
    r"\Gamma": "Γ", r"\Delta": "Δ", r"\Theta": "Θ", r"\Lambda": "Λ", r"\Pi": "Π",
    r"\Sigma": "Σ", r"\Phi": "Φ", r"\Psi": "Ψ", r"\Omega": "Ω",
    r"\infty": "∞", r"\partial": "∂", r"\nabla": "∇", r"\int": "∫", r"\sum": "∑",
    r"\prod": "∏", r"\pm": "±", r"\mp": "∓", r"\times": "×", r"\div": "÷",
    r"\cdot": "·", r"\neq": "≠", r"\ne": "≠", r"\leq": "≤", r"\le": "≤",
    r"\geq": "≥", r"\ge": "≥", r"\approx": "≈", r"\equiv": "≡", r"\propto": "∝",
    r"\angle": "∠", r"\degree": "°", r"\circ": "°", r"\to": "→", r"\rightarrow": "→",
    r"\leftarrow": "←", r"\uparrow": "↑", r"\downarrow": "↓", r"\perp": "⊥", r"\parallel": "∥",
    r"\therefore": "∴", r"\because": "∵",
    r"\oplus": "⊕", r"\odot": "⊙", r"\otimes": "⊗", r"\wedge": "∧", r"\vee": "∨",
    r"\neg": "¬", r"\lnot": "¬", r"\leftrightarrow": "↔", r"\emptyset": "∅",
    r"\varnothing": "∅", r"\triangle": "△", r"\square": "□", r"\prime": "′",
    r"\hbar": "ħ", r"\ell": "ℓ", r"\ldots": "…", r"\mid": "|",

    r"\Rightarrow": "⇒", r"\implies": "⇒", r"\Leftrightarrow": "⇔", r"\iff": "⇔",
    r"\gg": "≫", r"\ll": "≪", r"\sim": "~", r"\simeq": "≃", r"\in": "∈",
    r"\notin": "∉", r"\subset": "⊂", r"\cup": "∪", r"\cap": "∩", r"\forall": "∀",
    r"\exists": "∃", r"\cdots": "⋯", r"\dots": "…", r"\qquad": "    ", r"\quad": "  ", r"\,": " ", r"\%": "%",
}

LATEX_FUNCTIONS = (
    "arcsin", "arccos", "arctan", "sinh", "cosh", "tanh",
    "sin", "cos", "tan", "cot", "sec", "csc",
    "ln", "log", "lg", "exp", "lim", "max", "min", "sup", "inf", "det", "arg", "deg", "mod",
)


def _extract_braced(s: str, idx: int) -> tuple[str, int] | None:
    if idx >= len(s) or s[idx] != "{":
        return None
    depth = 0
    start = idx + 1
    for i in range(idx, len(s)):
        if s[i] == "{":
            depth += 1
        elif s[i] == "}":
            depth -= 1
            if depth == 0:
                return s[start:i], i + 1
    return None


def _latex_expr_to_html(expr: str, _escaped: bool = False) -> str:
    """Convert common undergraduate STEM LaTeX expressions to HTML-safe offline typography."""
    s = expr.strip()
    if not _escaped:
        # Idempotent HTML escape so both `<` and `&lt;` render cleanly as `<`
        s = html.escape(html.unescape(s), quote=False)

    # Replace \text{...} / \mathrm{...} / \operatorname{...}
    for cmd in (r"\text", r"\mathrm", r"\operatorname"):
        while cmd + "{" in s:
            pos = s.find(cmd + "{")
            parsed = _extract_braced(s, pos + len(cmd))
            if not parsed:
                break
            inner, end = parsed
            s = s[:pos] + f'<span class="math-rm">{inner}</span>' + s[end:]

    # Replace \frac{num}{den} recursively
    while r"\frac{" in s:
        pos = s.find(r"\frac{")
        p1 = _extract_braced(s, pos + len(r"\frac"))
        if not p1:
            break
        num_s, next_i = p1
        p2 = _extract_braced(s, next_i)
        if not p2:
            break
        den_s, end = p2
        frac_html = (
            f'<span class="math-frac">'
            f'<span class="num">{_latex_expr_to_html(num_s, _escaped=True)}</span>'
            f'<span class="den">{_latex_expr_to_html(den_s, _escaped=True)}</span>'
            f"</span>"
        )
        s = s[:pos] + frac_html + s[end:]

    # Replace \sqrt{...}
    while r"\sqrt{" in s:
        pos = s.find(r"\sqrt{")
        parsed = _extract_braced(s, pos + len(r"\sqrt"))
        if not parsed:
            break
        inner, end = parsed
        s = s[:pos] + f'<span class="math-sqrt">√<span class="rad">{_latex_expr_to_html(inner, _escaped=True)}</span></span>' + s[end:]

    # Replace \dot{X} (electrical phasor!), \bar{X}, \overline{X}, \vec{X}
    for cmd, cls in ((r"\dot", "math-dot"), (r"\bar", "math-bar"), (r"\overline", "math-bar")):
        while cmd + "{" in s:
            pos = s.find(cmd + "{")
            parsed = _extract_braced(s, pos + len(cmd))
            if not parsed:
                break
            inner, end = parsed
            s = s[:pos] + f'<span class="{cls}">{_latex_expr_to_html(inner, _escaped=True)}</span>' + s[end:]
    while r"\vec{" in s:
        pos = s.find(r"\vec{")
        parsed = _extract_braced(s, pos + len(r"\vec"))
        if not parsed:
            break
        inner, end = parsed
        s = s[:pos] + f"<strong>{_latex_expr_to_html(inner, _escaped=True)}</strong>" + s[end:]

    # Strip \left and \right
    s = re.sub(r"\\(?:left|right)\b", "", s)

    # Replace standard LaTeX named functions (\sin, \cos, \lim, \ln, ...)
    for fn in LATEX_FUNCTIONS:
        s = re.sub(r"\\" + fn + r"(?![A-Za-z])", f'<span class="math-fn">{fn}</span>', s)

    # Replace known LaTeX symbols (longest first)
    for cmd in sorted(LATEX_SYMBOLS, key=len, reverse=True):
        s = re.sub(re.escape(cmd) + r"(?![A-Za-z])", LATEX_SYMBOLS[cmd], s)

    # Superscripts & subscripts: ^{...}, _{...}, ^x, _x
    while "^{" in s:
        pos = s.find("^{")
        parsed = _extract_braced(s, pos + 1)
        if not parsed:
            break
        inner, end = parsed
        s = s[:pos] + f"<sup>{_latex_expr_to_html(inner, _escaped=True)}</sup>" + s[end:]
    while "_{" in s:
        pos = s.find("_{")
        parsed = _extract_braced(s, pos + 1)
        if not parsed:
            break
        inner, end = parsed
        s = s[:pos] + f"<sub>{_latex_expr_to_html(inner, _escaped=True)}</sub>" + s[end:]

    s = re.sub(r"\^([A-Za-z0-9α-ω°+-])", r"<sup>\1</sup>", s)
    s = re.sub(r"_([A-Za-z0-9α-ω])", r"<sub>\1</sub>", s)

    s = re.sub(r"\\[;:! ]", " ", s)
    return s


def render_offline_math(html_text: str) -> str:
    r"""Replace $$...$$, \[...\], $...$, \(...\) outside <code>/<pre> with clean offline HTML math."""
    protected: list[str] = []

    def _stash(match: re.Match[str]) -> str:
        protected.append(match.group(0))
        return f"@@CODE_STASH_{len(protected) - 1}@@"

    text = re.sub(r"<(pre|code)\b[^>]*>.*?</\1>", _stash, html_text, flags=re.IGNORECASE | re.DOTALL)

    text = re.sub(
        r"\$\$(.+?)\$\$",
        lambda m: f'<div class="math-display">{_latex_expr_to_html(m.group(1))}</div>',
        text,
        flags=re.DOTALL,
    )
    text = re.sub(
        r"\\\[(.+?)\\\]",
        lambda m: f'<div class="math-display">{_latex_expr_to_html(m.group(1))}</div>',
        text,
        flags=re.DOTALL,
    )

    text = re.sub(
        r"(?<!\\)\$(?!\s)([^$\n]+?)(?<!\s)(?<!\\)\$",
        lambda m: f'<span class="math-inline">{_latex_expr_to_html(m.group(1))}</span>',
        text,
    )
    text = re.sub(
        r"\\\((.+?)\\\)",
        lambda m: f'<span class="math-inline">{_latex_expr_to_html(m.group(1))}</span>',
        text,
    )
    text = text.replace(r"\$", "$")

    for idx, block in enumerate(protected):
        text = text.replace(f"@@CODE_STASH_{idx}@@", block)
    return text


def basic_markdown_to_html(md_text: str) -> str:
    """Zero-dependency Markdown converter supporting tables, lists, blockquotes, code, highlights & images."""
    try:
        import markdown  # type: ignore

        md_pre = re.sub(r"==([^=]+)==", r'<mark class="hl">\1</mark>', md_text)
        return markdown.markdown(md_pre, extensions=["tables", "fenced_code"])
    except ImportError:
        pass

    lines = md_text.splitlines()
    out: list[str] = []
    in_code = False
    list_mode: str | None = None
    i = 0

    def flush_list() -> None:
        nonlocal list_mode
        if list_mode:
            out.append(f"</{list_mode}>")
            list_mode = None

    def inline_fmt(text: str) -> str:
        # Preserve LaTeX math spans verbatim before HTML-escaping prose
        math_stashes: list[str] = []

        def stash_math(m: re.Match[str]) -> str:
            math_stashes.append(m.group(0))
            return f"@@MATH_{len(math_stashes) - 1}@@"

        text = re.sub(r"\$\$.+?\$\$", stash_math, text)
        text = re.sub(r"(?<!\\)\$(?!\s)[^$\n]+?(?<!\s)(?<!\\)\$", stash_math, text)
        text = html.escape(text)
        text = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", r'<img class="inline-figure" src="\2" alt="\1" />', text)
        text = re.sub(r"==([^=]+)==", r'<mark class="hl">\1</mark>', text)
        text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
        text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
        for idx, m_str in enumerate(math_stashes):
            text = text.replace(f"@@MATH_{idx}@@", m_str)
        return text

    def split_table_row(row: str) -> list[str]:
        row = row.strip().strip("|")
        return [cell.strip() for cell in row.split("|")]

    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()

        if stripped.startswith("```"):
            flush_list()
            if not in_code:
                out.append("<pre><code>")
                in_code = True
            else:
                out.append("</code></pre>")
                in_code = False
            i += 1
            continue
        if in_code:
            out.append(html.escape(raw))
            i += 1
            continue

        if not stripped:
            flush_list()
            i += 1
            continue

        # Markdown pipe table detection
        if "|" in stripped and i + 1 < len(lines) and re.match(r"^\|?[\s:-]+\|[\s|:-]+$", lines[i + 1].strip()):
            flush_list()
            headers = split_table_row(stripped)
            out.append("<table><thead><tr>" + "".join(f"<th>{inline_fmt(h)}</th>" for h in headers) + "</tr></thead><tbody>")
            i += 2
            while i < len(lines) and "|" in lines[i].strip() and lines[i].strip():
                cells = split_table_row(lines[i])
                out.append("<tr>" + "".join(f"<td>{inline_fmt(c)}</td>" for c in cells) + "</tr>")
                i += 1
            out.append("</tbody></table>")
            continue

        if stripped.startswith("### "):
            flush_list()
            out.append(f"<h3>{inline_fmt(stripped[4:])}</h3>")
        elif stripped.startswith("## "):
            flush_list()
            out.append(f"<h2>{inline_fmt(stripped[3:])}</h2>")
        elif stripped.startswith("# "):
            flush_list()
            out.append(f"<h1>{inline_fmt(stripped[2:])}</h1>")
        elif stripped.startswith("> "):
            flush_list()
            out.append(f"<blockquote>{inline_fmt(stripped[2:])}</blockquote>")
        elif stripped.startswith(("- ", "* ")):
            if list_mode != "ul":
                flush_list()
                out.append("<ul>")
                list_mode = "ul"
            out.append(f"<li>{inline_fmt(stripped[2:])}</li>")
        elif re.match(r"^\d+\.\s+", stripped):
            if list_mode != "ol":
                flush_list()
                out.append("<ol>")
                list_mode = "ol"
            out.append(f"<li>{inline_fmt(re.sub(r'^\\d+\\.\\s+', '', stripped))}</li>")
        else:
            flush_list()
            out.append(f"<p>{inline_fmt(stripped)}</p>")
        i += 1

    flush_list()
    if in_code:
        out.append("</code></pre>")
    return "\n".join(out)


def embed_local_images(html_text: str, base_dir: Path) -> str:
    pattern = re.compile(r'(<img\b[^>]*?\bsrc=["\'])([^"\']+)(["\'])', re.IGNORECASE)

    def repl(match: re.Match[str]) -> str:
        prefix, src, suffix = match.groups()
        if src.startswith(("http://", "https://", "data:")):
            return match.group(0)
        img_path = (base_dir / src).resolve()
        if not img_path.is_file():
            print(f"[WARN] Referenced image not found: {src}", file=sys.stderr)
            return match.group(0)
        mime, _ = mimetypes.guess_type(str(img_path))
        mime = mime or "image/png"
        encoded = base64.b64encode(img_path.read_bytes()).decode("ascii")
        return f"{prefix}data:{mime};base64,{encoded}{suffix}"

    return pattern.sub(repl, html_text)


def find_chromium_binary() -> str | None:
    candidates = [
        "google-chrome",
        "chromium",
        "chromium-browser",
        "microsoft-edge",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        candidates.extend([
            str(Path(local_app) / "Google" / "Chrome" / "Application" / "chrome.exe"),
            str(Path(local_app) / "Microsoft" / "Edge" / "Application" / "msedge.exe"),
        ])
    for c in candidates:
        if Path(c).is_file():
            return c
        found = shutil.which(c)
        if found:
            return found
    return None


def render_pdf(html_path: Path, pdf_path: Path, wait_js: bool) -> bool:
    chrome = find_chromium_binary()
    if chrome:
        cmd = [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--no-pdf-header-footer",
            "--disable-crash-reporter",
            "--disable-breakpad",
            # Headless Chrome aborts with SIGTRAP under macOS App Sandbox /
            # container file policies (crashpad cannot write); the renderer
            # sandbox must be off for PDF export to complete there.
            "--no-sandbox",
        ]
        profile_dir = None
        for factory in (lambda: tempfile.mkdtemp(prefix="ai-tutor-chrome-"),
                        lambda: str(Path(tempfile.gettempdir()) / f"ai-tutor-chrome-{os.getpid()}")):
            try:
                candidate = Path(factory())
                candidate.mkdir(parents=True, exist_ok=True)
                profile_dir = str(candidate)
                break
            except Exception:
                continue
        if profile_dir:
            cmd.append(f"--user-data-dir={profile_dir}")
        if wait_js:
            cmd.append("--virtual-time-budget=5000")
        cmd.extend([f"--print-to-pdf={pdf_path}", html_path.as_uri()])
        try:
            proc = subprocess.run(
                cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True
            )
            if pdf_path.is_file() and pdf_path.stat().st_size > 0:
                return True
            tail = (proc.stderr or "").strip().splitlines()[-1:] if proc.stderr else []
            print(f"[WARN] Chrome printed no PDF: {' '.join(tail)}", file=sys.stderr)
        except Exception as exc:
            detail = ""
            if isinstance(exc, subprocess.CalledProcessError) and exc.stderr:
                detail = str(exc.stderr).strip().splitlines()[-1]
            print(f"[WARN] Headless Chrome failed: {detail or exc}", file=sys.stderr)
        finally:
            if profile_dir:
                shutil.rmtree(profile_dir, ignore_errors=True)

    try:
        from weasyprint import HTML  # type: ignore

        HTML(filename=str(html_path)).write_pdf(str(pdf_path))
        return pdf_path.is_file() and pdf_path.stat().st_size > 0
    except Exception:
        return False


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render an ai-tutor HTML/Markdown study-guide handout into a styled PDF and portable HTML."
    )
    parser.add_argument("--input", required=True, help="Path to input .html fragment or .md file.")
    parser.add_argument("--output", required=True, help="Output .pdf (or .html) path.")
    parser.add_argument("--title", default="AI Tutor 大学精讲教辅讲义", help="Handout title.")
    parser.add_argument(
        "--subtitle",
        default="基于教育心理学与热门教辅排版整理 · 零 AI 腔 · 保留课本核心原图与知识演化逻辑",
        help="Handout subtitle.",
    )
    parser.add_argument(
        "--katex-cdn",
        action="store_true",
        help="Use online KaTeX CDN instead of built-in zero-network offline math renderer.",
    )
    parser.add_argument(
        "--no-embed-images",
        action="store_true",
        help="Do not inline local images as base64 data URIs.",
    )
    parser.add_argument(
        "--no-qa",
        action="store_true",
        help="Skip automatic post-render QA inspection.",
    )
    args = parser.parse_args()

    in_path = Path(args.input).expanduser().resolve()
    if not in_path.is_file():
        print(f"[ERROR] Input file not found: {in_path}", file=sys.stderr)
        return 1

    raw_text = in_path.read_text(encoding="utf-8")
    if in_path.suffix.lower() in {".md", ".markdown"}:
        body_html = basic_markdown_to_html(raw_text)
    else:
        body_html = raw_text

    if not args.katex_cdn:
        body_html = render_offline_math(body_html)

    if not args.no_embed_images:
        body_html = embed_local_images(body_html, in_path.parent)

    full_html = HTML_TEMPLATE.format(
        title=html.escape(args.title),
        subtitle=html.escape(args.subtitle),
        extra_head=KATEX_HEAD if args.katex_cdn else "",
        body=body_html,
    )

    out_path = Path(args.output).expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    from qa_check_handout import run_auto_qa  # noqa: E402

    if out_path.suffix.lower() == ".html":
        out_path.write_text(full_html, encoding="utf-8")
        print(f"Saved portable HTML handout: {out_path}")
        if not args.no_qa and not run_auto_qa(out_path):
            return 1
        return 0

    html_sibling = out_path.with_suffix(".html")
    if html_sibling == in_path:
        html_sibling = out_path.with_name(out_path.stem + "_rendered.html")
    html_sibling.write_text(full_html, encoding="utf-8")
    print(f"Saved portable HTML handout: {html_sibling}")

    if render_pdf(html_sibling, out_path, wait_js=args.katex_cdn):
        print(f"Saved PDF handout: {out_path} ({out_path.stat().st_size} bytes)")
        if not args.no_qa and not run_auto_qa(html_sibling, pdf_path=out_path):
            return 1
        return 0

    print(
        "[INFO] Could not invoke headless Chrome/Edge or WeasyPrint in this environment.\n"
        f"A self-contained HTML handout is ready at: {html_sibling}\n"
        "Open it in any browser and press Cmd/Ctrl + P -> 'Save as PDF' for identical layout."
    )
    if not args.no_qa and not run_auto_qa(html_sibling):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
