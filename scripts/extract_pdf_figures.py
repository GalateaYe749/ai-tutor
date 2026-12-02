#!/usr/bin/env python3
"""Inspect large textbook PDFs (TOC & targeted text) and extract figure PNGs for ai-tutor.

Features:
- `--toc`: Print PDF total page count and Table of Contents (prevents blowing up context on 300-page books).
- `--extract-text`: Extract plain text ONLY for the specified `--pages` range.
- Default image mode: Render `--pages` to high-DPI PNGs, with optional normalized `--crop x0,y0,x1,y1`.

Zero lock-in design:
- Prefers PyMuPDF (`fitz`) if installed.
- Falls back to poppler (`pdftoppm` / `pdftotext`) if available.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


def parse_pages(spec: str) -> list[int]:
    pages: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start_s, end_s = part.split("-", 1)
            start, end = int(start_s.strip()), int(end_s.strip())
            if start <= 0 or end < start:
                raise ValueError(f"Invalid page range: {part}")
            pages.update(range(start, end + 1))
        else:
            p = int(part)
            if p <= 0:
                raise ValueError(f"Invalid page number: {part}")
            pages.add(p)
    return sorted(pages)


def parse_crop(spec: str | None) -> tuple[float, float, float, float] | None:
    if not spec:
        return None
    vals = [float(v.strip()) for v in spec.split(",")]
    if len(vals) != 4:
        raise ValueError("--crop must have 4 comma-separated floats: x0,y0,x1,y1")
    x0, y0, x1, y1 = vals
    if not (0.0 <= x0 < x1 <= 1.0 and 0.0 <= y0 < y1 <= 1.0):
        raise ValueError("--crop coordinates must satisfy 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1")
    return x0, y0, x1, y1


def print_toc(pdf_path: Path) -> int:
    try:
        import fitz  # type: ignore

        doc = fitz.open(str(pdf_path))
        try:
            print(f"PDF: {pdf_path.name} | Total Pages: {len(doc)}")
            toc = doc.get_toc()
            if not toc:
                print("[INFO] No embedded TOC bookmarks found. Inspect pages 1-10 for printed contents.")
                return 0
            print("\n=== Table of Contents ===")
            for level, title, page in toc:
                indent = "  " * max(0, level - 1)
                print(f"{indent}- {title}  (p.{page})")
            return 0
        finally:
            doc.close()
    except ImportError:
        pass

    if shutil.which("pdfinfo"):
        subprocess.run(["pdfinfo", str(pdf_path)], check=False)
        print("[INFO] Install PyMuPDF (`pip install pymupdf`) for full bookmark TOC extraction.")
        return 0

    print("[INFO] Install PyMuPDF (`pip install pymupdf`) to inspect PDF TOC.", file=sys.stderr)
    return 2


def extract_text_pages(pdf_path: Path, pages: list[int], out_file: Path | None) -> int:
    chunks: list[str] = []
    try:
        import fitz  # type: ignore

        doc = fitz.open(str(pdf_path))
        try:
            for p in pages:
                if p > len(doc):
                    print(f"[WARN] Page {p} exceeds total pages ({len(doc)}), skipped.", file=sys.stderr)
                    continue
                text = doc[p - 1].get_text("text").strip()
                chunks.append(f"=== Page {p} ===\n{text}")
        finally:
            doc.close()
    except ImportError:
        if shutil.which("pdftotext"):
            for p in pages:
                res = subprocess.run(
                    ["pdftotext", "-f", str(p), "-l", str(p), str(pdf_path), "-"],
                    capture_output=True,
                    text=True,
                    check=True,
                )
                chunks.append(f"=== Page {p} ===\n{res.stdout.strip()}")
        else:
            print("[INFO] Install PyMuPDF (`pip install pymupdf`) or poppler (`pdftotext`).", file=sys.stderr)
            return 2

    combined = "\n\n".join(chunks)
    if out_file:
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(combined, encoding="utf-8")
        print(f"Saved extracted text to: {out_file} ({len(combined)} chars)")
    else:
        print(combined)
    return 0


def extract_images(
    pdf_path: Path,
    pages: list[int],
    out_dir: Path,
    dpi: int,
    crop: tuple[float, float, float, float] | None,
    prefix: str,
) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        import fitz  # type: ignore

        doc = fitz.open(str(pdf_path))
        zoom = dpi / 72.0
        matrix = fitz.Matrix(zoom, zoom)
        try:
            for p in pages:
                if p > len(doc):
                    print(f"[WARN] Page {p} exceeds total pages ({len(doc)}), skipped.", file=sys.stderr)
                    continue
                page = doc[p - 1]
                clip = None
                if crop:
                    rect = page.rect
                    x0, y0, x1, y1 = crop
                    clip = fitz.Rect(
                        rect.x0 + rect.width * x0,
                        rect.y0 + rect.height * y0,
                        rect.x0 + rect.width * x1,
                        rect.y0 + rect.height * y1,
                    )
                pix = page.get_pixmap(matrix=matrix, clip=clip, alpha=False)
                out_file = out_dir / f"{prefix}_p{p:03d}.png"
                pix.save(str(out_file))
                print(f"Saved: {out_file}")
        finally:
            doc.close()
        return 0
    except ImportError:
        pass

    if shutil.which("pdftoppm"):
        if crop:
            print("[WARN] --crop requires PyMuPDF; exporting full pages instead.", file=sys.stderr)
        for p in pages:
            stem = out_dir / f"{prefix}_p{p:03d}"
            subprocess.run(
                ["pdftoppm", "-png", "-r", str(dpi), "-f", str(p), "-l", str(p), "-singlefile", str(pdf_path), str(stem)],
                check=True,
            )
            print(f"Saved: {stem}.png")
        return 0

    print(
        "[INFO] Neither PyMuPDF (`fitz`) nor `pdftoppm` is installed.\n"
        "  pip install pymupdf    # recommended (TOC, text, exact figure cropping)\n"
        "  brew install poppler   # macOS alternative",
        file=sys.stderr,
    )
    return 2


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Inspect PDF TOC/pages and extract textbook figures into PNGs for ai-tutor."
    )
    parser.add_argument("--pdf", required=True, help="Path to source textbook PDF.")
    parser.add_argument("--toc", action="store_true", help="Print total pages and Table of Contents.")
    parser.add_argument("--extract-text", action="store_true", help="Extract text for --pages only.")
    parser.add_argument("--pages", default=None, help="1-based pages, e.g. '12,15-17'.")
    parser.add_argument("--out-dir", default="./handout_assets", help="Output directory for PNGs.")
    parser.add_argument("--out-text", default=None, help="Optional output file path for --extract-text.")
    parser.add_argument("--dpi", type=int, default=200, help="Render DPI (default: 200).")
    parser.add_argument("--crop", default=None, help="Optional normalized crop 'x0,y0,x1,y1' in [0,1].")
    parser.add_argument("--prefix", default="fig", help="Filename prefix for PNGs (default: fig).")
    args = parser.parse_args()

    pdf_path = Path(args.pdf).expanduser().resolve()
    if not pdf_path.is_file():
        print(f"[ERROR] PDF not found: {pdf_path}", file=sys.stderr)
        return 1

    if args.toc:
        return print_toc(pdf_path)

    if not args.pages:
        print("[ERROR] Please provide --pages (or use --toc first to inspect chapters).", file=sys.stderr)
        return 1

    pages = parse_pages(args.pages)
    if args.extract_text:
        out_file = Path(args.out_text).expanduser().resolve() if args.out_text else None
        return extract_text_pages(pdf_path, pages, out_file)

    crop = parse_crop(args.crop)
    out_dir = Path(args.out_dir).expanduser().resolve()
    return extract_images(pdf_path, pages, out_dir, args.dpi, crop, args.prefix)


if __name__ == "__main__":
    raise SystemExit(main())
