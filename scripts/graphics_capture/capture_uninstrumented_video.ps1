# capture_uninstrumented_video.ps1
# Captures an uninstrumented 60 fps lossless video of the iTunes window using FFmpeg gdigrab
# for true animation timing & OpenCV fiducial corner tracking (zero tracer/hook overhead).

param(
    [int]$DurationSeconds = 12,
    [string]$OutVideo = "private-research\captures\uninstrumented_coverflow_60fps.mkv"
)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$OutPath = Join-Path $Root $OutVideo
New-Item -ItemType Directory -Force -Path (Split-Path $OutPath) | Out-Null

Write-Host "Recording iTunes window at 60 fps lossless for ${DurationSeconds}s -> $OutPath"
ffmpeg -y -f gdigrab -framerate 60 -t $DurationSeconds -i "title=iTunes" -c:v libx264 -preset ultrafast -crf 0 -pix_fmt yuv444p $OutPath
Write-Host "Saved recording to $OutPath"
