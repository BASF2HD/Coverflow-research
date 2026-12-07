# launch_apitrace_d3d9.ps1
# Launches unmodified 32-bit iTunes 10.7 under 32-bit apitrace (Direct3D 9 / 9Ex).
# Hold SHIFT while clicking/running if you want iTunes to prompt for your isolated
# synthetic test library in private-research\test-library\iTunes-TestLib.

param(
    [string]$TraceOut = "private-research\captures\coverflow_d3d9.trace"
)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$Apitrace = Join-Path $Root "private-research\tools\apitrace-win32\apitrace-14.0-win32\bin\apitrace.exe"
$ITunes = "C:\Program Files (x86)\iTunes\iTunes.exe"
$OutPath = Join-Path $Root $TraceOut

New-Item -ItemType Directory -Force -Path (Split-Path $OutPath) | Out-Null

if (Get-Process -Name "iTunes" -ErrorAction SilentlyContinue) {
    Write-Warning "iTunes is already running. Close iTunes first so apitrace traces a fresh process."
    exit 1
}

Write-Host "Starting 32-bit apitrace D3D9 capture -> $OutPath"
Write-Host "Tip: Hold SHIFT immediately if creating/choosing the isolated synthetic test library."
& $Apitrace trace --api d3d9 --output $OutPath $ITunes
