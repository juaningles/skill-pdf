# CREATE-SKILL.md
## How to Design, Build, and Package a Reusable Skill

A skill is a self-contained, version-controlled unit of reusable agent capability. It encapsulates a specific action — file conversion, API integration, code generation, data extraction — so any agent, on any machine, can invoke it consistently without re-deriving the approach from scratch.

This guide follows the **[agentskills open format](https://github.com/agentskills/agentskills)** (maintained by Anthropic), which defines a portable `SKILL.md` standard compatible across agent clients. The three-layer architecture described here is an extension of that base format that adds an MCP server and CLI.

This guide is prescriptive. Follow it to create a new skill from zero. The `pdf-skill` repo is the reference implementation for every pattern described here.

---

## 1. When to Create a Skill

Create a skill when a task meets **three or more** of these criteria:

| Criterion | Signal |
|-----------|--------|
| **Repetition** | You've solved this same problem more than twice in different sessions |
| **Multi-step** | The task requires 3+ steps that always run in the same order |
| **Tool dependency** | It relies on specific CLI tools, Python packages, or APIs |
| **Quality variance** | Without guidance, an LLM makes different (worse) choices each time |
| **Portability** | You want it to work on other machines or with other agents |
| **Shareable** | A teammate could use this without needing your session history |

**Do not create a skill for:**
- One-off tasks that will never repeat
- Tasks that are 1–2 shell commands with no decision logic
- Anything that is already well-documented in a tool's own docs

---

## 2. Architecture: The Three Layers

Every skill has the same three-layer architecture:

```
┌─────────────────────────────────────────────────────┐
│  Layer 3: Agent Interface                           │
│  How agents discover and invoke the skill           │
│  • Claude Code slash command (/my-skill)            │
│  • MCP tool (any MCP-compatible agent)              │
│  • SKILL.md (any LLM that can read a guide)         │
├─────────────────────────────────────────────────────┤
│  Layer 2: MCP Server (mcp_server.py)                │
│  Wraps the core script as a callable tool           │
│  Works with: Claude Code, Cursor, Windsurf,         │
│  Continue.dev, any MCP-compatible client            │
├─────────────────────────────────────────────────────┤
│  Layer 1: Core Script (my-skill-core.py)            │
│  The actual work. No agent dependencies.            │
│  Pure Python (or bash). JSON in/out.                │
│  Runnable standalone as a CLI tool.                 │
└─────────────────────────────────────────────────────┘
```

**Layer 1 is the foundation.** It must work without any agent present. Every other layer just calls it.

**Layer 2 makes it universal.** Any MCP-compatible agent gets the skill for free once the server is registered — no agent-specific code needed.

**Layer 3 is the surface.** Different agents get different entry points, but they all call the same Layer 1 underneath.

---

## 3. Canonical File Structure

```
my-skill/
├── README.md                   # Quick start + installation + usage
├── SKILL.md                    # Agent-agnostic LLM workflow guide
├── my-skill-core.py            # Layer 1: core script, CLI, JSON I/O
├── mcp_server.py               # Layer 2: MCP server wrapping the core
├── requirements.txt            # Python dependencies
├── setup.sh                    # Unix/macOS installer
├── setup.ps1                   # Windows installer
├── .gitignore                  # Excludes .venv, __pycache__, secrets
└── agents/
    └── claude-code/
        └── my-skill.md         # Layer 3: Claude Code command template
```

**Naming convention:**
- Core script: `<skill-name>-core.py` or `<skill-name>-extract.py` / `<skill-name>-run.py`
- Keep names lowercase, hyphenated
- The skill name becomes the slash command: `my-skill.md` → `/my-skill`

---

## 4. Build the Core Script (Layer 1)

### Design principles

- **No agent imports.** The core script must run with `python3 my-skill-core.py` — no `mcp`, no `anthropic`, no agent SDK.
- **JSON stdout.** Always output a single JSON object to stdout. Errors go in the JSON too, not on stderr.
- **argparse.** Accept input via arguments. Document `--help`.
- **Explicit fallbacks.** If the best tool isn't installed, try the next one. Report which tool was used in the JSON.
- **Tool detection.** Check for dependencies at runtime; never assume. Report what's missing in `warnings`.

### Output schema (standardize this across all skills)

```python
{
  "status": "ok" | "error" | "warning",
  "tool": str,          # which implementation was used
  "result": <any>,      # the main output (string, dict, list)
  "warnings": [str],    # non-fatal issues
  "error": str | None,  # null on success
  "meta": {             # optional: timing, counts, source info
    "duration_ms": int,
    "source": str,
  }
}
```

### Template

```python
#!/usr/bin/env python3
"""
my-skill-core.py — one-line description.

Usage: python3 my-skill-core.py <input> [--option value]
Output: JSON to stdout
"""
import sys, json, argparse, shutil

def check_tools() -> dict:
    tools = {}
    for name, check in [
        ("preferred-lib", lambda: __import__("preferred_lib")),
    ]:
        try: check(); tools[name] = True
        except ImportError: tools[name] = False
    tools["cli-tool"] = shutil.which("cli-tool") is not None
    return tools

def run(input_path: str, options: dict) -> dict:
    tools = check_tools()
    warnings = []

    # Try best tool first, fall back
    if tools["preferred-lib"]:
        result = run_with_preferred(input_path)
        tool_used = "preferred-lib"
    elif tools["cli-tool"]:
        result = run_with_cli(input_path)
        tool_used = "cli-tool"
    else:
        warnings.append("No tools available. Install preferred-lib: pip install preferred-lib")
        return {"status": "error", "tool": "none", "result": None,
                "warnings": warnings, "error": "No tools available"}

    return {"status": "ok", "tool": tool_used, "result": result,
            "warnings": warnings, "error": None}

def main():
    parser = argparse.ArgumentParser(description="my-skill-core: one-line description")
    parser.add_argument("input", help="Input file or value")
    parser.add_argument("--option", default="default", help="Some option")
    args = parser.parse_args()

    output = run(args.input, {"option": args.option})
    print(json.dumps(output, ensure_ascii=False))

if __name__ == "__main__":
    main()
```

---

## 5. Build the MCP Server (Layer 2)

The MCP server is a thin wrapper. It calls the core script via `subprocess` so that:
1. The core script's Python environment is isolated
2. The MCP server can be updated without touching the core
3. The core still works standalone

```python
#!/usr/bin/env python3
"""mcp_server.py — MCP server for my-skill."""
import json, os, subprocess, sys
from mcp.server.fastmcp import FastMCP

CORE_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "my-skill-core.py")
mcp = FastMCP("my-skill", version="1.0.0", description="One-line description.")

def _run_core(*args) -> dict:
    r = subprocess.run(
        [sys.executable, CORE_SCRIPT, *args],
        capture_output=True, text=True
    )
    if not r.stdout.strip():
        return {"status": "error", "error": r.stderr.strip() or "No output"}
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        return {"status": "error", "error": f"Bad output: {r.stdout[:200]}"}

@mcp.tool()
def my_skill_action(input_value: str) -> dict:
    """
    One clear sentence describing what this tool does and when to use it.
    Include: what it accepts, what it returns, any caveats.
    """
    return _run_core(input_value)

if __name__ == "__main__":
    mcp.run()
```

### Tool docstrings matter

The docstring on each `@mcp.tool()` function is what the agent sees when deciding whether to call it. Write it like a function contract:
- What it accepts (types, format, constraints)
- What it returns
- When to use it vs. a different tool

### Naming tools

- Use `snake_case` for tool function names
- Be specific: `extract_pdf_text` not `process_file`
- If exposing multiple tools, group by noun: `pdf_extract`, `pdf_detect_type`, not `extract` and `detect`

---

## 6. Write the Skill Guide (SKILL.md)

`SKILL.md` is the fallback for any agent that can't use MCP. It's also the source of truth for how the skill works. Write it so that an LLM reading it cold can execute the full workflow correctly.

### agentskills spec conformance (required)

The [agentskills open format](https://github.com/agentskills/agentskills) requires every `SKILL.md` to begin with YAML frontmatter:

```yaml
---
name: my-skill          # must match the directory name exactly; lowercase, hyphens, max 64 chars
description: "..."      # routing key for progressive disclosure; max 1024 chars
license: Apache-2.0     # optional
compatibility: "..."    # optional; environment requirements, max 500 chars
---
```

**Name rule**: `name` must equal the directory name. Directory `pdf-skill/` → `name: pdf-skill`. This is validated by `skills-ref validate`.

Run `skills-ref validate ./my-skill` after writing SKILL.md to confirm conformance.

### Required sections

```markdown
# skill-name: One-Line Description

## What This Skill Does
[2–3 sentences. Input → process → output. What problems it solves.]

## Core Script
[The exact command to run, with example output]

## Workflow
[Numbered steps. Be explicit. Include decision points.]

## Output Format
[Exact schema or template the output should follow]

## Dependencies
[Table: tool | purpose | install command]

## MCP Integration
[The JSON snippet to add to an MCP config]
```

### Writing the workflow section

Be specific enough that the LLM makes the same decisions every time:

```markdown
## Workflow

1. Receive `<input>` from the user
2. If `<input>` is a URL, download it: `curl -L -o /tmp/input.ext "url"`
3. Run: `python3 my-skill-core.py /tmp/input.ext`
4. If `result.status == "error"`, report the error and stop
5. If `result.warnings` is non-empty, surface them to the user
6. [Transform result.result into the desired output format]
7. [Save / return / update index]
8. [QA check]
```

---

## 7. Write the Agent Command File (agents/claude-code/my-skill.md)

This file becomes a Claude Code slash command after setup.sh installs it to `~/.claude/commands/`.

### Frontmatter (required)

```yaml
---
name: my-skill
description: "Trigger description — written so Claude Code's skill router can decide when
  to invoke this. Include: action verbs, file types, domain nouns, and common phrasings
  a user might type. Example: 'Use this whenever the user mentions converting, extracting,
  or processing a .xyz file, or says convert/export/transform.'"
---
```

The description is the **routing key**. It must be specific enough to trigger on the right requests without false-positives.

### Template placeholders

Use `VENV_PYTHON` and `CORE_SCRIPT` as placeholders in the command file. `setup.sh` substitutes them with the actual paths at install time via `sed`:

```bash
sed "s|VENV_PYTHON|$PYTHON|g; s|CORE_SCRIPT|$REPO_DIR/my-skill-core.py|g" \
  "$REPO_DIR/agents/claude-code/my-skill.md" > "$CLAUDE_CMD_DIR/my-skill.md"
```

This makes the repo portable — no hardcoded paths in version control.

---

## 8. Write the Setup Scripts

### setup.sh (Unix/macOS)

The setup script does exactly four things, in order:

1. **Install system dependencies** (brew / apt / dnf — detect the platform)
2. **Create a Python venv** inside the repo at `.venv/` (use `uv` if available, else `python3 -m venv`)
3. **Install Python dependencies** from `requirements.txt` into the venv
4. **Install agent-specific files** (copy the processed command template to `~/.claude/commands/`)

Print the MCP config snippet at the end so the user can copy-paste it.

### Key patterns

```bash
# Platform detection
case "$(uname -s)" in
  Darwin) brew install <pkg> ;;
  Linux)  sudo apt-get install -y <pkg> ;;   # or dnf/pacman
esac

# Use uv if available, else pip
if command -v uv &>/dev/null; then
  uv venv .venv && uv pip install -r requirements.txt --python .venv/bin/python3
else
  python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
fi

# Substitute paths into agent command file
sed "s|VENV_PYTHON|$PYTHON|g; s|CORE_SCRIPT|$REPO_DIR/...|g" \
  agents/claude-code/my-skill.md > ~/.claude/commands/my-skill.md
```

### setup.ps1 (Windows)

Mirror the same four steps using PowerShell syntax:
- `winget install <pkg>` or `choco install <pkg>` for system deps
- `python -m venv .venv` → `.venv\Scripts\pip.exe install -r requirements.txt`
- String replacement via `-replace` on the command template

---

## 9. Write requirements.txt

```
# Core skill dependencies
some-library>=1.0.0
another-library>=2.3.0

# MCP server
mcp>=1.0.0
```

Pin minimum versions (`>=`), not exact versions (`==`), for portability. Use exact pins only when a specific version is required for a known compatibility reason.

---

## 10. Write .gitignore

```gitignore
.venv/
__pycache__/
*.pyc
*.egg-info/
dist/
build/
.DS_Store

# Exclude test fixtures if they contain sensitive data
tests/fixtures/sensitive*

# Keep sample/test files if needed for CI
!tests/samples/*.pdf
```

The `.venv/` exclusion is critical — the venv is machine-specific and always rebuilt by `setup.sh`.

---

## 11. Initialize the Git Repo

```bash
cd my-skill/
git init
git add -A
git commit -m "Initial commit: my-skill v1.0

One-line description of what the skill does.

Three surfaces: /my-skill Claude Code command, MCP server, CLI.
Supports macOS, Linux, Windows via setup.sh / setup.ps1."

# Push to remote
git remote add origin https://github.com/your-org/my-skill
git push -u origin main
```

---

## 12. Install on a New Machine

```bash
git clone https://github.com/your-org/my-skill
cd my-skill
./setup.sh
```

That's the entire install process. No other steps.

---

## 13. Register the MCP Server

After setup, add the MCP config snippet (printed by `setup.sh`) to your agent's config:

### Claude Code
`~/.claude.json`:
```json
{
  "mcpServers": {
    "my-skill": {
      "command": "/path/to/my-skill/.venv/bin/python3",
      "args": ["/path/to/my-skill/mcp_server.py"]
    }
  }
}
```

### Cursor
`.cursor/mcp.json` (project-level) or `~/.cursor/mcp.json` (global):
```json
{
  "mcpServers": {
    "my-skill": {
      "command": "/path/to/my-skill/.venv/bin/python3",
      "args": ["/path/to/my-skill/mcp_server.py"]
    }
  }
}
```

### Other MCP clients
The config structure is identical across all MCP clients. Only the file location differs. Check your agent's docs for the MCP config path.

---

## 14. The Complete Checklist

Use this when creating a new skill:

### Core script
- [ ] Runs standalone: `python3 my-skill-core.py --help` works with no agent present
- [ ] Outputs valid JSON to stdout on every code path (including errors)
- [ ] Includes tool detection and explicit fallback chain
- [ ] Reports which tool was used in the output
- [ ] Has a `warnings` array for non-fatal issues

### MCP server
- [ ] Calls core script via `subprocess` (not by importing it)
- [ ] Uses `sys.executable` so it runs in the same venv
- [ ] Tool docstrings describe inputs, outputs, and when to use the tool
- [ ] `if __name__ == "__main__": mcp.run()` at the bottom

### SKILL.md
- [ ] YAML frontmatter present with `name` and `description` fields
- [ ] `name` matches the directory name exactly (agentskills spec requirement)
- [ ] `description` is under 1024 characters
- [ ] `skills-ref validate ./my-skill` passes with no errors
- [ ] Workflow steps are specific enough to produce consistent output
- [ ] Output format is documented with an exact template or schema
- [ ] Dependencies table is complete with install commands
- [ ] MCP config snippet is included

### agents/claude-code/my-skill.md
- [ ] YAML frontmatter has `name` and `description`
- [ ] Description is specific enough to route correctly, not too broad
- [ ] Uses `VENV_PYTHON` and `CORE_SCRIPT` placeholders (not hardcoded paths)
- [ ] QA checklist at the bottom

### Setup scripts
- [ ] `setup.sh` runs cleanly on macOS and Linux
- [ ] `setup.ps1` covers Windows
- [ ] Both detect uv vs pip
- [ ] Platform-specific system deps handled (brew / apt / dnf / winget / choco)
- [ ] MCP config snippet printed at the end
- [ ] Smoke test runs after install
- [ ] `skills-ref validate` called (with graceful skip if not installed)

### Repo
- [ ] `.venv/` is in `.gitignore`
- [ ] `requirements.txt` uses `>=` pins
- [ ] `README.md` has a one-command Quick Start
- [ ] `git init` + first commit done

---

## 15. Reference Implementation

The `pdf-skill` repo in this directory is the canonical example of this pattern:

| File | What it demonstrates |
|------|---------------------|
| `pdf-extract.py` | Core script: tool detection, fallback chain, JSON output |
| `mcp_server.py` | MCP server: subprocess wrapping, two tools, error handling |
| `agents/claude-code/pdf.md` | Command template: frontmatter routing, VENV_PYTHON placeholder |
| `setup.sh` | Cross-platform install: brew/apt detection, uv/pip, sed substitution |
| `setup.ps1` | Windows mirror of setup.sh |
| `SKILL.md` | Agent-agnostic guide: workflow, output format, MCP snippet |

When in doubt, copy from `pdf-skill` and adapt.
