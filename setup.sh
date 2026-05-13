#!/usr/bin/env bash
# setup.sh — install pdf-skill on macOS or Linux
# Usage: ./setup.sh [--claude-code] [--mcp-only]
set -e

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLAUDE_CMD_DIR="$HOME/.claude/commands"
FLAGS_CLAUDE_CODE=false
FLAGS_MCP_ONLY=false

for arg in "$@"; do
  case $arg in
    --claude-code) FLAGS_CLAUDE_CODE=true ;;
    --mcp-only)    FLAGS_MCP_ONLY=true ;;
  esac
done

echo "==> pdf-skill setup"
echo "    Repo: $REPO_DIR"
echo "    Platform: $(uname -s)"
echo ""

# ── 1. System dependencies ────────────────────────────────────────────────────
echo "--> Installing system dependencies"

install_tesseract() {
  if command -v tesseract &>/dev/null; then
    echo "    tesseract already installed ($(tesseract --version 2>&1 | head -1))"
    return
  fi
  case "$(uname -s)" in
    Darwin)
      if command -v brew &>/dev/null; then
        brew install tesseract
      else
        echo "    [SKIP] Homebrew not found. Install from: https://brew.sh"
        echo "    Then run: brew install tesseract"
      fi
      ;;
    Linux)
      if command -v apt-get &>/dev/null; then
        sudo apt-get install -y tesseract-ocr poppler-utils
      elif command -v dnf &>/dev/null; then
        sudo dnf install -y tesseract poppler-utils
      elif command -v pacman &>/dev/null; then
        sudo pacman -S --noconfirm tesseract poppler
      else
        echo "    [SKIP] Unknown package manager. Install tesseract and poppler manually."
      fi
      ;;
    *)
      echo "    [SKIP] Unsupported OS for auto-install. Install tesseract manually."
      ;;
  esac
}

install_pdftotext() {
  if command -v pdftotext &>/dev/null; then
    echo "    pdftotext already installed"
    return
  fi
  case "$(uname -s)" in
    Darwin)  command -v brew &>/dev/null && brew install poppler || true ;;
    Linux)   command -v apt-get &>/dev/null && sudo apt-get install -y poppler-utils || true ;;
  esac
}

install_tesseract
install_pdftotext

# ── 2. Python venv ────────────────────────────────────────────────────────────
echo ""
echo "--> Setting up Python virtual environment"

VENV_DIR="$REPO_DIR/.venv"

if command -v uv &>/dev/null; then
  echo "    Using uv"
  uv venv "$VENV_DIR" --python 3.11 2>/dev/null || uv venv "$VENV_DIR"
  uv pip install -r "$REPO_DIR/requirements.txt" --python "$VENV_DIR/bin/python3"
else
  echo "    Using python3 + pip"
  python3 -m venv "$VENV_DIR"
  "$VENV_DIR/bin/pip" install --upgrade pip -q
  "$VENV_DIR/bin/pip" install -r "$REPO_DIR/requirements.txt" -q
fi

echo "    venv: $VENV_DIR"
PYTHON="$VENV_DIR/bin/python3"

# ── 3. Smoke test ─────────────────────────────────────────────────────────────
echo ""
echo "--> Verifying extraction tools"
"$PYTHON" - <<'EOF'
import sys
results = {}
for mod in ["markitdown", "pdfplumber", "mcp"]:
    try:
        __import__(mod)
        results[mod] = "✓"
    except ImportError:
        results[mod] = "✗ (not installed)"
import shutil
for cmd in ["pdftotext", "pdfimages", "tesseract"]:
    results[cmd] = "✓" if shutil.which(cmd) else "✗ (not found in PATH)"
for k, v in results.items():
    print(f"    {k:<15} {v}")
EOF

# ── 4. Claude Code command (optional) ────────────────────────────────────────
if [[ "$FLAGS_CLAUDE_CODE" == "true" ]] || [[ "$FLAGS_MCP_ONLY" == "false" ]]; then
  echo ""
  echo "--> Installing Claude Code global command"
  mkdir -p "$CLAUDE_CMD_DIR"

  # Write the command file with the correct venv path baked in
  sed "s|VENV_PYTHON|$PYTHON|g; s|EXTRACT_SCRIPT|$REPO_DIR/pdf-extract.py|g" \
    "$REPO_DIR/agents/claude-code/pdf.md" > "$CLAUDE_CMD_DIR/pdf.md"

  echo "    Installed: $CLAUDE_CMD_DIR/pdf.md"
  echo "    /pdf is now available in Claude Code"
fi

# ── 5. Validate against agentskills spec ─────────────────────────────────────
echo ""
echo "--> Validating skill format (agentskills spec)"
if command -v skills-ref &>/dev/null; then
  skills-ref validate "$REPO_DIR" && echo "    SKILL.md: valid" || echo "    Warning: validation errors above"
else
  echo "    (skills-ref not installed — skipping)"
  echo "    To validate: uv tool install skills-ref && skills-ref validate ."
fi

# ── 6. MCP config hint ────────────────────────────────────────────────────────
echo ""
echo "--> MCP server ready"
echo "    To register with any MCP client, add to your MCP config:"
echo ""
echo '    "pdf-skill": {'
echo "      \"command\": \"$PYTHON\","
echo "      \"args\": [\"$REPO_DIR/mcp_server.py\"]"
echo '    }'
echo ""
echo "    Claude Code: ~/.claude.json  →  mcpServers section"
echo "    Cursor:      .cursor/mcp.json"
echo "    Other:       see your agent's MCP configuration docs"
echo ""
echo "==> Done."
