$ErrorActionPreference = 'Stop'
$Sim = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Sim '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python)) {
    throw 'sim/.venv missing; run sim\scripts\bootstrap.ps1'
}

& $Python (Join-Path $Sim 'tools\assets\generate.py')
exit $LASTEXITCODE