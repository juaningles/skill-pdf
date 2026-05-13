"""
Tests for pdf-extract.py

Covers:
  - check_tools()           — returns a dict with all expected keys
  - clean_text()            — blank-line collapsing and whitespace stripping
  - is_image_pdf()          — correctly identifies text vs image PDFs
  - page_count()            — counts pages accurately
  - extract_with_pdfplumber() — extracts non-empty text from a text PDF
  - extract_with_markitdown() — extracts non-empty text from a text PDF
  - extract_with_pdftotext()  — extracts non-empty text from a text PDF
  - main() via subprocess   — valid JSON output, correct key set, error on missing file
"""
import json
import shutil
import subprocess
import sys

import importlib.util
import os

import pytest

# pdf-extract.py has a hyphen in its name so it cannot be imported with a
# normal `import` statement. Use importlib to load it as a module.
_spec = importlib.util.spec_from_file_location(
    "pdf_extract",
    os.path.join(os.path.dirname(__file__), "..", "pdf-extract.py"),
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

check_tools = _mod.check_tools
clean_text = _mod.clean_text
is_image_pdf = _mod.is_image_pdf
page_count = _mod.page_count
extract_with_pdfplumber = _mod.extract_with_pdfplumber

# ---------------------------------------------------------------------------
# check_tools
# ---------------------------------------------------------------------------

EXPECTED_TOOL_KEYS = {"markitdown", "pdfplumber", "pdftotext", "pdfimages", "tesseract"}


def test_check_tools_returns_dict():
    result = check_tools()
    assert isinstance(result, dict)


def test_check_tools_has_all_keys():
    result = check_tools()
    assert EXPECTED_TOOL_KEYS == set(result.keys())


def test_check_tools_bool_values():
    result = check_tools()
    for key, val in result.items():
        assert isinstance(val, bool), f"Expected bool for key '{key}', got {type(val)}"


# ---------------------------------------------------------------------------
# clean_text
# ---------------------------------------------------------------------------

def test_clean_text_strips_trailing_whitespace():
    raw = "hello   \nworld   "
    assert clean_text(raw) == "hello\nworld"


def test_clean_text_collapses_excess_blank_lines():
    raw = "a\n\n\n\n\nb"
    result = clean_text(raw)
    # Function allows up to 2 blank lines (= 3 newlines); 3+ blank lines (= 4+ newlines) are collapsed
    assert "\n\n\n\n" not in result


def test_clean_text_preserves_up_to_two_blank_lines():
    raw = "a\n\n\nb"
    result = clean_text(raw)
    assert "a" in result and "b" in result
    # Two blank lines become exactly two blank lines
    assert result.count("\n\n") >= 1


def test_clean_text_empty_string():
    assert clean_text("") == ""


def test_clean_text_single_line():
    assert clean_text("  hello  ") == "hello"


def test_clean_text_no_modification_needed():
    raw = "line one\nline two"
    assert clean_text(raw) == "line one\nline two"


# ---------------------------------------------------------------------------
# is_image_pdf  (requires pdfplumber or pdftotext)
# ---------------------------------------------------------------------------

def test_is_image_pdf_false_for_text_pdf(text_pdf):
    """A freshly-generated text PDF must NOT be detected as image-based."""
    result = is_image_pdf(text_pdf)
    assert result is False


# ---------------------------------------------------------------------------
# page_count
# ---------------------------------------------------------------------------

def test_page_count_single_page(text_pdf):
    assert page_count(text_pdf) == 1


def test_page_count_multipage(multipage_pdf):
    assert page_count(multipage_pdf) == 3


# ---------------------------------------------------------------------------
# extract_with_pdfplumber
# ---------------------------------------------------------------------------

def test_extract_with_pdfplumber_returns_text(text_pdf):
    pdfplumber = pytest.importorskip("pdfplumber")  # noqa: F841
    text, tables = extract_with_pdfplumber(text_pdf)
    assert isinstance(text, str)
    assert len(text.strip()) > 0


def test_extract_with_pdfplumber_tables_is_list(text_pdf):
    pytest.importorskip("pdfplumber")
    _, tables = extract_with_pdfplumber(text_pdf)
    assert isinstance(tables, list)


# ---------------------------------------------------------------------------
# extract_with_markitdown
# ---------------------------------------------------------------------------

def test_extract_with_markitdown_returns_text(text_pdf):
    pytest.importorskip("markitdown")
    extract_with_markitdown = _mod.extract_with_markitdown

    text, tables = extract_with_markitdown(text_pdf)
    assert isinstance(text, str)
    assert len(text.strip()) > 0


def test_extract_with_markitdown_tables_is_list(text_pdf):
    pytest.importorskip("markitdown")
    extract_with_markitdown = _mod.extract_with_markitdown

    _, tables = extract_with_markitdown(text_pdf)
    assert isinstance(tables, list)


# ---------------------------------------------------------------------------
# extract_with_pdftotext  (system tool, may be absent)
# ---------------------------------------------------------------------------

def test_extract_with_pdftotext_returns_text(text_pdf):
    if not shutil.which("pdftotext"):
        pytest.skip("pdftotext not installed")
    extract_with_pdftotext = _mod.extract_with_pdftotext

    text, tables = extract_with_pdftotext(text_pdf)
    assert isinstance(text, str)
    assert isinstance(tables, list)
    assert len(text.strip()) > 0


# ---------------------------------------------------------------------------
# main() via subprocess — integration tests
# ---------------------------------------------------------------------------

EXPECTED_OUTPUT_KEYS = {"tool", "is_image_pdf", "page_count", "text", "tables", "warnings"}


def _run_script(extract_script, *args):
    result = subprocess.run(
        [sys.executable, extract_script, *args],
        capture_output=True,
        text=True,
    )
    return result


def test_main_missing_file_exits_nonzero(extract_script):
    result = _run_script(extract_script, "/nonexistent/path/file.pdf")
    assert result.returncode != 0


def test_main_missing_file_returns_json_error(extract_script):
    result = _run_script(extract_script, "/nonexistent/path/file.pdf")
    data = json.loads(result.stdout)
    assert "error" in data


def test_main_valid_pdf_exits_zero(extract_script, text_pdf):
    result = _run_script(extract_script, text_pdf)
    assert result.returncode == 0


def test_main_valid_pdf_returns_json(extract_script, text_pdf):
    result = _run_script(extract_script, text_pdf)
    data = json.loads(result.stdout)
    assert isinstance(data, dict)


def test_main_valid_pdf_has_all_keys(extract_script, text_pdf):
    result = _run_script(extract_script, text_pdf)
    data = json.loads(result.stdout)
    assert EXPECTED_OUTPUT_KEYS == set(data.keys())


def test_main_valid_pdf_page_count(extract_script, text_pdf):
    result = _run_script(extract_script, text_pdf)
    data = json.loads(result.stdout)
    assert data["page_count"] == 1


def test_main_multipage_pdf_page_count(extract_script, multipage_pdf):
    result = _run_script(extract_script, multipage_pdf)
    data = json.loads(result.stdout)
    assert data["page_count"] == 3


def test_main_text_pdf_is_not_image(extract_script, text_pdf):
    result = _run_script(extract_script, text_pdf)
    data = json.loads(result.stdout)
    assert data["is_image_pdf"] is False


def test_main_valid_pdf_tool_is_string(extract_script, text_pdf):
    result = _run_script(extract_script, text_pdf)
    data = json.loads(result.stdout)
    assert isinstance(data["tool"], str)
    assert data["tool"] in {"markitdown", "pdfplumber", "pdftotext", "tesseract", "none"}


def test_main_valid_pdf_text_is_nonempty(extract_script, text_pdf):
    result = _run_script(extract_script, text_pdf)
    data = json.loads(result.stdout)
    assert len(data["text"].strip()) > 0


def test_main_warnings_is_list(extract_script, text_pdf):
    result = _run_script(extract_script, text_pdf)
    data = json.loads(result.stdout)
    assert isinstance(data["warnings"], list)


def test_main_tables_is_list(extract_script, text_pdf):
    result = _run_script(extract_script, text_pdf)
    data = json.loads(result.stdout)
    assert isinstance(data["tables"], list)
