# import_synthetic_to_itunes.ps1
# Cleanly launches visible iTunes 10.7, attaches via COM, and imports all 120 synthetic
# fiducial MP3s (CF_Album_000..CF_Album_119) into the active test library.

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$AudioDir = Join-Path $Root "private-research\test-library\audio"

# Clean up any leftover copies in Automatically Add to iTunes
$autoDir = "$env:USERPROFILE\Music\iTunes\iTunes Media\Automatically Add to iTunes"
Remove-Item -Path (Join-Path $autoDir "CF_Album_*.mp3") -Force -ErrorAction SilentlyContinue

# Launch iTunes visibly first so COM attaches cleanly to an interactive UI instance
Write-Host "Launching iTunes 10.7..."
$proc = Start-Process "C:\Program Files (x86)\iTunes\iTunes.exe" -PassThru
Start-Sleep -Seconds 5

Write-Host "Attaching to iTunes.Application COM..."
$itunes = New-Object -ComObject iTunes.Application
Write-Host "LibraryXMLPath: $($itunes.LibraryXMLPath)"

$lib = $itunes.LibraryPlaylist
Write-Host "Initial library track count: $($lib.Tracks.Count)"

$files = Get-ChildItem -Path $AudioDir -Filter "CF_Album_*.mp3" | Sort-Object Name
Write-Host "Importing $($files.Count) synthetic MP3s..."

$added = 0
foreach ($f in $files) {
    $op = $lib.AddFile($f.FullName)
    if ($op -ne $null) {
        $spins = 0
        while ($op.InProgress -and $spins -lt 40) {
            Start-Sleep -Milliseconds 25
            $spins++
        }
    }
    $added++
    if (($added % 20) -eq 0) {
        Write-Host "  Imported $added / $($files.Count) (Library count=$($lib.Tracks.Count))"
    }
}

Write-Host "Final library track count: $($lib.Tracks.Count)"
Start-Sleep -Seconds 2
$itunes.Quit()
[System.Runtime.Interopservices.Marshal]::ReleaseComObject($itunes) | Out-Null
Start-Sleep -Seconds 3
if (-not $proc.HasExited) { $proc.CloseMainWindow() | Out-Null; Start-Sleep -Seconds 2 }
Write-Host "Done importing 120 synthetic albums."
