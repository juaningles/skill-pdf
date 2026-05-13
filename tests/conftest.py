"""
Shared pytest fixtures for pdf-skill tests.

Generates minimal PDF files at session scope so they are created once
and reused across all test modules.
"""
import os
import sys

import pytest

# Ensure project root is importable
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

EXTRACT_SCRIPT = os.path.join(PROJECT_ROOT, "pdf-extract.py")


def _make_text_pdf(path: str, pages: int = 1, content: str = "") -> None:
    """Create a simple text-based PDF using fpdf2."""
    from fpdf import FPDF

    pdf = FPDF()
    for i in range(1, pages + 1):
        pdf.add_page()
        pdf.set_font("Helvetica", size=12)
        body = content or (
            f"Page {i}: Hello, World! This is a text-based PDF fixture for testing "
            "pdf-skill. The extraction pipeline automatically selects the best "
            "available tool from markitdown, pdfplumber, pdftotext, and tesseract."
        )
        pdf.multi_cell(0, 10, body)
    pdf.output(path)


@pytest.fixture(scope="session")
def text_pdf(tmp_path_factory):
    """Single-page text-based PDF."""
    path = str(tmp_path_factory.mktemp("pdfs") / "text_single.pdf")
    _make_text_pdf(path, pages=1)
    return path


@pytest.fixture(scope="session")
def multipage_pdf(tmp_path_factory):
    """Three-page text-based PDF."""
    path = str(tmp_path_factory.mktemp("pdfs") / "text_multipage.pdf")
    _make_text_pdf(path, pages=3)
    return path


@pytest.fixture(scope="session")
def extract_script():
    """Absolute path to pdf-extract.py."""
    return EXTRACT_SCRIPT
