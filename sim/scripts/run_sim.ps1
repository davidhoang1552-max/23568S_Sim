param(
    [switch]$Autonomous,
    [switch]$Keyboard,
    [int]$DurationMs = 3000,
    [string]$Log
)

$ErrorActionPreference = 'Stop'
$Sim = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Sim '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python)) {
    throw 'sim/.venv missing; run sim\scripts\bootstrap.ps1'
}

$Args = @((Join-Path $Sim 'host\session.py'), '--duration-ms', $DurationMs)
if ($Autonomous) { $Args += '--autonomous' }
if ($Keyboard) { $Args += '--keyboard' }
if ($Log) { $Args += @('--log', $Log) }

& $Python @Args
exit $LASTEXITCODE
