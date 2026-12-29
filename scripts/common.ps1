# Shared paths and helpers. Keep .ps1 files as UTF-8 with BOM, which PowerShell 5.1 needs.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8

$AppDir = Join-Path $env:LOCALAPPDATA 'Programs\Than'
$AppPython = Join-Path $AppDir 'Scripts\python.exe'
# GetFolderPath returns an empty string when the folder is missing, such as a Desktop moved to an unplugged drive.
$Shortcuts = @('Desktop', 'Programs') |
    ForEach-Object { [Environment]::GetFolderPath($_) } |
    Where-Object { $_ } |
    ForEach-Object { Join-Path $_ 'Than.lnk' }

function Stop-WithMessage([string]$Text) {
    Write-Host ''
    Write-Host $Text -ForegroundColor Yellow
    exit 1
}

# Windows locks the files of a running Than. Let the user quit it, since killing it would be logged as a crash.
function Wait-ThanClosed {
    while (Get-Process | Where-Object { $_.Path -and $_.Path.StartsWith("$AppDir\", 'OrdinalIgnoreCase') }) {
        Write-Host 'Than is running. Right-click the dragon and choose Quit.' -ForegroundColor Yellow
        Read-Host 'Then press Enter here' | Out-Null
    }
}
