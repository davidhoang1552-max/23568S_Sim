param(
    [string[]]$Path,
    [string]$Pattern,
    [int]$Workers = 0,
    [string]$Json,
    [string]$Markdown
)

$ErrorActionPreference = 'Stop'
$Sim = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Sim '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python)) {
    throw 'sim/.venv missing; run sim\scripts\bootstrap.ps1'
}

$ReportArgs = @((Join-Path $Sim 'host\report.py'))
if ($Path) { $ReportArgs += $Path }
if ($Pattern) { $ReportArgs += @('--pattern', $Pattern) }
if ($Workers -gt 0) { $ReportArgs += @('--workers', $Workers) }
if ($Json) { $ReportArgs += @('--json', $Json) }
if ($Markdown) { $ReportArgs += @('--markdown', $Markdown) }

& $Python @ReportArgs
exit $LASTEXITCODE
