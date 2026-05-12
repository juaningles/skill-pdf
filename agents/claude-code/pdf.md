---
name: pdf
description: "Use this skill whenever a PDF needs to be read, converted, transcribed, or added to a research library. Handles text-based and image-based (scanned/Photoshop-generated) PDFs. Accepts local file paths or URLs. Outputs structured markdown and optionally updates an INDEX.md. Trigger on any mention of a .pdf file, 'convert this PDF', 'add to research', or 'transcribe this report'."
---

# PDF → Markdown Skill

## Quick Reference

| Task | Command |
|------|---------|
| Extract a local PDF | `VENV_PYTHON EXTRACT_SCRIPT <path>` |
| Check installed tools | `VENV_PYTHON EXTRACT_SCRIPT --help` |
| Run as MCP tool | see mcp_server.py in the repo |

---

## Workflow

### Step 1 — Receive Input

Accept either a local path or a URL. If a URL:
```bash
curl -L -o /tmp/pdf-input.pdf "https://example.com/report.pdf"
```

### Step 2 — Extract

```bash
VENV_PYTHON EXTRACT_SCRIPT /path/to/file.pdf
```

JSON output:
```json
{
  "tool": "markitdown",
  "is_image_pdf": false,
  "page_count": 47,
  "text": "...",
  "tables": ["| col | col |\n|-----|-----|..."],
  "warnings": []
}
```

- `is_image_pdf: true` → OCR was used; ask user to spot-check garbled sections
- `tool: "none"` → all extractors failed; check warnings for what to install

### Step 3 — Structure the Markdown

Transform raw text into research library format:

```markdown
# [Document Title]

**Publisher:** [X] | **Authors:** [Y] | **Year:** [Z] | **Pages:** [N]
**Focus:** [one-line description]

---

## Overview

[2–3 sentence core thesis]

---

## [Major Section 1]

[Content. Preserve tables from the `tables` array inline. Remove page
headers/footers and running headers. Max 2 consecutive blank lines.]

## [Major Section 2]

...

---

## Key Statistics

- [Notable data point]

---

*Converted from PDF · [original path or URL] · tool: [tool name]*
```

Rules:
- `##` for major sections, `###` for subsections
- Insert tables from the `tables` array at the correct position
- Strip page numbers, running headers/footers
- Keep all statistics, named frameworks, and direct quotes

### Step 4 — Confirm Save Location

Ask the user which subfolder to save in, if not specified:
- `ai-strategy/` — corporate AI strategy, agent frameworks
- `agentic-coding/` — coding agents, developer productivity
- `data-engineering/` — ETL/ELT, pipelines, data lake architecture
- `data-ai-trends/` — industry trend reports
- `databricks-rag/` — RAG design on Databricks
- `mcp/` — Model Context Protocol resources

Default base: `~/pala/research/`

### Step 5 — Save

Filename: kebab-case from document title, all lowercase.
`/Users/juan/pala/research/<subfolder>/<kebab-title>.md`

### Step 6 — Update INDEX.md

Append to the correct section table in `~/pala/research/INDEX.md`:

```markdown
| [filename.md](subfolder/filename.md) | [one-line description] | `tag1`, `tag2` |
```

Use tags already present in INDEX.md (e.g. `strategy`, `mcp`, `rag`, `governance`, `etl`).

---

## QA Checklist

- [ ] Section headings present and coherent
- [ ] Tables rendered correctly
- [ ] No repeated page headers/footers
- [ ] If OCR: spot-check 3 paragraphs for garbled characters
- [ ] Frontmatter filled in (publisher, year, focus)
- [ ] Correct subfolder and clean filename
- [ ] INDEX.md updated

---

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `tool: "none"` on text PDF | Check Python env has `markitdown` and `pdfplumber` |
| `tool: "none"` on image PDF | `brew install tesseract` or `apt install tesseract-ocr poppler-utils` |
| OCR output garbled | PDF may be low-resolution; manual transcription may be needed |
| Password-protected PDF | Unlock first: `qpdf --decrypt input.pdf output.pdf` |
| URL download fails | Check URL is a direct PDF link (not a landing page) |
