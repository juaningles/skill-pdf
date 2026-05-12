#!/usr/bin/env python3
"""
MCP server for pdf-skill.

Exposes two tools to any MCP-compatible agent (Claude Code, Cursor, etc.):
  - extract_pdf(pdf_path)          Extract text/tables from a local PDF
  - fetch_and_extract_pdf(url)     Download a PDF from a URL and extract it

Run directly (stdio transport, for most MCP clients):
  python3 mcp_server.py

Or register in your MCP config (see README.md).
"""
import json
import os
import subprocess
import sys
import tempfile
import urllib.request
import urllib.error

from mcp.server.fastmcp import FastMCP

EXTRACT_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pdf-extract.py")

mcp = FastMCP(
    "pdf-skill",
    version="1.0.0",
    description="Extract text and tables from PDF files. Handles both text-based and image-based (scanned) PDFs.",
)


def _run_extract(pdf_path: str) -> dict:
    result = subprocess.run(
        [sys.executable, EXTRACT_SCRIPT, pdf_path],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0 or not result.stdout.strip():
        return {
            "error": result.stderr.strip() or "Extraction produced no output",
            "tool": "none",
            "is_image_pdf": False,
            "page_count": 0,
            "text": "",
            "tables": [],
            "warnings": [],
        }
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as e:
        return {"error": f"Failed to parse extraction output: {e}", "raw": result.stdout[:500]}


@mcp.tool()
def extract_pdf(pdf_path: str) -> dict:
    """
    Extract text, tables, and metadata from a local PDF file.

    Automatically selects the best available extraction tool:
    markitdown → pdfplumber → pdftotext → tesseract (OCR for image PDFs).

    Returns:
      tool         - which extraction tool was used
      is_image_pdf - True if OCR was required (scan/Photoshop-generated)
      page_count   - number of pages
      text         - extracted text content
      tables       - list of markdown-formatted table strings
      warnings     - any issues encountered during extraction
    """
    pdf_path = os.path.expanduser(pdf_path)
    if not os.path.exists(pdf_path):
        return {"error": f"File not found: {pdf_path}"}
    return _run_extract(pdf_path)


@mcp.tool()
def fetch_and_extract_pdf(url: str, save_path: str = "") -> dict:
    """
    Download a PDF from a URL and extract its text content.

    Args:
      url       - HTTP/HTTPS URL pointing to a PDF
      save_path - optional local path to save the downloaded PDF;
                  if empty, uses a temporary file

    Returns the same structure as extract_pdf, plus:
      saved_to  - path where the PDF was saved (if save_path was given)
    """
    headers = {"User-Agent": "pdf-skill/1.0 (github.com/your-org/pdf-skill)"}
    req = urllib.request.Request(url, headers=headers)

    if save_path:
        save_path = os.path.expanduser(save_path)
        os.makedirs(os.path.dirname(save_path) or ".", exist_ok=True)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp, open(save_path, "wb") as f:
                f.write(resp.read())
        except urllib.error.URLError as e:
            return {"error": f"Download failed: {e}"}
        result = _run_extract(save_path)
        result["saved_to"] = save_path
        return result
    else:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp_path = tmp.name
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                with open(tmp_path, "wb") as f:
                    f.write(resp.read())
            return _run_extract(tmp_path)
        except urllib.error.URLError as e:
            return {"error": f"Download failed: {e}"}
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)


if __name__ == "__main__":
    mcp.run()
