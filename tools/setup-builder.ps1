param([string]$CairoBin = "C:\msys64\ucrt64\bin")
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Python)) {
    & py -3 -m venv (Join-Path $Root ".venv")
    if ($LASTEXITCODE -ne 0) { throw "Install Python 3.10+ for Windows, including the py launcher." }
}
& $Python -c "import sys; assert sys.version_info >= (3, 10), 'Python 3.10+ is required'"
if ($LASTEXITCODE -ne 0) { throw "Python 3.10+ is required." }
& $Python -m pip install -r (Join-Path $Root "requirements-builder.txt")
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }
if (-not (Test-Path -LiteralPath (Join-Path $CairoBin "libcairo-2.dll"))) {
    throw "Cairo DLL missing. Install MSYS2 UCRT64 Cairo as described in docs/builder.md, then run setup again."
}
$CairoBin = (Resolve-Path -LiteralPath $CairoBin).Path
$env:PATH = $CairoBin + [System.IO.Path]::PathSeparator + $env:PATH
$env:CAIROCFFI_DLL_DIRECTORIES = $CairoBin
& $Python -c "import cairosvg, cairocffi; print('Cairo ' + cairocffi.cairo_version_string())"
if ($LASTEXITCODE -ne 0) { throw "Cairo or its dependent DLLs could not be loaded from $CairoBin" }
[System.IO.File]::WriteAllText((Join-Path $Root ".venv\id52-cairo-path.txt"), $CairoBin, [System.Text.UTF8Encoding]::new($false))
Write-Host "Setup complete. Run builder.cmd and open the printed loopback address."
