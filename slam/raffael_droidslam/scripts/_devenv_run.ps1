# helper: run a python command inside the VS + CUDA build environment
param([Parameter(ValueFromRemainingArguments=$true)][string[]]$Args)
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$VsWhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"
$env:PATH = "$(Split-Path $VsWhere);$env:PATH"
$Vs = & $VsWhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
$Lines = & $env:COMSPEC /d /s /c "`"$Vs\Common7\Tools\VsDevCmd.bat`" -no_logo -arch=x64 -host_arch=x64 && set" 2>$null
foreach ($L in $Lines) { if ($L -match '^([^=]+)=(.*)$') { Set-Item -Path "Env:$($matches[1])" -Value $matches[2] } }
$env:CUDA_HOME = "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8"; $env:PATH = "$env:CUDA_HOME\bin;$env:PATH"
$env:DISTUTILS_USE_SDK = "1"; $env:TORCH_CUDA_ARCH_LIST = "8.9"
& (Join-Path $Root ".venv\Scripts\python.exe") -X faulthandler @Args
