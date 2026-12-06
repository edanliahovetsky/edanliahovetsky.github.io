#!/usr/bin/env python3
"""Build Edan Liahovetsky's 1-page résumé PDF from resume.html via headless Chrome.

Public build (default, no phone number):
    python resume/build_resume.py

Private build (injects phone number into a temporary copy outside the repo):
    python resume/build_resume.py --phone "(555) 123-4567" --output /path/to/private.pdf
"""

from __future__ import annotations

import argparse
import html
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PHONE_PLACEHOLDER = "<!--PHONE_PREFIX-->"


def find_chrome(explicit: str | None = None) -> str:
    if explicit:
        if Path(explicit).exists():
            return explicit
        raise FileNotFoundError(f"Chrome not found at {explicit}")

    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
    ]
    for c in candidates:
        if c and Path(c).exists():
            return str(c)
    raise FileNotFoundError("Could not locate Chrome/Chromium executable. Pass --chrome.")


def render_html(template_path: Path, phone: str | None) -> str:
    src = template_path.read_text(encoding="utf-8")
    if PHONE_PLACEHOLDER not in src:
        raise ValueError(f"Placeholder {PHONE_PLACEHOLDER!r} not found in {template_path}")
    if phone:
        prefix = f'<span>{html.escape(phone.strip())}</span><span class="sep">|</span>'
    else:
        prefix = ""
    return src.replace(PHONE_PLACEHOLDER, prefix, 1)


def print_to_pdf(chrome_bin: str, html_path: Path, output_pdf: Path) -> None:
    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    file_url = html_path.resolve().as_uri()
    cmd = [
        chrome_bin,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={output_pdf.resolve()}",
        file_url,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not output_pdf.exists():
        raise RuntimeError(
            f"Chrome print-to-pdf failed (rc={proc.returncode}):\n{proc.stderr}"
        )


def verify_pdf(pdf_path: Path, expected_phone: str | None, png_out: Path | None) -> int:
    page_count: int | None = None
    full_text = ""

    try:
        import pymupdf  # type: ignore

        doc = pymupdf.open(str(pdf_path))
        page_count = len(doc)
        full_text = "\n".join(page.get_text("text") for page in doc)
        if png_out:
            png_out.parent.mkdir(parents=True, exist_ok=True)
            pix = doc[0].get_pixmap(dpi=220)
            pix.save(str(png_out))
        doc.close()
    except ImportError:
        try:
            import pypdf  # type: ignore

            reader = pypdf.PdfReader(str(pdf_path))
            page_count = len(reader.pages)
            full_text = "\n".join(p.extract_text() or "" for p in reader.pages)
        except ImportError:
            pass

    if page_count is None:
        print(f"Built {pdf_path} (install pymupdf or pypdf to auto-verify page count)")
        return 0

    if page_count != 1:
        raise RuntimeError(f"Expected strictly 1 page, got {page_count} pages in {pdf_path}")

    if expected_phone:
        if expected_phone.strip() not in full_text:
            raise RuntimeError(f"Expected phone number not found in {pdf_path}")
    return page_count


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    default_template = Path(__file__).resolve().parent / "resume.html"
    default_output = repo_root / "assets" / "Edan_Liahovetsky_Resume.pdf"

    parser = argparse.ArgumentParser(description="Build 1-page résumé PDF via headless Chrome.")
    parser.add_argument("--template", type=Path, default=default_template, help="Path to resume.html")
    parser.add_argument("--output", type=Path, default=default_output, help="Output PDF path")
    parser.add_argument("--phone", type=str, default=None, help="Optional phone number for private build")
    parser.add_argument("--png", type=Path, default=None, help="Optional PNG preview path (requires pymupdf)")
    parser.add_argument("--chrome", type=str, default=None, help="Path to Chrome executable")
    args = parser.parse_args()

    chrome_bin = find_chrome(args.chrome)
    rendered = render_html(args.template, args.phone)

    with tempfile.TemporaryDirectory(prefix="resume-build-") as tmpdir:
        tmp_html = Path(tmpdir) / "resume.html"
        tmp_html.write_text(rendered, encoding="utf-8")
        print_to_pdf(chrome_bin, tmp_html, args.output)

    pages = verify_pdf(args.output, args.phone, args.png)
    mode = "private (with phone)" if args.phone else "public (phone stripped)"
    print(f"OK [{mode}]: {args.output} ({pages} page)")
    if args.png:
        print(f"PNG preview: {args.png}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
