param(
    [switch]$Autonomous,
    [switch]$Keyboard,
    [switch]$View,
    [string]$Preset,
    [string]$Auton,
    [int]$DurationMs = 3000,
    [string]$Log
)

$ErrorActionPreference = 'Stop'
$Sim = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Sim '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python)) {
    throw 'sim/.venv missing; run sim\scripts\bootstrap.ps1'
}

$SessionArgs = @((Join-Path $Sim 'host\session.py'), '--duration-ms', $DurationMs)
if ($Autonomous) { $SessionArgs += '--autonomous' }
if ($Keyboard) { $SessionArgs += '--keyboard' }
if ($View) { $SessionArgs += '--view' }
if ($Preset) { $SessionArgs += @('--preset', $Preset) }
if ($Auton) { $SessionArgs += @('--auton', $Auton) }
if ($Log) { $SessionArgs += @('--log', $Log) }

& $Python @SessionArgs
exit $LASTEXITCODE
