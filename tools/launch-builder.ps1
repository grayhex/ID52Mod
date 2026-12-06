param([int]$Port = 8765, [string]$OutputRoot = (Join-Path $env:LOCALAPPDATA "ID52Mod\builds"))
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) { throw "Run tools/setup-builder.ps1 first." }
$Config = Join-Path $Root ".venv\id52-cairo-path.txt"
if (-not $env:ID52_CAIRO_BIN -and (Test-Path $Config)) {
    $env:ID52_CAIRO_BIN = (Get-Content -Encoding UTF8 -Raw $Config).Trim()
}
& $Python (Join-Path $Root "tools\id52_builder.py") serve --output-root $OutputRoot --port $Port
exit $LASTEXITCODE
