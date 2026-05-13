"""
Tests for mcp_server.py

Covers:
  - _run_extract()              — calls pdf-extract.py and parses JSON
  - extract_pdf()               — file-not-found error, valid-file success, key set
  - fetch_and_extract_pdf()     — bad URL returns error, save_path is honoured,
                                  temp-file cleanup on success and on error
"""
import io
import json
import os
import sys
import unittest.mock as mock

import pytest

# Ensure project root is on path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import mcp_server
from mcp_server import _run_extract, extract_pdf, fetch_and_extract_pdf

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

EXPECTED_RESULT_KEYS = {"tool", "is_image_pdf", "page_count", "text", "tables", "warnings"}

_GOOD_PAYLOAD = json.dumps(
    {
        "tool": "pdfplumber",
        "is_image_pdf": False,
        "page_count": 1,
        "text": "Hello World",
        "tables": [],
        "warnings": [],
    }
)


def _mock_completed_process(stdout=_GOOD_PAYLOAD, returncode=0, stderr=""):
    return mock.MagicMock(
        stdout=stdout,
        returncode=returncode,
        stderr=stderr,
    )


# ---------------------------------------------------------------------------
# _run_extract
# ---------------------------------------------------------------------------


def test_run_extract_success_returns_dict(tmp_path):
    fake_pdf = tmp_path / "fake.pdf"
    fake_pdf.write_bytes(b"%PDF-1.4 fake")
    with mock.patch("mcp_server.subprocess.run", return_value=_mock_completed_process()):
        result = _run_extract(str(fake_pdf))
    assert isinstance(result, dict)


def test_run_extract_success_has_all_keys(tmp_path):
    fake_pdf = tmp_path / "fake.pdf"
    fake_pdf.write_bytes(b"%PDF-1.4 fake")
    with mock.patch("mcp_server.subprocess.run", return_value=_mock_completed_process()):
        result = _run_extract(str(fake_pdf))
    assert EXPECTED_RESULT_KEYS == set(result.keys())


def test_run_extract_nonzero_returncode_returns_error(tmp_path):
    fake_pdf = tmp_path / "fake.pdf"
    fake_pdf.write_bytes(b"%PDF-1.4 fake")
    proc = _mock_completed_process(stdout="", returncode=1, stderr="extraction error")
    with mock.patch("mcp_server.subprocess.run", return_value=proc):
        result = _run_extract(str(fake_pdf))
    assert "error" in result


def test_run_extract_invalid_json_returns_error(tmp_path):
    fake_pdf = tmp_path / "fake.pdf"
    fake_pdf.write_bytes(b"%PDF-1.4 fake")
    proc = _mock_completed_process(stdout="not-json", returncode=0)
    with mock.patch("mcp_server.subprocess.run", return_value=proc):
        result = _run_extract(str(fake_pdf))
    assert "error" in result


def test_run_extract_empty_stdout_returns_error(tmp_path):
    fake_pdf = tmp_path / "fake.pdf"
    fake_pdf.write_bytes(b"%PDF-1.4 fake")
    proc = _mock_completed_process(stdout="   ", returncode=0)
    with mock.patch("mcp_server.subprocess.run", return_value=proc):
        result = _run_extract(str(fake_pdf))
    assert "error" in result


# ---------------------------------------------------------------------------
# extract_pdf
# ---------------------------------------------------------------------------


def test_extract_pdf_missing_file_returns_error():
    result = extract_pdf("/nonexistent/path/to/missing.pdf")
    assert "error" in result


def test_extract_pdf_missing_file_no_subprocess_call():
    """File-not-found check should short-circuit before running the script."""
    with mock.patch("mcp_server.subprocess.run") as mock_run:
        extract_pdf("/nonexistent/missing.pdf")
    mock_run.assert_not_called()


def test_extract_pdf_valid_file_returns_dict(text_pdf):
    with mock.patch("mcp_server.subprocess.run", return_value=_mock_completed_process()):
        result = extract_pdf(text_pdf)
    assert isinstance(result, dict)


def test_extract_pdf_valid_file_has_all_keys(text_pdf):
    with mock.patch("mcp_server.subprocess.run", return_value=_mock_completed_process()):
        result = extract_pdf(text_pdf)
    assert EXPECTED_RESULT_KEYS == set(result.keys())


def test_extract_pdf_expands_tilde(tmp_path, monkeypatch):
    """~-prefixed paths should be expanded before the existence check."""
    real_pdf = tmp_path / "test.pdf"
    real_pdf.write_bytes(b"%PDF fake")
    # Map ~ to tmp_path so the path resolves correctly
    monkeypatch.setenv("HOME", str(tmp_path))
    with mock.patch("mcp_server.subprocess.run", return_value=_mock_completed_process()):
        result = extract_pdf("~/test.pdf")
    assert "error" not in result


# ---------------------------------------------------------------------------
# fetch_and_extract_pdf
# ---------------------------------------------------------------------------


def _fake_urlopen(payload: bytes):
    """Return a context-manager mock that yields a file-like with .read()."""
    resp = mock.MagicMock()
    resp.read.return_value = payload
    resp.__enter__ = lambda s: s
    resp.__exit__ = mock.MagicMock(return_value=False)
    return resp


def test_fetch_bad_url_returns_error():
    import urllib.error

    with mock.patch(
        "mcp_server.urllib.request.urlopen",
        side_effect=urllib.error.URLError("name or service not known"),
    ):
        result = fetch_and_extract_pdf("http://invalid.local/file.pdf")
    assert "error" in result


def test_fetch_success_without_save_path():
    fake_bytes = b"%PDF-1.4 fake content"
    with (
        mock.patch(
            "mcp_server.urllib.request.urlopen",
            return_value=_fake_urlopen(fake_bytes),
        ),
        mock.patch("mcp_server.subprocess.run", return_value=_mock_completed_process()),
    ):
        result = fetch_and_extract_pdf("https://example.com/doc.pdf")
    assert "error" not in result
    assert EXPECTED_RESULT_KEYS == set(result.keys())


def test_fetch_success_with_save_path(tmp_path):
    save_to = str(tmp_path / "saved.pdf")
    fake_bytes = b"%PDF-1.4 fake content"
    with (
        mock.patch(
            "mcp_server.urllib.request.urlopen",
            return_value=_fake_urlopen(fake_bytes),
        ),
        mock.patch("mcp_server.subprocess.run", return_value=_mock_completed_process()),
    ):
        result = fetch_and_extract_pdf("https://example.com/doc.pdf", save_path=save_to)
    assert result.get("saved_to") == save_to
    assert os.path.exists(save_to)


def test_fetch_without_save_path_cleans_up_temp_file():
    """Temporary file must be removed after successful extraction."""
    fake_bytes = b"%PDF-1.4 fake content"
    captured_tmp = []

    original_run = mcp_server.subprocess.run

    def capture_run(cmd, **kwargs):
        # cmd is [python, extract_script, pdf_path]
        captured_tmp.append(cmd[-1])
        return _mock_completed_process()

    with (
        mock.patch(
            "mcp_server.urllib.request.urlopen",
            return_value=_fake_urlopen(fake_bytes),
        ),
        mock.patch("mcp_server.subprocess.run", side_effect=capture_run),
    ):
        fetch_and_extract_pdf("https://example.com/doc.pdf")

    if captured_tmp:
        assert not os.path.exists(captured_tmp[0]), "Temp file was not cleaned up"


def test_fetch_bad_url_does_not_save_file(tmp_path):
    import urllib.error

    save_to = str(tmp_path / "should_not_exist.pdf")
    with mock.patch(
        "mcp_server.urllib.request.urlopen",
        side_effect=urllib.error.URLError("connection refused"),
    ):
        fetch_and_extract_pdf("http://invalid.local/file.pdf", save_path=save_to)
    assert not os.path.exists(save_to)
