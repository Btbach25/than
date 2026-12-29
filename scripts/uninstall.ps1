# Removes Than: Claude Code hooks, the startup entry, shortcuts and the program.
. "$PSScriptRoot\common.ps1"

Wait-ThanClosed
if (Test-Path $AppPython) {
    # Remove the hooks before the program, or Claude Code would keep calling a missing command.
    $cleanup = 'from than.claude.connect import Outcome, disconnect; from than.monitor.autostart import set_autostart; ' +
        'set_autostart(False); raise SystemExit(disconnect() is not Outcome.OK)'
    & $AppPython -P -c $cleanup
    if ($LASTEXITCODE -ne 0) {
        Stop-WithMessage 'Than could not be removed from the Claude Code settings. Close Claude Code and run this again.'
    }
}
$Shortcuts | Where-Object { Test-Path $_ } | Remove-Item
if (Test-Path $AppDir) { Remove-Item $AppDir -Recurse -Force }

Write-Host 'Than was removed.' -ForegroundColor Green
Write-Host "Settings and logs are still in $env:LOCALAPPDATA\Than. Delete them if you no longer need them."
Start-Sleep -Seconds 3
exit 0
