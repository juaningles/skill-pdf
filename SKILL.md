---
name: pdf-skill
description: "Converts a PDF (local path or URL) into structured markdown. Handles text-based PDFs, image-based/scanned PDFs (OCR), and mixed PDFs. Outputs research-library markdown with frontmatter, section headings, preserved tables, key statistics, and source attribution. Use when a PDF needs to be read, converted, transcribed, or added to a research library."
license: Apache-2.0
compatibility: "Python 3.10+. System tools: tesseract (OCR), pdftotext (poppler). Install via setup.sh (macOS/Linux) or setup.ps1 (Windows)."
---

# pdf-skill: PDF → Structured Markdown

Agent-agnostic skill guide. Works with any LLM that can run shell commands.
For agent-specific setup see `agents/` and `README.md`.

---

## What This Skill Does

Converts a PDF (local path or URL) into well-structured markdown.
Handles text-based PDFs, image-based / scanned PDFs (via OCR), and mixed PDFs.

**Output format:** research-library markdown with frontmatter, section headings,
preserved tables, key statistics, and a source attribution footer.

---

## Core Script

```bash
python3 pdf-extract.py <pdf_path>
```

Returns JSON:
```json
{
  "tool": "markitdown|pdfplumber|pdftotext|tesseract",
  "is_image_pdf": false,
  "page_count": 47,
  "text": "...",
  "tables": ["| col | col |\n|-----|-----|..."],
  "warnings": []
}
```

The script auto-selects the best available extraction tool:
1. **markitdown** — best structure preservation (headings, tables, lists)
2. **pdfplumber** — table-aware extraction
3. **pdftotext** — fast plain-text fallback
4. **tesseract** — OCR for image-only PDFs

---

## Workflow

```
Input (path or URL)
  ↓
[Download if URL]
  ↓
python3 pdf-extract.py → JSON
  ↓
[Structure into markdown format below]
  ↓
[Save as .md, update any index]
```

---

## Output Format

```markdown
# Document Title

**Publisher:** X | **Authors:** Y | **Year:** Z | **Pages:** N
**Focus:** one-line description

---

## Overview

[2–3 sentence core thesis]

---

## [Section headings from PDF]

[Content with preserved tables and lists]

---

## Key Statistics

- Notable data point

---

*Converted from PDF · [source] · tool: markitdown*
```

---

## Dependencies

| Tool | Install |
|------|---------|
| markitdown | `uv pip install "markitdown[pdf]"` |
| pdfplumber | `uv pip install pdfplumber` |
| pdftotext | macOS: `brew install poppler` · Linux: `apt install poppler-utils` |
| tesseract | macOS: `brew install tesseract` · Linux: `apt install tesseract-ocr` |

Or run `./setup.sh` — handles all of the above automatically.

---

## MCP Integration

Register `mcp_server.py` in your MCP config to expose `extract_pdf` and
`fetch_and_extract_pdf` as callable tools:

```json
"pdf-skill": {
  "command": "python3",
  "args": ["/path/to/pdf-skill/mcp_server.py"]
}
```
