# pdf-skill

Convert any PDF to structured markdown. Handles text-based and image-based (scanned) PDFs. Works as an MCP tool, a Claude Code slash command, or a standalone CLI.

## Quick Start

```bash
git clone https://github.com/your-org/pdf-skill
cd pdf-skill
./setup.sh
```

That's it. `setup.sh` installs system dependencies (tesseract, poppler), creates a Python venv, and registers the `/pdf` command in Claude Code.

---

## Installation

### macOS / Linux

```bash
./setup.sh
```

**Options:**
```bash
./setup.sh --claude-code   # Only install Claude Code command (skip MCP hint)
./setup.sh --mcp-only      # Skip Claude Code command install
```

### Windows

```powershell
.\setup.ps1
```

Requires PowerShell 5.1+ and Python 3.10+. Optionally uses `winget`, `choco`, or `uv` if available.

### Manual

```bash
# 1. Create venv and install Python deps
uv venv .venv
uv pip install -r requirements.txt --python .venv/bin/python3

# 2. Install system tools
brew install tesseract poppler          # macOS
sudo apt install tesseract-ocr poppler-utils  # Debian/Ubuntu

# 3. Copy Claude Code command (optional)
cp agents/claude-code/pdf.md ~/.claude/commands/pdf.md
# Edit ~/.claude/commands/pdf.md and replace VENV_PYTHON / EXTRACT_SCRIPT
```

---

## Usage

### As a Claude Code slash command (`/pdf`)

After running `setup.sh`, type `/pdf` in any Claude Code session:

```
/pdf /path/to/report.pdf
/pdf https://example.com/whitepaper.pdf
```

Claude will extract, structure, and save the document to your research library.

### As an MCP tool

Add to your MCP config (Claude Code, Cursor, or any MCP-compatible agent):

**`~/.claude.json`** (Claude Code) or **`.cursor/mcp.json`** (Cursor):
```json
{
  "mcpServers": {
    "pdf-skill": {
      "command": "/path/to/pdf-skill/.venv/bin/python3",
      "args": ["/path/to/pdf-skill/mcp_server.py"]
    }
  }
}
```

This exposes two tools to the agent:
- `extract_pdf(pdf_path)` — extract from a local file
- `fetch_and_extract_pdf(url, save_path?)` — download and extract

### As a CLI

```bash
.venv/bin/python3 pdf-extract.py report.pdf
```

Outputs JSON — pipe to `jq` or use in scripts.

---

## How It Works

The extraction script tries tools in priority order, using the best one available:

| Priority | Tool | Best for |
|----------|------|----------|
| 1 | `markitdown` | Structure-preserving (headings, tables, lists) |
| 2 | `pdfplumber` | Table-aware extraction |
| 3 | `pdftotext` | Fast plain-text fallback |
| 4 | `tesseract` | Image-only / scanned PDFs (OCR) |

If the first 3 pages yield fewer than 100 characters, the PDF is treated as image-based and OCR is used automatically.

---

## Compatibility

| Agent | Method | Config location |
|-------|--------|----------------|
| Claude Code | Native `/pdf` command | `~/.claude/commands/pdf.md` |
| Claude Code | MCP tool | `~/.claude.json` → `mcpServers` |
| Cursor | MCP tool | `.cursor/mcp.json` |
| Windsurf / Codeium | MCP tool | agent MCP config |
| Continue.dev | MCP tool | `~/.continue/config.json` |
| Any MCP client | MCP tool | per-client config |
| CLI / scripts | Direct | `python3 pdf-extract.py` |

---

## Files

```
pdf-skill/
├── pdf-extract.py          Core extraction script (no agent dependencies)
├── mcp_server.py           MCP server (exposes extract_pdf, fetch_and_extract_pdf)
├── requirements.txt        Runtime Python dependencies
├── requirements-dev.txt    Additional dependencies for running tests
├── SKILL.md                Agent-agnostic LLM workflow guide
├── TESTING.md              Testing guide
├── setup.sh                Unix/macOS installer
├── setup.ps1               Windows installer
├── tests/
│   ├── conftest.py         Shared pytest fixtures (PDF generation)
│   ├── test_extract.py     Tests for pdf-extract.py
│   └── test_mcp.py         Tests for mcp_server.py
└── agents/
    └── claude-code/
        └── pdf.md          Claude Code global command template
```

---

## Requirements

- Python 3.10+
- [`uv`](https://github.com/astral-sh/uv) for Python package management
- macOS, Linux, or Windows

Optional (installed by `setup.sh`):
- `tesseract` — OCR for scanned PDFs
- `pdftotext` (poppler) — fast fallback extractor
