# Puts (or with -Remove, deletes) a "benbird" shortcut with the bird icon on the desktop.
#   powershell -ExecutionPolicy Bypass -File scripts\shortcut.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\shortcut.ps1 -Remove
param([switch]$Remove)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$target = Join-Path $root 'start.bat'
$icon = Join-Path $root 'assets\benbird.ico'
$link = Join-Path ([Environment]::GetFolderPath('Desktop')) 'benbird.lnk'

if ($Remove) {
    if (Test-Path $link) { Remove-Item $link; Write-Output "Removed: $link" }
    else { Write-Output "Nothing to remove: $link" }
    exit 0
}

if (-not (Test-Path $target)) { throw "start.bat not found at $target" }

$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
$shortcut.TargetPath = $target
$shortcut.WorkingDirectory = $root
$shortcut.WindowStyle = 7   # minimised, so no console window flashes
$shortcut.Description = 'benbird desktop pet'
if (Test-Path $icon) { $shortcut.IconLocation = "$icon,0" }
$shortcut.Save()

$check = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
Write-Output "Created: $link"
Write-Output "Target:  $($check.TargetPath)"
Write-Output "Icon:    $($check.IconLocation)"
