# setup.ps1 — install pdf-skill on Windows (PowerShell 5.1+)
# Usage: .\setup.ps1 [-ClaudeCode] [-McpOnly]
param(
  [switch]$ClaudeCode,
  [switch]$McpOnly
)

$ErrorActionPreference = "Stop"
$RepoDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ClaudeCmdDir = "$env:USERPROFILE\.claude\commands"

Write-Host "==> pdf-skill setup (Windows)"
Write-Host "    Repo: $RepoDir"
Write-Host ""

# ── 1. Check Python ───────────────────────────────────────────────────────────
Write-Host "--> Checking Python"
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
  Write-Error "Python not found. Install from https://python.org or via winget: winget install Python.Python.3.11"
  exit 1
}
Write-Host "    Found: $($pythonCmd.Source)"

# ── 2. System dependencies ────────────────────────────────────────────────────
Write-Host ""
Write-Host "--> System dependencies"

# Check for tesseract
if (Get-Command tesseract -ErrorAction SilentlyContinue) {
  Write-Host "    tesseract: already installed"
} else {
  Write-Host "    tesseract: not found"
  if (Get-Command winget -ErrorAction SilentlyContinue) {
    Write-Host "    Installing via winget..."
    winget install UB-Mannheim.TesseractOCR --silent
  } elseif (Get-Command choco -ErrorAction SilentlyContinue) {
    choco install tesseract -y
  } else {
    Write-Host "    [MANUAL] Install Tesseract from: https://github.com/UB-Mannheim/tesseract/wiki"
    Write-Host "    Then add it to PATH."
  }
}

# Check for pdftotext (poppler)
if (Get-Command pdftotext -ErrorAction SilentlyContinue) {
  Write-Host "    pdftotext: already installed"
} else {
  Write-Host "    pdftotext: not found"
  if (Get-Command choco -ErrorAction SilentlyContinue) {
    choco install poppler -y
  } else {
    Write-Host "    [MANUAL] Install poppler from: https://github.com/oschwartz10612/poppler-windows/releases"
    Write-Host "    Then add the bin/ folder to PATH."
  }
}

# ── 3. Python venv ────────────────────────────────────────────────────────────
Write-Host ""
Write-Host "--> Setting up Python virtual environment"
$VenvDir = "$RepoDir\.venv"

$uvCmd = Get-Command uv -ErrorAction SilentlyContinue
if ($uvCmd) {
  Write-Host "    Using uv"
  & uv venv $VenvDir
  & uv pip install -r "$RepoDir\requirements.txt" --python "$VenvDir\Scripts\python.exe"
} else {
  Write-Host "    Using python venv + pip"
  & python -m venv $VenvDir
  & "$VenvDir\Scripts\pip.exe" install --upgrade pip -q
  & "$VenvDir\Scripts\pip.exe" install -r "$RepoDir\requirements.txt" -q
}

$Python = "$VenvDir\Scripts\python.exe"
Write-Host "    venv: $VenvDir"

# ── 4. Smoke test ─────────────────────────────────────────────────────────────
Write-Host ""
Write-Host "--> Verifying extraction tools"
& $Python -c @"
import shutil
checks = {}
for mod in ['markitdown', 'pdfplumber', 'mcp']:
    try: __import__(mod); checks[mod] = 'OK'
    except ImportError: checks[mod] = 'MISSING'
for cmd in ['pdftotext', 'pdfimages', 'tesseract']:
    checks[cmd] = 'OK' if shutil.which(cmd) else 'not in PATH'
for k, v in checks.items():
    print(f'    {k:<15} {v}')
"@

# ── 5. Claude Code command ────────────────────────────────────────────────────
if ($ClaudeCode -or (-not $McpOnly)) {
  Write-Host ""
  Write-Host "--> Installing Claude Code global command"
  New-Item -ItemType Directory -Force -Path $ClaudeCmdDir | Out-Null

  $PdfMd = Get-Content "$RepoDir\agents\claude-code\pdf.md" -Raw
  $PdfMd = $PdfMd -replace "VENV_PYTHON", $Python
  $PdfMd = $PdfMd -replace "EXTRACT_SCRIPT", "$RepoDir\pdf-extract.py"
  $PdfMd | Set-Content "$ClaudeCmdDir\pdf.md" -Encoding UTF8

  Write-Host "    Installed: $ClaudeCmdDir\pdf.md"
  Write-Host "    /pdf is now available in Claude Code"
}

# ── 6. MCP config hint ────────────────────────────────────────────────────────
Write-Host ""
Write-Host "--> MCP server ready"
Write-Host "    Add to your MCP config:"
Write-Host ""
Write-Host "    `"pdf-skill`": {"
Write-Host "      `"command`": `"$Python`","
Write-Host "      `"args`": [`"$RepoDir\mcp_server.py`"]"
Write-Host "    }"
Write-Host ""
Write-Host "    Claude Code: %USERPROFILE%\.claude.json  (mcpServers section)"
Write-Host "    Cursor:      .cursor\mcp.json"
Write-Host ""
Write-Host "==> Done."
