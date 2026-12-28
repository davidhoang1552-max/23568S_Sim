param(
    [string]$Preset = 'full_match',
    [int]$DurationMs = 15000,
    [string]$LogDir
)

$ErrorActionPreference = 'Stop'
$Sim = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Sim '.venv\Scripts\python.exe'
$Brain = Join-Path $Sim 'build\brain\sim_brain.exe'
$Session = Join-Path $Sim 'host\session.py'
if (-not (Test-Path -LiteralPath $Python)) {
    throw 'sim/.venv missing; run sim\scripts\bootstrap.ps1'
}
if (-not (Test-Path -LiteralPath $Brain)) {
    throw "sim_brain.exe missing at $Brain; run sim\scripts\build_brain.ps1 (requires MSVC Build Tools with the C++ workload)"
}
if (-not $LogDir) {
    $LogDir = Join-Path $Sim '.artifacts\runs'
}
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

$Autons = @(
    'goalRushRed',
    'goalRushRedV2',
    'goalRushBlue',
    'goalRushBlueV2',
    'programming_skills',
    'rushRedStraightV2',
    'rushBlueStraight',
    'rushBlueStraightV2'
)

$failures = @()
foreach ($auton in $Autons) {
    $log = Join-Path $LogDir "auton_$auton.jsonl"
    Write-Host "=== auton=$auton preset=$Preset duration=$DurationMs ==="
    & $Python $Session --brain $Brain --auton $auton --preset $Preset --duration-ms $DurationMs --log $log
    if ($LASTEXITCODE -ne 0) {
        $failures += $auton
        Write-Host "FAIL $auton (exit $LASTEXITCODE)"
    } else {
        Write-Host "PASS $auton"
    }
}
if ($failures.Count -gt 0) {
    throw "auton runs failed: $($failures -join ', ')"
}
Write-Host "all $($Autons.Count) autons completed on preset $Preset"