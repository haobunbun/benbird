# Adds (or with -Remove, deletes) a Startup shortcut so the pet starts when you sign in.
#   powershell -ExecutionPolicy Bypass -File scripts\autostart.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\autostart.ps1 -Remove
param([switch]$Remove)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$target = Join-Path $root 'start.bat'
$link = Join-Path ([Environment]::GetFolderPath('Startup')) 'benbird.lnk'

if ($Remove) {
    if (Test-Path $link) { Remove-Item $link; Write-Output "Removed: $link" }
    else { Write-Output "Nothing to remove: $link" }
    exit 0
}

if (-not (Test-Path $target)) { throw "start.bat not found at $target" }

$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
$shortcut.TargetPath = $target
$shortcut.WorkingDirectory = $root
$shortcut.WindowStyle = 7   # minimised, so no console window flashes at sign-in
$shortcut.Description = 'benbird desktop pet'
$shortcut.Save()

$check = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
Write-Output "Created: $link"
Write-Output "Target:  $($check.TargetPath)"
