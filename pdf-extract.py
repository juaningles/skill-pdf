#!/usr/bin/env python3
"""
pdf-extract.py — portable PDF text extraction with automatic tool selection.

Outputs JSON to stdout:
  {
    "tool": "markitdown|pdfplumber|pdftotext|tesseract",
    "is_image_pdf": bool,
    "page_count": int,
    "text": str,
    "tables": [str],   # markdown table strings (pdfplumber path)
    "warnings": [str]
  }

Usage:
  python3 pdf-extract.py <pdf_path>
  python3 pdf-extract.py <pdf_path> --pages 1-10
"""
import sys
import json
import os
import shutil
import subprocess
import tempfile
import argparse


def check_tools() -> dict:
    available = {}
    for name, check in [
        ("markitdown", lambda: __import__("markitdown")),
        ("pdfplumber", lambda: __import__("pdfplumber")),
    ]:
        try:
            check()
            available[name] = True
        except ImportError:
            available[name] = False
    available["pdftotext"] = shutil.which("pdftotext") is not None
    available["pdfimages"] = shutil.which("pdfimages") is not None
    available["tesseract"] = shutil.which("tesseract") is not None
    return available


def is_image_pdf(pdf_path: str, threshold: int = 100) -> bool:
    try:
        import pdfplumber
        total = 0
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages[:3]:
                total += len((page.extract_text() or "").strip())
        return total < threshold
    except Exception:
        pass
    if shutil.which("pdftotext"):
        r = subprocess.run(
            ["pdftotext", "-l", "3", pdf_path, "-"],
            capture_output=True, text=True
        )
        return len(r.stdout.strip()) < threshold
    return False


def page_count(pdf_path: str) -> int:
    try:
        import pdfplumber
        with pdfplumber.open(pdf_path) as pdf:
            return len(pdf.pages)
    except Exception:
        pass
    if shutil.which("pdfinfo"):
        r = subprocess.run(["pdfinfo", pdf_path], capture_output=True, text=True)
        for line in r.stdout.splitlines():
            if line.startswith("Pages:"):
                return int(line.split(":")[1].strip())
    return 0


def extract_with_markitdown(pdf_path: str):
    from markitdown import MarkItDown
    result = MarkItDown().convert(pdf_path)
    return result.text_content, []


def extract_with_pdfplumber(pdf_path: str):
    import pdfplumber
    text_parts, tables = [], []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            for tbl in page.extract_tables():
                if not tbl:
                    continue
                rows = []
                for i, row in enumerate(tbl):
                    cells = [str(c or "").strip() for c in row]
                    rows.append("| " + " | ".join(cells) + " |")
                    if i == 0:
                        rows.append("| " + " | ".join(["---"] * len(cells)) + " |")
                tables.append("\n".join(rows))
            txt = page.extract_text(x_tolerance=3, y_tolerance=3) or ""
            if txt.strip():
                text_parts.append(txt)
    return "\n\n".join(text_parts), tables


def extract_with_pdftotext(pdf_path: str):
    r = subprocess.run(
        ["pdftotext", "-layout", pdf_path, "-"],
        capture_output=True, text=True
    )
    return r.stdout, []


def extract_with_tesseract(pdf_path: str):
    warnings = []
    text_parts = []
    with tempfile.TemporaryDirectory() as tmpdir:
        subprocess.run(
            ["pdfimages", "-png", pdf_path, os.path.join(tmpdir, "page")],
            capture_output=True
        )
        images = sorted(f for f in os.listdir(tmpdir) if f.endswith(".png"))
        if not images:
            warnings.append(
                "pdfimages extracted no images — PDF may be empty or password-protected"
            )
            return "", [], warnings
        for img in images:
            r = subprocess.run(
                ["tesseract", os.path.join(tmpdir, img), "stdout", "--psm", "1"],
                capture_output=True, text=True
            )
            if r.stdout.strip():
                text_parts.append(r.stdout)
    return "\n\n".join(text_parts), [], warnings


def clean_text(text: str) -> str:
    lines = text.splitlines()
    cleaned, blank_run = [], 0
    for line in lines:
        stripped = line.rstrip()
        if stripped == "":
            blank_run += 1
            if blank_run <= 2:
                cleaned.append("")
        else:
            blank_run = 0
            cleaned.append(stripped)
    return "\n".join(cleaned).strip()


def main():
    parser = argparse.ArgumentParser(
        description="Extract text from a PDF file. Outputs JSON."
    )
    parser.add_argument("pdf_path", help="Path to the PDF file")
    parser.add_argument("--pages", help="Page range, e.g. 1-10", default=None)
    args = parser.parse_args()

    if not os.path.exists(args.pdf_path):
        print(json.dumps({"error": f"File not found: {args.pdf_path}"}))
        sys.exit(1)

    tools = check_tools()
    warnings = []
    image_pdf = is_image_pdf(args.pdf_path)
    n_pages = page_count(args.pdf_path)

    text, tables, chosen_tool = "", [], None

    if image_pdf:
        warnings.append(
            "Image-based PDF detected — using OCR. Quality depends on scan resolution."
        )
        if tools["tesseract"] and tools["pdfimages"]:
            text, tables, ocr_warns = extract_with_tesseract(args.pdf_path)
            warnings.extend(ocr_warns)
            chosen_tool = "tesseract"
        else:
            warnings.append(
                "OCR unavailable. Install: brew install tesseract (macOS) "
                "or apt install tesseract-ocr poppler-utils (Linux)"
            )
            chosen_tool = "none"
    else:
        if tools["markitdown"]:
            try:
                text, tables = extract_with_markitdown(args.pdf_path)
                chosen_tool = "markitdown"
            except Exception as e:
                warnings.append(f"markitdown failed ({e}), trying pdfplumber")

        if not text and tools["pdfplumber"]:
            try:
                text, tables = extract_with_pdfplumber(args.pdf_path)
                chosen_tool = "pdfplumber"
            except Exception as e:
                warnings.append(f"pdfplumber failed ({e}), trying pdftotext")

        if not text and tools["pdftotext"]:
            text, tables = extract_with_pdftotext(args.pdf_path)
            chosen_tool = "pdftotext"

        if not text:
            warnings.append("All text extraction methods failed")
            chosen_tool = "none"

    print(json.dumps({
        "tool": chosen_tool,
        "is_image_pdf": image_pdf,
        "page_count": n_pages,
        "text": clean_text(text),
        "tables": tables,
        "warnings": warnings,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
