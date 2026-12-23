param(
    [ValidateSet('hygiene', 'fast', 'task', 'milestone')]
    [string]$Gate = 'fast'
)

$ErrorActionPreference = 'Stop'
$Sim = Split-Path -Parent $PSScriptRoot
$Root = Split-Path -Parent $Sim
$VenvPython = Join-Path $Sim '.venv\Scripts\python.exe'
$Exe = Join-Path $Sim 'build\brain\sim_brain.exe'
$HashFile = Join-Path $Sim 'build\brain\sim_brain.sha256'
$ArtifactDir = Join-Path $Sim '.artifacts\gates'
$Lock = Get-Content -LiteralPath (Join-Path $Sim 'config\source.lock.json') -Raw | ConvertFrom-Json
$Robot = Join-Path $Sim '.cache\robot-src'

function Assert-Exit {
    param([string]$What)
    if ($LASTEXITCODE -ne 0) {
        throw "$What failed with exit code $LASTEXITCODE"
    }
}

$HygieneChecks = @(
    @{
        Name = 'robot_pin'
        Action = {
            $head = (& git -C $Robot rev-parse HEAD 2>$null)
            Assert-Exit 'git rev-parse robot HEAD'
            $head = ($head | Out-String).Trim()
            if ($head -ne $Lock.robot.commit) {
                throw "robot cache HEAD $head does not match pinned $($Lock.robot.commit)"
            }
            $dirty = (& git -C $Robot status --porcelain 2>$null)
            Assert-Exit 'git status robot cache'
            if ($dirty) {
                throw "robot cache has local changes: $dirty"
            }
            Write-Output "robot_pin=$head clean"
        }
    },
    @{
        Name = 'outside_sim'
        Action = {
            $rootEntries = @(Get-ChildItem -LiteralPath $Root -Force | Where-Object { $_.Name -ne '.git' } | ForEach-Object { $_.Name })
            if ($rootEntries.Count -ne 1 -or $rootEntries[0] -ne 'sim') {
                throw "repository root must contain only sim/ and .git, found: $($rootEntries -join ', ')"
            }
            $status = @(& git -C $Root status --porcelain --untracked-files=all 2>$null)
            Assert-Exit 'git status simulator repo'
            foreach ($line in $status) {
                if (-not $line) { continue }
                $payload = $line.Substring(3).Trim('"')
                $paths = @($payload -split ' -> ')
                foreach ($p in $paths) {
                    if (-not $p.StartsWith('sim/')) {
                        throw "change outside sim/: $line"
                    }
                }
            }
            Write-Output "outside_sim=none entries=$($status.Count)"
        }
    },
    @{
        Name = 'comment_policy'
        Action = {
            if (-not (Test-Path -LiteralPath $VenvPython)) {
                throw 'sim/.venv missing; run sim\scripts\bootstrap.ps1'
            }
            & $VenvPython (Join-Path $Sim 'tools\policy\check_comments.py')
            Assert-Exit 'comment policy'
        }
    },
    @{
        Name = 'config_check'
        Action = {
            if (-not (Test-Path -LiteralPath $VenvPython)) {
                throw 'sim/.venv missing; run sim\scripts\bootstrap.ps1'
            }
            & $VenvPython (Join-Path $Sim 'tools\policy\check_config.py')
            Assert-Exit 'config check'
        }
    }
)

$FastChecks = @(
    @{
        Name = 'build_brain'
        Action = {
            & (Join-Path $Sim 'scripts\build_brain.ps1')
            Assert-Exit 'build_brain'
        }
    },
    @{
        Name = 'brain_smoke'
        Action = {
            if (-not (Test-Path -LiteralPath $Exe)) {
                throw "missing $Exe"
            }
            $output = @(& $Exe)
            Assert-Exit 'sim_brain smoke'
            $text = ($output | Out-String).Trim()
            if (-not $text) {
                throw 'sim_brain produced no output'
            }
            Write-Output "smoke=$text"
        }
    },
    @{
        Name = 'unit_tests'
        Action = {
            & $VenvPython -m pytest (Join-Path $Sim 'tests') -q -p no:cacheprovider
            Assert-Exit 'pytest'
        }
    }
)

$TaskChecks = @(
    @{
        Name = 'build_brain_clean'
        Action = {
            & (Join-Path $Sim 'scripts\build_brain.ps1') -Clean
            Assert-Exit 'build_brain -Clean'
        }
    },
    @{
        Name = 'binary_hash'
        Action = {
            if (-not (Test-Path -LiteralPath $HashFile)) {
                throw "missing $HashFile"
            }
            $recorded = (Get-Content -LiteralPath $HashFile -Raw).Trim().ToLowerInvariant()
            if ($recorded -notmatch '^[0-9a-f]{64}$') {
                throw "recorded hash is malformed: $recorded"
            }
            $actual = (Get-FileHash -LiteralPath $Exe -Algorithm SHA256).Hash.ToLowerInvariant()
            if ($actual -ne $recorded) {
                throw "binary hash mismatch recorded=$recorded actual=$actual"
            }
            Write-Output "sha256=$actual"
        }
    },
    @{
        Name = 'brain_determinism'
        Action = {
            $baseline = $null
            for ($i = 1; $i -le 3; $i++) {
                $output = @(& $Exe)
                Assert-Exit "sim_brain run $i"
                $text = ($output | Out-String).Trim()
                if ($null -eq $baseline) {
                    $baseline = $text
                } elseif ($text -ne $baseline) {
                    throw "sim_brain output differs on run $i"
                }
            }
            Write-Output "runs=3 identical=$($baseline -replace '\s+', ' ')"
        }
    },
    @{
        Name = 'unit_tests'
        Action = {
            & $VenvPython -m pytest (Join-Path $Sim 'tests') -q -p no:cacheprovider
            Assert-Exit 'pytest'
        }
    }
)

$Checks = @()
if ($Gate -eq 'hygiene') {
    $Checks = $HygieneChecks
} elseif ($Gate -eq 'fast') {
    $Checks = $HygieneChecks + $FastChecks
} else {
    $Checks = $HygieneChecks + $TaskChecks
}

$Results = New-Object System.Collections.ArrayList
$Failed = $null
$FailureOutput = @()
$GatePass = $true

foreach ($Check in $Checks) {
    $global:LASTEXITCODE = 0
    $checkOutput = @()
    $passed = $true
    try {
        $checkOutput = @(& $Check.Action 2>&1 | ForEach-Object { "$_" })
        if ($LASTEXITCODE -ne 0) {
            throw "native exit code $LASTEXITCODE"
        }
    } catch {
        $passed = $false
        $checkOutput += "ERROR: $($_.Exception.Message)"
        if ($LASTEXITCODE -ne 0) {
            $code = $LASTEXITCODE
        } else {
            $code = 1
        }
    }
    if ($passed) {
        $code = 0
    }
    [void]$Results.Add([ordered]@{
        name = $Check.Name
        pass = $passed
        exit_code = $code
    })
    if ($passed) {
        Write-Output "PASS $($Check.Name)"
    } else {
        Write-Output "FAIL $($Check.Name)"
        $Failed = $Check.Name
        $FailureOutput = @($checkOutput | Select-Object -Last 25)
        $FailureOutput | ForEach-Object { Write-Output "  $_" }
        $GatePass = $false
        break
    }
}

New-Item -ItemType Directory -Force -Path $ArtifactDir | Out-Null
$Report = [ordered]@{
    gate = $Gate
    pass = $GatePass
    checks = $Results
    failed_check = $Failed
    output_tail = $FailureOutput
}
$ReportPath = Join-Path $ArtifactDir "$Gate.json"
$Report | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $ReportPath -Encoding utf8
Write-Output "gate=$Gate pass=$GatePass report=$ReportPath"
if (-not $GatePass) {
    exit 1
}
exit 0
