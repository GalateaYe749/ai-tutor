#!/usr/bin/env python3
"""Automated Quality Assurance (QA) gate for ai-tutor outputs (Interactive HTML / Static HTML / Markdown / PDF / CourseHub).

Catches blocking defects automatically BEFORE delivering anything to the student:
1. AI-speak & cringe fake-human blacklist scan (including '闭环', '本质上体现了', '底层逻辑').
2. Persona contamination inside formulas (e.g., '喵' or kaomoji inside math spans/LaTeX).
3. Unrendered raw LaTeX leaks & double-escaped HTML entities in rendered HTML.
4. JS syntax check via `node --check` on embedded `<script>` blocks (`[JS-SYNTAX]`).
5. DOM ID integrity (`[BROKEN-DOM-ID]`, `[DUPLICATE-ID]`) & balanced `<div>` structure (`[UNBALANCED-DIV]`).
6. Formula hyperlink anchor checks (`[BROKEN-EQ-ANCHOR]`) & broken local file links (`[BROKEN-LOCAL-LINK]`, `[BROKEN-IMAGE]`).
7. Static PDF/print cleanliness (`[PRINT-LEAK]` — zero leaked cloze prompts or interactive buttons).
8. Output PDF existence, `%PDF-` header, size & page count verification (`[MISSING-PDF]`, `[EMPTY-PDF]`, `[CORRUPT-PDF]`).

Exits 0 on PASS, 1 on FAIL.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import tempfile
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

AI_SPEAK_BLACKLIST = [
    "综上所述",
    "总而言之",
    "值得注意的是",
    "不难发现",
    "由此可见",
    "从某种意义上讲",
    "从本质上来说",
    "本质上体现了",
    "显而易见",
    "毋庸置疑",
    "核心机制在于",
    "有机统一",
    "底层逻辑",
    "维度的跃迁",
    "赋能",
    "抓手",
    "闭环",
    "范式转移",
    "这是一个非常好的问题",
    "你理解得非常深刻",
    "宝子们",
    "家人们谁懂啊",
    "绝绝子",
    "加油鸭",
]

PERSONA_POLLUTION_TOKENS = ["喵", "哼~", "嘿嘿", "呜呜", "owo", "uwu", "QAQ"]
RAW_LATEX_LEAK_RE = re.compile(r"(?:\\[A-Za-z]{2,}\b|\\%)")


def strip_style_and_script(text: str) -> str:
    text = re.sub(r"<style\b[^>]*>.*?</style>", "", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<script\b[^>]*>.*?</script>", "", text, flags=re.IGNORECASE | re.DOTALL)
    return text


def check_handout(
    file_path: Path,
    pdf_path: Path | None,
    is_rendered_html: bool,
    no_glossary: bool = False,
) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    raw = file_path.read_text(encoding="utf-8")
    body = strip_style_and_script(raw)
    lines = body.splitlines()

    is_course_hub = "课程总导航" in raw
    scripts = re.findall(r"<script\b[^>]*>(.*?)</script>", raw, flags=re.IGNORECASE | re.DOTALL)
    is_static_print = is_rendered_html and (not scripts or file_path.name.endswith(".print.html"))

    # 1. AI-speak blacklist scan (outside <style>/<script>)
    for lineno, line in enumerate(lines, start=1):
        for bad in AI_SPEAK_BLACKLIST:
            if bad in line:
                errors.append(f"[AI-SPEAK] Line {lineno}: banned phrase '{bad}' found.")

    # 2. Persona contamination inside formulas
    math_regions = (
        re.findall(r"\$\$(.+?)\$\$", body, flags=re.DOTALL)
        + re.findall(r"(?<!\\)\$(?!\s)([^$\n]+?)(?<!\s)(?<!\\)\$", body)
        + re.findall(r'<span class="math-inline">(.*?)</span>', body, flags=re.DOTALL)
        + re.findall(r'<div class="math-display">(.*?)</div>', body, flags=re.DOTALL)
    )
    for m in math_regions:
        for tok in PERSONA_POLLUTION_TOKENS:
            if tok in m:
                errors.append(f"[FORMULA-POLLUTION] Persona token '{tok}' leaked into formula: {m[:60]}")

    # 3. Unrendered raw LaTeX & double-escape checks
    uses_katex = "katex" in raw.lower()
    if is_rendered_html and not uses_katex:
        no_code = re.sub(r"<(pre|code)\b[^>]*>.*?</\1>", "", body, flags=re.IGNORECASE | re.DOTALL)
        leaks = RAW_LATEX_LEAK_RE.findall(no_code)
        if leaks:
            errors.append(f"[UNRENDERED-LATEX] Found raw LaTeX commands in rendered HTML: {sorted(set(leaks))}")
        stray_dollars = re.findall(r"(?<!\\)\$[^$\n]{1,60}[=\\^_][^$\n]{0,60}\$", no_code)
        if stray_dollars:
            errors.append(f"[UNRENDERED-MATH] Raw $...$ formulas remained in rendered HTML: {stray_dollars[:3]}")
        if "&amp;lt;" in no_code or "&amp;gt;" in no_code:
            errors.append("[DOUBLE-ESCAPE] Double-escaped HTML entities (&amp;lt; / &amp;gt;) detected.")

    # 4. HTML structural, JS syntax, DOM ID, equation anchors, and print-leak checks
    if is_rendered_html:
        opens = len(re.findall(r"<div\b", body, flags=re.IGNORECASE))
        closes = len(re.findall(r"</div>", body, flags=re.IGNORECASE))
        if opens != closes:
            errors.append(f"[UNBALANCED-DIV] <div> count ({opens}) != </div> count ({closes}).")

        static_ids_list = re.findall(r'(?<![A-Za-z0-9_-])id=["\']([^"\']+)["\']', body)
        seen_ids: set[str] = set()
        dup_ids: set[str] = set()
        for sid in static_ids_list:
            if sid in seen_ids:
                dup_ids.add(sid)
            seen_ids.add(sid)
        if dup_ids:
            errors.append(f"[DUPLICATE-ID] Duplicate HTML id attributes found: {sorted(dup_ids)[:5]}")

        # Verify all href="#..." formula / section targets exist in body
        for href_id in re.findall(r'class=["\'][^"\']*eq-ref[^"\']*["\'][^>]*href=["\']#([^"\']+)["\']', body):
            if href_id not in seen_ids:
                errors.append(f"[BROKEN-EQ-ANCHOR] Equation link '#{href_id}' target id missing in HTML.")

        if scripts:
            node_bin = shutil.which("node")
            if node_bin:
                for idx, sc in enumerate(scripts):
                    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
                        tf.write(sc)
                        tname = tf.name
                    try:
                        res = subprocess.run([node_bin, "--check", tname], capture_output=True, text=True, timeout=10)
                    finally:
                        Path(tname).unlink(missing_ok=True)
                    if res.returncode != 0:
                        errors.append(f"[JS-SYNTAX] Script block #{idx} failed node --check: {res.stderr.strip()[:200]}")

            dynamic_ids = set(re.findall(r'(?<![A-Za-z0-9_-])id=["\']([^"\']+)["\']', "\n".join(scripts)))
            all_ids = seen_ids | dynamic_ids
            for sc in scripts:
                for gid in re.findall(r'getElementById\(["\']([^"\']+)["\']\)', sc):
                    if gid not in all_ids:
                        errors.append(f"[BROKEN-DOM-ID] getElementById('{gid}') target missing in HTML.")

        if is_static_print:
            for leak_tok in ('class="cloze-mask"', 'class="cp-toggle"', 'class="ex-step-bar"'):
                if leak_tok in body:
                    errors.append(f"[PRINT-LEAK] Interactive UI marker '{leak_tok}' leaked into static print HTML.")

    # 5. Broken local image & anchor file paths
    base_dir = file_path.parent
    img_srcs = re.findall(r'<img\b[^>]*?\bsrc=["\']([^"\']+)["\']', body, flags=re.IGNORECASE)
    img_srcs += re.findall(r"!\[[^\]]*\]\(([^)]+)\)", body)
    for src in img_srcs:
        if src.startswith(("http://", "https://", "data:")):
            continue
        if not (base_dir / src).resolve().is_file():
            errors.append(f"[BROKEN-IMAGE] Local image file not found: {src}")

    if is_rendered_html:
        for href in re.findall(r'<a\b[^>]*?\bhref=["\']([^"\']+)["\']', body, flags=re.IGNORECASE):
            clean = href.split("#", 1)[0].strip()
            if not clean or clean.startswith(("http://", "https://", "mailto:", "file://", "javascript:")):
                continue
            if not (base_dir / clean).resolve().exists():
                errors.append(f"[BROKEN-LOCAL-LINK] Local link target not found: {clean}")

    # 6. Pedagogical structure checks (skipped on CourseHub index)
    if not is_course_hub:
        paragraphs = re.findall(r"<p\b[^>]*>(.*?)</p>", body, flags=re.IGNORECASE | re.DOTALL)
        for idx, p in enumerate(paragraphs, start=1):
            plain = re.sub(r"<[^>]+>", "", p).strip()
            if len(plain) > 380:
                warnings.append(f"[WALL-OF-TEXT] Paragraph #{idx} has {len(plain)} chars (>380); consider splitting.")

        if not any(k in body for k in ("演化", "card-chain", "──▶", "→")):
            warnings.append("[STRUCTURE] No causal evolution chain detected in handout.")
        if not any(k in body for k in ("易错", "避坑", "坑", "card-pitfall")):
            warnings.append("[STRUCTURE] No exam pitfall / warning section detected.")

        has_greek = bool(re.search(r"[αβγδεζηθλμνξπρστφψωΓΔΘΛΠΣΦΨΩ]", body))
        glossary_opted_out = no_glossary or any(
            k in body for k in ("符号词典：跳过", "符号词典：不要", "符号词典：按需求略过", "已跳过符号词典", "按需求略过符号词典")
        )
        if has_greek and not glossary_opted_out and not any(k in body for k in ("符号", "怎么念", "读音", "词典", "速查")):
            warnings.append("[BEGINNER-UX] Greek/math symbols detected, but no beginner Symbol Glossary / pronunciation guide found.")

    # 7. PDF integrity & page count verification
    if pdf_path is not None:
        if not pdf_path.is_file():
            errors.append(f"[MISSING-PDF] Expected PDF not found: {pdf_path}")
        elif pdf_path.stat().st_size < 2048:
            errors.append(f"[EMPTY-PDF] PDF file looks suspiciously small ({pdf_path.stat().st_size} bytes).")
        else:
            pdf_bytes = pdf_path.read_bytes()
            if not pdf_bytes.startswith(b"%PDF-"):
                errors.append(f"[CORRUPT-PDF] File does not begin with %PDF- header: {pdf_path.name}")
            else:
                pdf_pages = len(re.findall(rb"/Type\s*/Page\b(?!s)", pdf_bytes))
                if pdf_pages < 1:
                    errors.append(f"[EMPTY-PDF] PDF contains 0 pages: {pdf_path.name}")

    return errors, warnings


def run_auto_qa(
    file_path: Path,
    pdf_path: Path | None = None,
    *,
    no_glossary: bool = False,
) -> bool:
    """Programmatic entry point used by renderers so every artifact auto-checks before returning."""
    is_rendered_html = file_path.suffix.lower() in {".html", ".htm"}
    errors, warnings = check_handout(file_path, pdf_path, is_rendered_html, no_glossary=no_glossary)

    pdf_note = ""
    if pdf_path is not None and pdf_path.is_file():
        pages = len(re.findall(rb"/Type\s*/Page\b(?!s)", pdf_path.read_bytes()))
        pdf_note = f" + PDF ({pages} pages)"

    print(f"=== AI-Tutor Handout QA Report: {file_path.name}{pdf_note} ===")
    for w in warnings:
        print(f"  WARN: {w}")
    for e in errors:
        print(f"  FAIL: {e}")

    if errors:
        print(f"\n[FAIL] {len(errors)} blocking issue(s) found. Fix and re-run QA before delivering.")
        return False

    print(f"\n[PASS] All blocking checks passed ({len(warnings)} warning(s)). Ready to deliver!")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Automated QA verification gate for ai-tutor handouts.")
    parser.add_argument("--file", required=True, help="Path to rendered .html or source .md handout.")
    parser.add_argument("--pdf", default=None, help="Optional path to generated .pdf to verify existence & page count.")
    parser.add_argument("--no-glossary", action="store_true", help="Skip beginner symbol glossary warning when user explicitly opted out.")
    args = parser.parse_args()

    file_path = Path(args.file).expanduser().resolve()
    if not file_path.is_file():
        print(f"[FAIL] File not found: {file_path}", file=sys.stderr)
        return 1

    pdf_path = Path(args.pdf).expanduser().resolve() if args.pdf else None
    return 0 if run_auto_qa(file_path, pdf_path, no_glossary=args.no_glossary) else 1


if __name__ == "__main__":
    raise SystemExit(main())
