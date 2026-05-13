# Testing Guide

## Prerequisites

- Python 3.10+
- A virtual environment (created by `setup.sh` or manually with `python3 -m venv .venv`)
- Core dependencies installed (`requirements.txt`)
- System tools installed: `tesseract`, `pdftotext` / `poppler` (optional — tests that need them are skipped automatically when absent)

---

## Install Test Dependencies

Activate your virtual environment, then install the dev requirements:

```bash
source .venv/bin/activate          # macOS / Linux
# .venv\Scripts\Activate.ps1       # Windows PowerShell

uv pip install -r requirements-dev.txt --python .venv/bin/python3
```

`requirements-dev.txt` adds:

| Package | Purpose |
|---------|---------|
| `pytest` | Test runner |
| `pytest-cov` | Coverage reporting |
| `fpdf2` | Generates minimal PDF fixtures at test time |

---

## Run the Tests

With the venv activated (`source .venv/bin/activate`) or using the venv-qualified binary directly:

```bash
# All tests
.venv/bin/pytest

# Verbose output (show each test name)
.venv/bin/pytest -v

# Stop on first failure
.venv/bin/pytest -x

# Run a single module
.venv/bin/pytest tests/test_extract.py
.venv/bin/pytest tests/test_mcp.py

# Run tests matching a keyword
.venv/bin/pytest -k "page_count"
```

---

## Coverage Report

```bash
# Terminal summary
.venv/bin/pytest --cov=. --cov-report=term-missing

# HTML report (opens in browser)
.venv/bin/pytest --cov=. --cov-report=html
open htmlcov/index.html
```

---

## Test Structure

```
tests/
  conftest.py        # Session-scoped PDF fixtures (generated via fpdf2)
  test_extract.py    # Tests for pdf-extract.py
  test_mcp.py        # Tests for mcp_server.py
```

### `test_extract.py`

| Category | What is tested |
|----------|---------------|
| `check_tools()` | Returns a dict; contains all expected keys; all values are booleans |
| `clean_text()` | Strips trailing whitespace; collapses excess blank lines; handles empty/single-line strings |
| `is_image_pdf()` | Returns `False` for a freshly-generated text PDF |
| `page_count()` | Correct count for single-page and multi-page PDFs |
| `extract_with_pdfplumber()` | Returns non-empty text and a list of tables (skipped if `pdfplumber` is not installed) |
| `extract_with_markitdown()` | Returns non-empty text and a list of tables (skipped if `markitdown` is not installed) |
| `extract_with_pdftotext()` | Returns non-empty text (skipped if `pdftotext` binary is not installed) |
| `main()` (subprocess) | Valid JSON on success; all required keys present; correct page counts; non-empty text; error JSON on missing file |

### `test_mcp.py`

| Category | What is tested |
|----------|---------------|
| `_run_extract()` | Parses JSON from subprocess; surfaces errors for non-zero exit, invalid JSON, empty output |
| `extract_pdf()` | Returns `{"error": ...}` for missing file without calling subprocess; returns full key set for valid file |
| `fetch_and_extract_pdf()` | Returns `{"error": ...}` on bad URL; returns full key set on success; populates `saved_to` when `save_path` is given; cleans up temp files; does not create `save_path` on download failure |

HTTP calls and subprocess invocations in `test_mcp.py` are intercepted with `unittest.mock` — no network access or real PDF extraction is performed.

---

## Skipped Tests

Some tests are automatically skipped when optional system tools or Python packages are not present:

| Test | Skip condition |
|------|---------------|
| `test_extract_with_pdfplumber_*` | `pdfplumber` not installed |
| `test_extract_with_markitdown_*` | `markitdown` not installed |
| `test_extract_with_pdftotext_*` | `pdftotext` binary not on PATH |

---

## Continuous Integration

A minimal CI run (no optional system tools required):

```bash
uv pip install -r requirements.txt -r requirements-dev.txt --python .venv/bin/python3
.venv/bin/pytest -v
```

To also measure coverage:

```bash
.venv/bin/pytest --cov=. --cov-report=term-missing --cov-fail-under=80
```
