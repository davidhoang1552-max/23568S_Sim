param(
    [Parameter(Mandatory = $true)]
    [string]$Sim,
    [Parameter(Mandatory = $true)]
    [string]$Real,
    [double]$HeadingTol = 0,
    [double]$ProximityTol = 0,
    [double]$HueTol = 0,
    [double]$PoseTol = 0,
    [double]$EncoderTol = 0,
    [int]$MaxDtMs = 0,
    [string]$Json
)

$ErrorActionPreference = 'Stop'
$SimDir = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $SimDir '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python)) {
    throw 'sim/.venv missing; run sim\scripts\bootstrap.ps1'
}

$CompareArgs = @((Join-Path $SimDir 'host\compare.py'), '--sim', $Sim, '--real', $Real)
if ($HeadingTol -gt 0) { $CompareArgs += @('--heading-tol', $HeadingTol) }
if ($ProximityTol -gt 0) { $CompareArgs += @('--proximity-tol', $ProximityTol) }
if ($HueTol -gt 0) { $CompareArgs += @('--hue-tol', $HueTol) }
if ($PoseTol -gt 0) { $CompareArgs += @('--pose-tol', $PoseTol) }
if ($EncoderTol -gt 0) { $CompareArgs += @('--encoder-tol', $EncoderTol) }
if ($MaxDtMs -gt 0) { $CompareArgs += @('--max-dt-ms', $MaxDtMs) }
if ($Json) { $CompareArgs += @('--json', $Json) }

& $Python @CompareArgs
exit $LASTEXITCODE
