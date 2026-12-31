param(
    [switch]$Autonomous,
    [switch]$Keyboard,
    [switch]$View,
    [switch]$Match,
    [switch]$NoAutonPeriod,
    [switch]$InfiniteTime,
    [int]$AutonMs,
    [int]$DriverMs,
    [double]$HeadingOffsetDeg,
    [string]$Preset,
    [string]$Auton,
    [int]$DurationMs = 0,
    [string]$Log,
    [string]$Telemetry,
    [switch]$Gamepad,
    [string]$Controls,
    [ValidateSet('field', 'top', 'robot', 'free')]
    [string]$Camera,
    [switch]$NoHud
)

$ErrorActionPreference = 'Stop'
$Sim = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Sim '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python)) {
    throw 'sim/.venv missing; run sim\scripts\bootstrap.ps1'
}

$SessionArgs = @((Join-Path $Sim 'host\session.py'))
if ($DurationMs -gt 0) { $SessionArgs += @('--duration-ms', $DurationMs) }
if ($Autonomous) { $SessionArgs += '--autonomous' }
if ($Keyboard) { $SessionArgs += '--keyboard' }
if ($View) { $SessionArgs += '--view' }
if ($Match) { $SessionArgs += '--match' }
if ($NoAutonPeriod) { $SessionArgs += '--no-autonomous-period' }
if ($InfiniteTime) { $SessionArgs += '--infinite-time' }
if ($PSBoundParameters.ContainsKey('AutonMs')) { $SessionArgs += @('--auton-ms', $AutonMs) }
if ($PSBoundParameters.ContainsKey('DriverMs')) { $SessionArgs += @('--driver-ms', $DriverMs) }
if ($PSBoundParameters.ContainsKey('HeadingOffsetDeg')) { $SessionArgs += @('--heading-offset-deg', $HeadingOffsetDeg) }
if ($Preset) { $SessionArgs += @('--preset', $Preset) }
if ($Auton) { $SessionArgs += @('--auton', $Auton) }
if ($Log) { $SessionArgs += @('--log', $Log) }
if ($Telemetry) { $SessionArgs += @('--telemetry', $Telemetry) }
if ($Gamepad) { $SessionArgs += '--gamepad' }
if ($Controls) { $SessionArgs += @('--controls', $Controls) }
if ($Camera) { $SessionArgs += @('--camera', $Camera) }
if ($NoHud) { $SessionArgs += '--no-hud' }

& $Python @SessionArgs
exit $LASTEXITCODE
