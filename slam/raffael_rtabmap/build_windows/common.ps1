$ErrorActionPreference = "Stop"

# VS Code starts Windows PowerShell using its absolute path, but vcpkg's
# bootstrap-vcpkg.bat internally calls "powershell.exe" by name.
# On this PC the Windows PowerShell directory is not in PATH, so make it
# available only for this task/process (no global Windows setting is changed).
$WindowsPowerShellDir = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0"
$WindowsPowerShellExe = Join-Path $WindowsPowerShellDir "powershell.exe"

if (Test-Path $WindowsPowerShellExe) {
    $PathParts = @($env:PATH -split ";")
    if ($PathParts -notcontains $WindowsPowerShellDir) {
        $env:PATH = "$WindowsPowerShellDir;$env:PATH"
    }
}

$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$SourceRoot = Join-Path $ProjectRoot "rtabmap"
$DepsRoot = Join-Path $ProjectRoot ".deps"
$VcpkgRoot = Join-Path $DepsRoot "vcpkg"
$BuildRoot = Join-Path $ProjectRoot "build"


function Initialize-VSBuildEnvironment {
    # RTAB-Map's Windows CMake code searches Windows SDK libraries such as
    # psapi.lib during configure.  VS Code itself does not start a Developer
    # Command Prompt, so import the VS/Windows-SDK environment into this
    # PowerShell process before invoking CMake.
    $VsWhereCandidates = @(
        (Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"),
        (Join-Path $env:ProgramFiles "Microsoft Visual Studio\Installer\vswhere.exe")
    )

    $VsWhere = $null
    foreach ($Candidate in $VsWhereCandidates) {
        if ($Candidate -and (Test-Path $Candidate)) {
            $VsWhere = $Candidate
            break
        }
    }

    if (-not $VsWhere) {
        throw "vswhere.exe wurde nicht gefunden. Visual Studio 2022 C++ Build Tools muessen installiert sein."
    }

    $VsInstall = & $VsWhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if ([string]::IsNullOrWhiteSpace([string]$VsInstall)) {
        throw "Visual Studio 2022 C++ Build Tools wurden nicht gefunden."
    }

    $VsDevCmd = Join-Path $VsInstall "Common7\Tools\VsDevCmd.bat"
    if (-not (Test-Path $VsDevCmd)) {
        throw "VsDevCmd.bat wurde nicht gefunden: $VsDevCmd"
    }

    Write-Host "[VS] Initialisiere Visual-Studio-/Windows-SDK-Umgebung..."
    $CmdLine = "`"$VsDevCmd`" -no_logo -arch=x64 -host_arch=x64 && set"
    $EnvironmentLines = & $env:COMSPEC /d /s /c $CmdLine

    if ($LASTEXITCODE -ne 0) {
        throw "VsDevCmd.bat konnte nicht initialisiert werden (Code $LASTEXITCODE)."
    }

    foreach ($Line in $EnvironmentLines) {
        if ($Line -match '^([^=][^=]*)=(.*)$') {
            $Name = $matches[1]
            $Value = $matches[2]
            Set-Item -Path "Env:$Name" -Value $Value
        }
    }

    if (-not $env:WindowsSdkDir) {
        Write-Warning "WindowsSdkDir wurde nach VsDevCmd nicht gesetzt. Psapi.lib wird im CMake-Aufruf zusaetzlich explizit gesetzt."
    }
    else {
        Write-Host "[OK] Windows SDK: $env:WindowsSdkDir"
    }

    $Cl = Get-Command cl.exe -ErrorAction SilentlyContinue
    if ($Cl) {
        Write-Host "[OK] MSVC Compiler: $($Cl.Source)"
    }
}


function Ensure-RtabmapWindowsPsapiPatch {
    $CMakeFile = Join-Path $SourceRoot "utilite\src\CMakeLists.txt"

    if (-not (Test-Path $CMakeFile)) {
        throw "RTAB-Map utilite CMakeLists.txt wurde nicht gefunden: $CMakeFile"
    }

    $Text = Get-Content $CMakeFile -Raw

    if ($Text -match 'TARGET_LINK_LIBRARIES\(rtabmap_utilite PRIVATE Psapi\.lib\)') {
        Write-Host "[PATCH] Windows PSAPI: bereits korrekt auf Psapi.lib gesetzt."
        return
    }

    $Pattern = '(?ms)ELSEIF\(WIN32 OR MSVC\)\s*FIND_LIBRARY\(PSAPI_LIBRARIES.*?REQUIRED\)\s*TARGET_LINK_LIBRARIES\(rtabmap_utilite PRIVATE \$\{PSAPI_LIBRARIES\}\)'
    $Replacement = @'
ELSEIF(WIN32 OR MSVC)
    # OpenLORIS Windows/VS-Code build: direct Windows SDK system library link.
    TARGET_LINK_LIBRARIES(rtabmap_utilite PRIVATE Psapi.lib)
'@

    $Patched = [regex]::Replace($Text, $Pattern, $Replacement, 1)

    if ($Patched -eq $Text) {
        throw "RTAB-Map PSAPI-Block konnte nicht automatisch gepatcht werden."
    }

    Set-Content -Path $CMakeFile -Value $Patched -Encoding UTF8
    Write-Host "[PATCH] Windows PSAPI: CMake FIND_LIBRARY durch direkten Psapi.lib-Link ersetzt."
}


function Ensure-RtabmapVcpkgInterfacePatch {
    $CoreCMake = Join-Path $SourceRoot "corelib\src\CMakeLists.txt"

    if (-not (Test-Path $CoreCMake)) {
        throw "RTAB-Map corelib CMakeLists.txt wurde nicht gefunden: $CoreCMake"
    }

    $Text = Get-Content $CoreCMake -Raw

    # Already patched?
    if ($Text -match 'target_include_directories\(rtabmap_core SYSTEM PUBLIC\s*"\$<BUILD_INTERFACE:\$\{PUBLIC_INCLUDE_DIRS\};\$\{INCLUDE_DIRS\}>"\s*\)' -and
        $Text -notmatch '"\$<INSTALL_INTERFACE:\$\{PUBLIC_INCLUDE_DIRS\}>"') {
        Write-Host "[PATCH] vcpkg Includes: nur BUILD_INTERFACE - korrekt."
        return
    }

    $Old = @'
target_include_directories(rtabmap_core SYSTEM PUBLIC
  "$<BUILD_INTERFACE:${PUBLIC_INCLUDE_DIRS};${INCLUDE_DIRS}>"
  "$<INSTALL_INTERFACE:${PUBLIC_INCLUDE_DIRS}>")
'@

    $New = @'
# OpenLORIS VS-Code/vcpkg build:
# External dependency include paths are build-only and must not be exported.
target_include_directories(rtabmap_core SYSTEM PUBLIC
  "$<BUILD_INTERFACE:${PUBLIC_INCLUDE_DIRS};${INCLUDE_DIRS}>")
'@

    if (-not $Text.Contains($Old)) {
        throw "RTAB-Map PUBLIC_INCLUDE_DIRS Install-Interface konnte nicht automatisch gepatcht werden."
    }

    $Text = $Text.Replace($Old, $New)
    Set-Content -Path $CoreCMake -Value $Text -Encoding UTF8
    Write-Host "[PATCH] vcpkg Includes: INSTALL_INTERFACE entfernt, BUILD_INTERFACE bleibt aktiv."
}

function Reset-RtabmapCMakeConfigureState {
    # Keep build\vcpkg_installed: those packages are expensive and reusable.
    # Remove only generated CMake configuration state so changes to target
    # interface/export properties are guaranteed to be regenerated cleanly.
    if (-not (Test-Path $BuildRoot)) {
        return
    }

    $Cache = Join-Path $BuildRoot "CMakeCache.txt"
    $CMakeFiles = Join-Path $BuildRoot "CMakeFiles"

    if (Test-Path $Cache) {
        Remove-Item $Cache -Force
        Write-Host "[CMAKE] Alten CMakeCache.txt entfernt."
    }

    if (Test-Path $CMakeFiles) {
        Remove-Item $CMakeFiles -Recurse -Force
        Write-Host "[CMAKE] Alte CMakeFiles entfernt."
    }

    # Visual Studio generator files can also retain stale project metadata.
    Get-ChildItem $BuildRoot -Filter "*.sln" -File -ErrorAction SilentlyContinue | Remove-Item -Force
    Get-ChildItem $BuildRoot -Filter "*.vcxproj" -File -ErrorAction SilentlyContinue | Remove-Item -Force
    Get-ChildItem $BuildRoot -Filter "*.vcxproj.filters" -File -ErrorAction SilentlyContinue | Remove-Item -Force

    Write-Host "[OK] vcpkg_installed bleibt erhalten."
}

function Get-PythonExe {
    $Known = Join-Path $env:APPDATA "uv\python\cpython-3.12.11-windows-x86_64-none\python.exe"
    if (Test-Path $Known) { return $Known }
    $Cmd = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($Cmd) { return $Cmd.Source }
    $Py = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($Py) { return "py.exe" }
    throw "Python wurde nicht gefunden. Auf diesem PC war zuvor Python 3.12 ueber uv vorhanden; pruefe die Installation."
}

function Invoke-Python {
    param([string[]]$Arguments)
    $Py = Get-PythonExe
    if ($Py -eq "py.exe") { & $Py -3 @Arguments } else { & $Py @Arguments }
    if ($LASTEXITCODE -ne 0) { throw "Python-Aufruf fehlgeschlagen (Code $LASTEXITCODE)." }
}

function Get-CMakeExe {
    $Cmd = Get-Command cmake.exe -ErrorAction SilentlyContinue
    if ($Cmd) { return $Cmd.Source }
    $Candidates = @(
        "C:\Program Files\CMake\bin\cmake.exe",
        (Join-Path $env:LOCALAPPDATA "RTABMapOpenLORIS\tools\cmake-3.31.12-windows-x86_64\bin\cmake.exe")
    )
    foreach ($C in $Candidates) { if ($C -and (Test-Path $C)) { return $C } }
    throw "CMake wurde nicht gefunden. Falls du das vorherige Setup gestartet hast, starte VS Code nach der Installation neu."
}

function Ensure-Vcpkg {
    New-Item -ItemType Directory -Force -Path $DepsRoot | Out-Null
    if (-not (Test-Path (Join-Path $VcpkgRoot "vcpkg.exe"))) {
        if (-not (Get-Command git.exe -ErrorAction SilentlyContinue)) {
            throw "Git wurde nicht gefunden. Du hast Git fuer euer EAR_Lab bereits benutzt; starte VS Code ggf. neu, damit Git im PATH ist."
        }
        if (-not (Test-Path (Join-Path $VcpkgRoot ".git"))) {
            Write-Host "[SETUP] Klone vcpkg..."
            & git clone https://github.com/microsoft/vcpkg.git $VcpkgRoot
            if ($LASTEXITCODE -ne 0) { throw "vcpkg clone fehlgeschlagen." }
        }
        Write-Host "[SETUP] Bootstrap vcpkg..."
        $BootstrapPowerShell = Get-Command powershell.exe -ErrorAction SilentlyContinue
        if (-not $BootstrapPowerShell) {
            throw "powershell.exe ist fuer vcpkg trotz PATH-Fix nicht auffindbar. Erwartet: $WindowsPowerShellExe"
        }
        Write-Host "[OK] vcpkg findet PowerShell: $($BootstrapPowerShell.Source)"
        & (Join-Path $VcpkgRoot "bootstrap-vcpkg.bat") -disableMetrics
        if ($LASTEXITCODE -ne 0) { throw "vcpkg bootstrap fehlgeschlagen." }
    }
}

function Find-BuiltExe {
    param([string]$Name)
    $F = Get-ChildItem $BuildRoot -Recurse -Filter $Name -File -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $F) { throw "$Name wurde im Build-Ordner nicht gefunden. Zuerst Build-Task starten." }
    return $F.FullName
}

function Add-RuntimePaths {
    $Bins = @(
        (Join-Path $BuildRoot "vcpkg_installed\x64-windows\bin"),
        (Join-Path $SourceRoot "vcpkg_installed\x64-windows\bin"),
        (Join-Path $BuildRoot "bin\Release"),
        (Join-Path $BuildRoot "bin")
    )
    foreach ($B in $Bins) { if (Test-Path $B) { $env:PATH = "$B;$env:PATH" } }
    $env:OMP_WAIT_POLICY = "passive"
}
