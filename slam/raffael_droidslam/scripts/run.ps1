# DROID-SLAM (RGB-D) on OpenLORIS cafe1-1.  -Frames 0 = whole sequence.
param([int]$Frames = 0, [string]$Dataset = "$([Environment]::GetFolderPath('Desktop'))\cafe1-1")
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Py = Join-Path $Root ".venv\Scripts\python.exe"
$Tag = if ($Frames -gt 0) { "$Frames" } else { "full" }
$Out = Join-Path $Root "results\droid_cafe1-1_$Tag"
New-Item -ItemType Directory -Force $Out | Out-Null
& $Py (Join-Path $PSScriptRoot "run_droid.py") --dataset $Dataset --frames $Frames *>&1 | Tee-Object -FilePath (Join-Path $Out "droid_console.log")
if ($LASTEXITCODE -ne 0) { throw "DROID-SLAM failed" }
