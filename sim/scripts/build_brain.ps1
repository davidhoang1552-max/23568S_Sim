param(
    [switch]$Clean
)

$ErrorActionPreference = 'Stop'
$Sim = Split-Path -Parent $PSScriptRoot
$Root = Split-Path -Parent $Sim
$Robot = Join-Path $Sim '.cache\robot-src'
$ProsInclude = Join-Path $Sim '.cache\pros-include'
$EzSource = Join-Path $Sim 'vendor\EZ-Template'
$EzBuild = Join-Path $Sim '.cache\ez-build'
$BuildDir = Join-Path $Sim 'build\brain'
$ObjDir = Join-Path $BuildDir 'obj'
$Exe = Join-Path $BuildDir 'sim_brain.exe'
$CmdFile = Join-Path $BuildDir 'build.cmd'
$LogFile = Join-Path $BuildDir 'build.log'
$ManifestFile = Join-Path $BuildDir 'inputs.sha256'
$Rule = 'rule=incremental-v2'

if (-not (Test-Path -LiteralPath (Join-Path $Robot 'src\main.cpp'))) {
    throw "Pinned robot source missing at $Robot. Run sim\scripts\bootstrap.ps1 first."
}

$Vcvars = 'C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat'
if (-not (Test-Path -LiteralPath $Vcvars)) {
    $VsWhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (-not (Test-Path -LiteralPath $VsWhere)) {
        throw 'vswhere.exe not found; install Visual Studio 2022 Build Tools with the C++ workload.'
    }
    $Install = & $VsWhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if (-not $Install) {
        throw 'MSVC build tools not found.'
    }
    $Vcvars = Join-Path $Install 'VC\Auxiliary\Build\vcvars64.bat'
}

# critical: cl/link are invoked directly (no .cmd intermediary) so non-ASCII workspace paths survive PowerShell's wide-character argument passing; vcvars64.bat only works inside cmd.exe
$VcvarsEnv = & cmd.exe /d /c "call `"$Vcvars`" >nul 2>&1 && set"
if (-not $VcvarsEnv) {
    throw "vcvars64.bat produced no environment at $Vcvars"
}
foreach ($VcLine in $VcvarsEnv) {
    if ($VcLine -match '^([^=]+)=(.*)$') {
        Set-Item -Path "env:$($Matches[1])" -Value $Matches[2]
    }
}
if (-not (Get-Command cl.exe -ErrorAction SilentlyContinue)) {
    throw 'cl.exe not on PATH after vcvars import; install the Visual Studio 2022 C++ workload.'
}

if ($Clean -and (Test-Path -LiteralPath $BuildDir)) {
    Remove-Item -LiteralPath $BuildDir -Recurse -Force
}
New-Item -ItemType Directory -Force -Path $BuildDir | Out-Null
New-Item -ItemType Directory -Force -Path $ObjDir | Out-Null

if (Test-Path -LiteralPath $ProsInclude) {
    Remove-Item -LiteralPath $ProsInclude -Recurse -Force
}
Copy-Item -LiteralPath (Join-Path $Robot 'include') -Destination $ProsInclude -Recurse

$LlemuHeader = Join-Path $ProsInclude 'pros\llemu.h'
$LlemuText = [IO.File]::ReadAllText($LlemuHeader)
$LlemuWeak = 'bool __attribute__((weak)) lcd_print(int16_t line, const char* fmt, ...)  {'
if (-not $LlemuText.Contains($LlemuWeak)) {
    throw 'Expected weak lcd_print stub missing from pinned PROS header.'
}
$LlemuText = $LlemuText.Replace($LlemuWeak, 'inline bool lcd_print(int16_t line, const char* fmt, ...)  {')
[IO.File]::WriteAllText($LlemuHeader, $LlemuText, (New-Object Text.UTF8Encoding($false)))

$ScreenHeader = Join-Path $ProsInclude 'pros\screen.hpp'
$ScreenText = [IO.File]::ReadAllText($ScreenHeader)
$ScreenWeak = 'extern __attribute__((weak)) void lvgl_init() {}'
if (-not $ScreenText.Contains($ScreenWeak)) {
    throw 'Expected weak lvgl_init stub missing from pinned PROS header.'
}
$ScreenText = $ScreenText.Replace($ScreenWeak, 'inline void lvgl_init() {}')
[IO.File]::WriteAllText($ScreenHeader, $ScreenText, (New-Object Text.UTF8Encoding($false)))

if (Test-Path -LiteralPath $EzBuild) {
    Remove-Item -LiteralPath $EzBuild -Recurse -Force
}
Copy-Item -LiteralPath $EzSource -Destination $EzBuild -Recurse

$PidTasks = Join-Path $EzBuild 'src\EZ-Template\drive\pid_tasks.cpp'
$PatchSource = 'case TURN ... TURN_TO_POINT:'
$PatchTarget = "case TURN:`n      case TURN_TO_POINT:"
$PidText = [IO.File]::ReadAllText($PidTasks)
if (-not $PidText.Contains($PatchSource)) {
    throw 'Expected GCC range-case pattern missing from vendored EZ-Template source.'
}
$PidText = $PidText.Replace($PatchSource, $PatchTarget)
[IO.File]::WriteAllText($PidTasks, $PidText, (New-Object Text.UTF8Encoding($false)))

$Sources = @()
$Sources += Get-ChildItem -LiteralPath (Join-Path $Robot 'src') -Filter *.cpp -File | Sort-Object Name | ForEach-Object { $_.FullName }
$Sources += Get-ChildItem -LiteralPath (Join-Path $EzBuild 'src') -Filter *.cpp -File -Recurse | Sort-Object FullName | ForEach-Object { $_.FullName }
$Sources += Get-ChildItem -LiteralPath (Join-Path $Sim 'pros_mock\src') -Filter *.cpp -File | Sort-Object Name | ForEach-Object { $_.FullName }
$Sources += Get-ChildItem -LiteralPath (Join-Path $Sim 'brain') -Filter *.cpp -File | Sort-Object Name | ForEach-Object { $_.FullName }

$Names = $Sources | ForEach-Object { [IO.Path]::GetFileNameWithoutExtension($_) }
$Duplicate = $Names | Group-Object | Where-Object { $_.Count -gt 1 }
if ($Duplicate) {
    throw "Duplicate source basename would collide in MSVC object output: $($Duplicate.Name -join ', ')"
}

$IncludeDirs = @(
    (Join-Path $Sim 'pros_mock\include'),
    (Join-Path $Sim 'ipc'),
    (Join-Path $EzBuild 'include'),
    (Join-Path $EzBuild 'include\EZ-Template'),
    $ProsInclude
)
$IncludeArgs = $IncludeDirs | ForEach-Object { '/I"' + $_ + '"' }
$ClCompileBase = @(
    '/nologo', '/std:c++20', '/EHsc', '/utf-8', '/bigobj', '/MP', '/wd4068', '/wd4244', '/c', '/FImsvc_compat.h'
) + ($IncludeDirs | ForEach-Object { '/I' + $_ })

$ClHead = 'cl /nologo /std:c++20 /EHsc /utf-8 /bigobj /MP /wd4068 /wd4244 /c /FImsvc_compat.h ' + ($IncludeArgs -join ' ')
$Link = 'link /nologo /Brepro /out:"' + $Exe + '"'
$ObjFor = @{}
foreach ($Source in $Sources) {
    $ObjFor[$Source] = Join-Path $ObjDir ([IO.Path]::GetFileNameWithoutExtension($Source) + '.obj')
}
$AllObjs = $Sources | ForEach-Object { '"' + $ObjFor[$_] + '"' }

$ProbeSource = Join-Path $Sim 'tests\sched_probe.cpp'
$ProbeObj = Join-Path $ObjDir 'sched_probe.obj'
$ProbeExe = Join-Path $BuildDir 'sim_sched_probe.exe'
$ProbeLink = 'link /nologo /Brepro /out:"' + $ProbeExe + '" "' + (Join-Path $ObjDir 'scheduler.obj') + '" "' + $ProbeObj + '"'
$ProbeKeyFile = Join-Path $BuildDir 'sched_probe.key'
$ProbeKey = (Get-FileHash -LiteralPath $ProbeSource -Algorithm SHA256).Hash.ToLowerInvariant()

function Build-Probe {
    $ProbeClArgs = $ClCompileBase + @("/Fo$ProbeObj", $ProbeSource)
    $ProbeOutput = & cl.exe @ProbeClArgs 2>&1
    if ($LASTEXITCODE -ne 0) {
        $ProbeOutput | Select-Object -First 40 | ForEach-Object { Write-Host $_ }
        throw "sim_sched_probe compile failed with exit code $LASTEXITCODE"
    }
    $ProbeLinkArgs = @('/nologo', '/Brepro', "/out:$ProbeExe", (Join-Path $ObjDir 'scheduler.obj'), $ProbeObj)
    $ProbeLinkOutput = & link.exe @ProbeLinkArgs 2>&1
    if ($LASTEXITCODE -ne 0) {
        $ProbeLinkOutput | Select-Object -First 40 | ForEach-Object { Write-Host $_ }
        throw "sim_sched_probe link failed with exit code $LASTEXITCODE"
    }
    if (-not (Test-Path -LiteralPath $ProbeExe)) {
        throw "Probe build reported success but $ProbeExe is missing."
    }
    Set-Content -LiteralPath $ProbeKeyFile -Value $ProbeKey -Encoding ascii
}

$InputFiles = @()
$InputFiles += $Sources
foreach ($Dir in @((Join-Path $Sim 'pros_mock\include'), (Join-Path $Sim 'ipc'), $ProsInclude, (Join-Path $EzBuild 'include'))) {
    $InputFiles += Get-ChildItem -LiteralPath $Dir -File -Recurse | Where-Object { $_.Extension -in '.h', '.hpp', '.hh', '.hxx', '.inl', '.inc' } | ForEach-Object { $_.FullName }
}
$InputFiles = $InputFiles | Sort-Object -Unique

function Get-SimRelativePath {
    param([string]$FullPath)
    return $FullPath.Substring($Sim.Length + 1).Replace('/', '\')
}

$ManifestLines = @($Rule, ('clhead=' + $ClHead), ('link=' + $Link))
$NewHashes = [ordered]@{}
foreach ($File in $InputFiles) {
    $Key = Get-SimRelativePath $File
    $Hash = (Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant()
    $NewHashes[$Key] = $Hash
    $ManifestLines += "$Hash  $Key"
}
$ManifestText = ($ManifestLines -join "`n") + "`n"

$FullBuild = $Clean.IsPresent
$OldHashes = @{}
if (-not $FullBuild) {
    if (-not (Test-Path -LiteralPath $ManifestFile) -or -not (Test-Path -LiteralPath $Exe)) {
        $FullBuild = $true
    } else {
        $OldLines = @(Get-Content -LiteralPath $ManifestFile -Encoding UTF8)
        if ($OldLines.Count -lt 3 -or $OldLines[0] -ne $Rule -or $OldLines[1] -ne ('clhead=' + $ClHead) -or $OldLines[2] -ne ('link=' + $Link)) {
            $FullBuild = $true
        } else {
            foreach ($Line in $OldLines[3..($OldLines.Count - 1)]) {
                if (-not $Line) { continue }
                $Parts = $Line -split '  ', 2
                if ($Parts.Count -eq 2) {
                    $OldHashes[$Parts[1]] = $Parts[0]
                }
            }
            foreach ($Key in $OldHashes.Keys) {
                if (-not $NewHashes.Contains($Key)) {
                    $FullBuild = $true
                    break
                }
            }
            foreach ($Key in $NewHashes.Keys) {
                if ($FullBuild) { break }
                if (-not $OldHashes.ContainsKey($Key)) {
                    $FullBuild = $true
                    break
                }
                if ($OldHashes[$Key] -ne $NewHashes[$Key] -and $Key -notlike '*.cpp') {
                    $FullBuild = $true
                    break
                }
            }
            foreach ($Source in $Sources) {
                if (-not (Test-Path -LiteralPath $ObjFor[$Source])) {
                    $FullBuild = $true
                    break
                }
            }
        }
    }
}

if ($FullBuild) {
    if (Test-Path -LiteralPath $ObjDir) {
        Get-ChildItem -LiteralPath $ObjDir -File | Remove-Item -Force
    }
    $CompileList = $Sources
} else {
    $CompileList = @($Sources | Where-Object { $OldHashes[(Get-SimRelativePath $_)] -ne $NewHashes[(Get-SimRelativePath $_)] })
}

if ($CompileList.Count -eq 0 -and -not $FullBuild) {
    $ProbeStale = -not (Test-Path -LiteralPath $ProbeExe) -or -not (Test-Path -LiteralPath $ProbeKeyFile) -or (Get-Content -LiteralPath $ProbeKeyFile -Raw).Trim() -ne $ProbeKey
    if ($ProbeStale) {
        Build-Probe
    }
    $ProbeHash = (Get-FileHash -LiteralPath $ProbeExe -Algorithm SHA256).Hash.ToLowerInvariant()
    Set-Content -LiteralPath (Join-Path $BuildDir 'sim_sched_probe.sha256') -Value $ProbeHash -Encoding ascii
    $Hash = (Get-FileHash -LiteralPath $Exe -Algorithm SHA256).Hash.ToLowerInvariant()
    Set-Content -LiteralPath (Join-Path $BuildDir 'sim_brain.sha256') -Value $Hash -Encoding ascii
    Write-Output "sim_brain=$Exe"
    Write-Output "sha256=$Hash"
    Write-Output "probe=$ProbeExe"
    Write-Output "probe_sha256=$ProbeHash"
    Write-Output "sources=$($Sources.Count)"
    Write-Output 'compiled=0'
    exit 0
}

$BuildOutput = @()
foreach ($Source in $CompileList) {
    $ClArgs = $ClCompileBase + @("/Fo$($ObjFor[$Source])", $Source)
    $StepOutput = & cl.exe @ClArgs 2>&1
    $BuildOutput += $StepOutput
    if ($LASTEXITCODE -ne 0) {
        $BuildOutput | Set-Content -LiteralPath $LogFile -Encoding utf8
        $BuildOutput | Select-Object -First 80 | ForEach-Object { Write-Host $_ }
        throw "sim_brain compile failed with exit code $LASTEXITCODE. Full log: $LogFile"
    }
}
$LinkArgs = @('/nologo', '/Brepro', "/out:$Exe") + ($Sources | ForEach-Object { $ObjFor[$_] })
$LinkOutput = & link.exe @LinkArgs 2>&1
$BuildOutput += $LinkOutput
$BuildOutput | Set-Content -LiteralPath $LogFile -Encoding utf8
if ($LASTEXITCODE -ne 0) {
    $LinkOutput | Select-Object -First 80 | ForEach-Object { Write-Host $_ }
    throw "sim_brain link failed with exit code $LASTEXITCODE. Full log: $LogFile"
}

Build-Probe

if (-not (Test-Path -LiteralPath $Exe)) {
    throw "Build reported success but $Exe is missing."
}

foreach ($Source in $Sources) {
    if (-not (Test-Path -LiteralPath $ObjFor[$Source])) {
        throw "Build reported success but object for $Source is missing."
    }
}

# critical: manifest rule lines embed workspace paths; ASCII encoding mangles non-ASCII paths (Tài -> T?) and forces a spurious full rebuild on every run
[IO.File]::WriteAllText($ManifestFile, $ManifestText, (New-Object Text.UTF8Encoding($false)))
$Hash = (Get-FileHash -LiteralPath $Exe -Algorithm SHA256).Hash.ToLowerInvariant()
Set-Content -LiteralPath (Join-Path $BuildDir 'sim_brain.sha256') -Value $Hash -Encoding ascii
$ProbeHash = (Get-FileHash -LiteralPath $ProbeExe -Algorithm SHA256).Hash.ToLowerInvariant()
Set-Content -LiteralPath (Join-Path $BuildDir 'sim_sched_probe.sha256') -Value $ProbeHash -Encoding ascii
Write-Output "sim_brain=$Exe"
Write-Output "sha256=$Hash"
Write-Output "probe=$ProbeExe"
Write-Output "probe_sha256=$ProbeHash"
Write-Output "sources=$($Sources.Count)"
Write-Output "compiled=$($CompileList.Count)"
Write-Output "full=$FullBuild"
