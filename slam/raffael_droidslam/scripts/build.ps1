# Build DROID-SLAM's CUDA extensions natively on Windows (MSVC + CUDA 12.8 + PyTorch 2.7.1 cu128).
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Py = Join-Path $Root ".venv\Scripts\python.exe"
$Src = Join-Path $Root "DROID-SLAM"

# Visual Studio x64 developer environment (cl.exe, Windows SDK)
$VsWhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"
$Vs = & $VsWhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
$env:PATH = "$(Split-Path $VsWhere);$env:PATH"   # VsDevCmd.bat calls vswhere.exe by name
$ErrorActionPreference = "Continue"
$Lines = & $env:COMSPEC /d /s /c "`"$Vs\Common7\Tools\VsDevCmd.bat`" -no_logo -arch=x64 -host_arch=x64 && set" 2>$null
$ErrorActionPreference = "Stop"
if (-not ($Lines -match '^VCToolsInstallDir=')) { throw "VsDevCmd.bat failed" }
foreach ($L in $Lines) { if ($L -match '^([^=]+)=(.*)$') { Set-Item -Path "Env:$($matches[1])" -Value $matches[2] } }

$env:CUDA_HOME = "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8"
$env:CUDA_PATH = $env:CUDA_HOME
$env:PATH = "$env:CUDA_HOME\bin;$env:PATH"
$env:DISTUTILS_USE_SDK = "1"
$env:TORCH_CUDA_ARCH_LIST = "8.6;8.9"   # RTX 30xx / 40xx
$env:MAX_JOBS = "8"

# nvcc + MSVC cannot compile the Eigen dev snapshot shipped with DROID-SLAM -> use Eigen 3.4.0
$env:DROID_EIGEN_DIR = Join-Path $Root "thirdparty_win\eigen-3.4.0"
if (-not (Test-Path $env:DROID_EIGEN_DIR)) { throw "Eigen 3.4.0 fehlt: $env:DROID_EIGEN_DIR (see README)" }

if ($env:REBUILD_LIETORCH -or -not (Test-Path (Join-Path $Root ".venv\Lib\site-packages\lietorch"))) {
    Write-Host "[BUILD] lietorch"
    & $Py -m pip install --no-build-isolation -v (Join-Path $Src "thirdparty\lietorch")
    if ($LASTEXITCODE -ne 0) { throw "lietorch build failed" }
} else { Write-Host "[SKIP] lietorch already installed" }
Write-Host "[BUILD] droid_backends"
Push-Location $Src
& $Py -m pip install --no-build-isolation -v -e .
$code = $LASTEXITCODE
Pop-Location
if ($code -ne 0) { throw "droid_backends build failed" }
# Windows workaround: the setuptools-built .pyd files crash on every GPU op (access violation);
# rebuild both extensions with torch's JIT builder and replace them (see scripts/build_jit.py).
Write-Host "[BUILD] JIT rebuild of lietorch_backends + droid_backends"
& $Py (Join-Path $PSScriptRoot "build_jit.py")
if ($LASTEXITCODE -ne 0) { throw "JIT build failed" }
& $Py -c "import torch, lietorch, droid_backends; from lietorch import SE3; z=SE3.exp(torch.randn(4,6,device='cuda')); print('[OK] GPU test', float((z*z.inv()).log().abs().max()))"
