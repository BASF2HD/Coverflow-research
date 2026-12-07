# launch_dxvk_renderdoc.ps1
# Sets up an isolated, non-destructive launch directory using NTFS symlinks/hardlinks
# to C:\Program Files (x86)\iTunes\ plus 32-bit DXVK d3d9.dll (D3D9 -> Vulkan),
# and launches under RenderDoc 1.47 (x86) to capture live Vulkan GPU pipeline data.
# Original files in C:\Program Files (x86)\iTunes\ are NEVER modified.

param(
    [string]$CapturePrefix = "private-research\captures\renderdoc_dxvk\coverflow"
)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$IsoDir = Join-Path $Root "private-research\isolated-dxvk-run"
$DxvkDll = Join-Path $Root "private-research\tools\dxvk\dxvk-3.2\x32\d3d9.dll"
$RenderDocCmd = Join-Path $Root "private-research\tools\renderdoc\RenderDoc_1.47_64\x86\renderdoccmd.exe"
$ITunesDir = "C:\Program Files (x86)\iTunes"
$OutPrefix = Join-Path $Root $CapturePrefix

New-Item -ItemType Directory -Force -Path $IsoDir | Out-Null
New-Item -ItemType Directory -Force -Path (Split-Path $OutPrefix) | Out-Null

# Create symbolic links (or directory junctions) inside isolated dir without touching original iTunes
Get-ChildItem -LiteralPath $ITunesDir | ForEach-Object {
    $dest = Join-Path $IsoDir $_.Name
    if (-not (Test-Path -LiteralPath $dest)) {
        if ($_.PSIsContainer) {
            New-Item -ItemType Junction -Path $dest -Target $_.FullName | Out-Null
        } else {
            try {
                New-Item -ItemType SymbolicLink -Path $dest -Target $_.FullName | Out-Null
            } catch {
                # Fallback to NTFS hardlink if developer mode / symlink privilege is unavailable
                New-Item -ItemType HardLink -Path $dest -Target $_.FullName | Out-Null
            }
        }
    }
}

# Place 32-bit DXVK d3d9.dll in the isolated launch directory
Copy-Item -LiteralPath $DxvkDll -Destination (Join-Path $IsoDir "d3d9.dll") -Force

# Optional DXVK config for clean debugging & HUD visibility
@"
dxvk.hud = api,fps,drawcalls
d3d9.maxFrameLatency = 1
"@ | Set-Content -Path (Join-Path $IsoDir "dxvk.conf") -Encoding ASCII

if (Get-Process -Name "iTunes" -ErrorAction SilentlyContinue) {
    Write-Warning "iTunes is already running. Close iTunes first before launching isolated DXVK+RenderDoc."
    exit 1
}

$IsoITunes = Join-Path $IsoDir "iTunes.exe"
Write-Host "Launching isolated iTunes via DXVK (D3D9->Vulkan) under RenderDoc..."
Write-Host "Press F12 or PrintScreen inside Cover Flow to save .rdc captures to: $OutPrefix"
$env:DXVK_LOG_PATH = (Join-Path $Root "private-research\captures\renderdoc_dxvk")
& $RenderDocCmd capture --working-dir $IsoDir --capture-file $OutPrefix $IsoITunes
