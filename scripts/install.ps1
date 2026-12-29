# Installs Than for the current user, without Administrator rights. Run it again to update.
param([switch]$NoLaunch)
. "$PSScriptRoot\common.ps1"
$Source = Split-Path $PSScriptRoot -Parent

# Needs 64-bit Python 3.11 or newer.
function Test-Python([string]$Exe, [string[]]$Arguments) {
    if (-not (Get-Command $Exe -ErrorAction SilentlyContinue)) { return $false }
    $check = 'import sys; raise SystemExit(sys.version_info < (3, 11) or sys.maxsize < 2**32)'
    try { & $Exe @Arguments -c $check | Out-Null } catch { return $false }
    return $LASTEXITCODE -eq 0
}

function Find-Python {
    $candidates = @(
        , @('py', '-3')
        , @('python')
        , @("$env:LOCALAPPDATA\Programs\Python\Python313\python.exe")  # just installed, PATH not refreshed yet
    )
    foreach ($candidate in $candidates) {
        $exe, $arguments = $candidate
        if (Test-Python $exe @($arguments | Where-Object { $_ })) { return , $candidate }
    }
}

function Install-Python {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        Stop-WithMessage 'Python 3.11 or newer is missing. Get it at https://www.python.org/downloads/ and run this file again.'
    }
    $answer = Read-Host 'Python 3.11 or newer is missing. Install Python 3.13 now? (y/n)'
    if ($answer -notmatch '^y') { Stop-WithMessage 'Nothing was installed. Than needs Python to run.' }
    winget install --id Python.Python.3.13 --exact --scope user
}

function Write-Step([int]$Number, [string]$Text) {
    Write-Host ''
    Write-Host "[$Number/3] $Text..." -ForegroundColor Cyan
}

function New-Shortcut([string]$Path) {
    $link = (New-Object -ComObject WScript.Shell).CreateShortcut($Path)
    $link.TargetPath = Join-Path $AppDir 'Scripts\than.exe'
    $link.WorkingDirectory = $AppDir
    $link.IconLocation = Join-Path $AppDir 'than.ico'
    $link.Description = 'Than, the dragon that watches your PC'
    $link.Save()
}

if (-not (Test-Path (Join-Path $Source 'pyproject.toml'))) {
    Stop-WithMessage 'Extract the whole folder first, then double-click install.bat inside it.'
}

$python = Find-Python
if (-not $python) {
    Install-Python
    $python = Find-Python
    if (-not $python) { Stop-WithMessage 'Python still was not found. Restart the PC and run this file again.' }
}

Wait-ThanClosed
Write-Step 1 'Preparing the install folder, about half a minute'
$exe, $arguments = $python
$arguments = @($arguments | Where-Object { $_ })
# --clear: the old Python may have been removed or upgraded
& $exe @arguments -m venv --clear $AppDir
if ($LASTEXITCODE -ne 0) { Stop-WithMessage 'Could not create the install folder.' }
Write-Step 2 'Downloading and installing libraries, about 100 MB the first time'
& $AppPython -m pip install --disable-pip-version-check --progress-bar on $Source
if ($LASTEXITCODE -ne 0) { Stop-WithMessage 'The install failed. Check your connection and try again. The error is a few lines up.' }

Write-Step 3 'Creating shortcuts'
Copy-Item (Join-Path $Source 'than\assets\than.ico') $AppDir
$Shortcuts | ForEach-Object { New-Shortcut $_ }

Write-Host 'Done! Than is on your Desktop and in the Start Menu.' -ForegroundColor Green
Write-Host 'You can delete the extracted folder.'
if (-not $NoLaunch) { Start-Process (Join-Path $AppDir 'Scripts\than.exe') }
Start-Sleep -Seconds 3
exit 0
