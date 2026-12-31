param(
    [Parameter(Mandatory = $true)]
    [string]$Telemetry,
    [string]$Preset,
    [switch]$View,
    [int]$Stride = 0,
    [double]$Speed = 0
)

$ErrorActionPreference = 'Stop'
$Sim = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Sim '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python)) {
    throw 'sim/.venv missing; run sim\scripts\bootstrap.ps1'
}

$ReplayArgs = @((Join-Path $Sim 'host\telemetry.py'), $Telemetry)
if ($Preset) { $ReplayArgs += @('--preset', $Preset) }
if ($View) { $ReplayArgs += '--view' }
if ($Stride -gt 0) { $ReplayArgs += @('--stride', $Stride) }
if ($Speed -gt 0) { $ReplayArgs += @('--speed', $Speed) }

& $Python @ReplayArgs
exit $LASTEXITCODE
