$ErrorActionPreference = 'Stop'
$Sim = Split-Path -Parent $PSScriptRoot
$Root = Split-Path -Parent $Sim
$LockPath = Join-Path $Sim 'config\source.lock.json'
$Lock = Get-Content -LiteralPath $LockPath -Raw | ConvertFrom-Json

$Robot = Join-Path $Sim '.cache\robot-src'
$RobotUrl = $Lock.robot.url
$RobotCommit = $Lock.robot.commit
New-Item -ItemType Directory -Force -Path (Join-Path $Sim '.cache') | Out-Null

if (-not (Test-Path -LiteralPath (Join-Path $Robot '.git'))) {
    if (Test-Path -LiteralPath $Robot) {
        Remove-Item -LiteralPath $Robot -Recurse -Force
    }
    & git clone --no-checkout $RobotUrl $Robot
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to clone pinned robot repository from $RobotUrl"
    }
}

$Head = (& git -C $Robot rev-parse HEAD 2>$null).Trim()
if ($LASTEXITCODE -ne 0 -or $Head -ne $RobotCommit) {
    & git -C $Robot fetch --depth 1 origin $RobotCommit
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to fetch pinned robot commit $RobotCommit"
    }
    & git -C $Robot checkout --detach $RobotCommit
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to check out pinned robot commit $RobotCommit"
    }
    $Head = (& git -C $Robot rev-parse HEAD).Trim()
}
if ($Head -ne $RobotCommit) {
    throw "Robot cache is at $Head but source.lock.json requires $RobotCommit"
}
$Dirty = & git -C $Robot status --porcelain
if ($Dirty) {
    throw "Pinned robot cache has local modifications: $Dirty"
}

$Vendor = Join-Path $Sim 'vendor\EZ-Template'
$VendorVersion = (Get-Content -LiteralPath (Join-Path $Vendor 'version') -Raw).Trim()
$ExpectedVersion = $Lock.ez_template.tag.TrimStart('v')
if ($VendorVersion -ne $ExpectedVersion) {
    throw "Vendored EZ-Template version is $VendorVersion but source.lock.json requires $ExpectedVersion"
}
$VendorSources = Get-ChildItem -LiteralPath (Join-Path $Vendor 'src') -Filter *.cpp -File -Recurse
if ($VendorSources.Count -lt 1) {
    throw 'Vendored EZ-Template sources are missing.'
}

$Venv = Join-Path $Sim '.venv'
$VenvPython = Join-Path $Venv 'Scripts\python.exe'
$Requirements = Join-Path $Sim 'requirements.txt'
if (-not (Test-Path -LiteralPath $VenvPython)) {
    & python -m venv $Venv
    if ($LASTEXITCODE -ne 0) {
        throw 'Failed to create sim/.venv.'
    }
}

$RequirementsHash = (Get-FileHash -LiteralPath $Requirements -Algorithm SHA256).Hash
$Marker = Join-Path $Venv '.requirements.sha256'
$InstalledHash = if (Test-Path -LiteralPath $Marker) { (Get-Content -LiteralPath $Marker -Raw).Trim() } else { '' }
if ($InstalledHash -ne $RequirementsHash) {
    & $VenvPython -m pip install --disable-pip-version-check --requirement $Requirements
    if ($LASTEXITCODE -ne 0) {
        throw 'Failed to install pinned Python requirements into sim/.venv.'
    }
    Set-Content -LiteralPath $Marker -Value $RequirementsHash -Encoding ascii
}

$Vcvars = 'C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat'
if (-not (Test-Path -LiteralPath $Vcvars)) {
    $VsWhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (-not (Test-Path -LiteralPath $VsWhere)) {
        throw 'Visual Studio Build Tools with MSVC C++20 are required.'
    }
    $Install = & $VsWhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    $Vcvars = Join-Path $Install 'VC\Auxiliary\Build\vcvars64.bat'
}
if (-not (Test-Path -LiteralPath $Vcvars)) {
    throw 'MSVC vcvars64.bat not found.'
}

Write-Output "robot=$Head"
Write-Output "ez_template=$VendorVersion"
Write-Output "python=$(& $VenvPython --version)"
Write-Output "vcvars=$Vcvars"
Write-Output 'bootstrap=ok'
