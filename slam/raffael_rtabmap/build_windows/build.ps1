. (Join-Path $PSScriptRoot "common.ps1")
Write-Host "============================================================"
Write-Host " RTAB-Map OpenLORIS - BUILD v9 PAPER"
Write-Host "============================================================"
Initialize-VSBuildEnvironment
Ensure-RtabmapWindowsPsapiPatch
Ensure-RtabmapVcpkgInterfacePatch
Reset-RtabmapCMakeConfigureState
Ensure-Vcpkg
$CMake = Get-CMakeExe
New-Item -ItemType Directory -Force -Path $BuildRoot | Out-Null
$Toolchain = Join-Path $VcpkgRoot "scripts\buildsystems\vcpkg.cmake"

$Args = @(
    "-S", $SourceRoot,
    "-B", $BuildRoot,
    "-G", "Visual Studio 17 2022",
    "-A", "x64",
    "-DCMAKE_TOOLCHAIN_FILE=$Toolchain",
    "-DVCPKG_TARGET_TRIPLET=x64-windows",
    "-DVCPKG_MANIFEST_NO_DEFAULT_FEATURES=ON",
    "-DVCPKG_MANIFEST_FEATURES=tools",
    "-DBUILD_APP=OFF",
    "-DBUILD_TOOLS=ON",
    "-DBUILD_EXAMPLES=OFF",
    "-DBUILD_TESTING=OFF",
    "-DWITH_QT=OFF",
    "-DWITH_OPENNI=OFF",
    "-DWITH_OPENNI2=OFF",
    "-DWITH_REALSENSE=OFF",
    "-DWITH_REALSENSE2=OFF",
    "-DWITH_K4A=OFF",
    "-DWITH_K4W2=OFF",
    "-DWITH_FREENECT=OFF",
    "-DWITH_FREENECT2=OFF",
    "-DWITH_ZED=OFF",
    "-DWITH_ZEDOC=OFF",
    "-DWITH_MRPT=OFF",
    "-DWITH_OCTOMAP=OFF",
    "-DWITH_POINTMATCHER=OFF",
    "-DWITH_PDAL=OFF"
)

Write-Host "[CMAKE] Konfiguriere..."
Write-Host "[CMAKE] Windows-Systembibliothek wird direkt als Psapi.lib gelinkt."
Write-Host "[CMAKE] Dependency-Includes werden nicht in Install-Targets exportiert."
& $CMake @Args
if ($LASTEXITCODE -ne 0) { throw "CMake configure fehlgeschlagen (Code $LASTEXITCODE)." }

Write-Host "[BUILD] rgbd_dataset + export..."
& $CMake --build $BuildRoot --config Release --target rgbd_dataset export --parallel 4
if ($LASTEXITCODE -ne 0) { throw "Build fehlgeschlagen (Code $LASTEXITCODE)." }

$Rgbd = Find-BuiltExe "rtabmap-rgbd_dataset.exe"
$Export = Find-BuiltExe "rtabmap-export.exe"
Write-Host "[OK] $Rgbd"
Write-Host "[OK] $Export"
