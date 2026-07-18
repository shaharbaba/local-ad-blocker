<#
Installs the ad-blocker as a Windows Scheduled Task that:
  - starts automatically at boot, even if nobody is logged in
    (runs as SYSTEM, not tied to your user session)
  - restarts itself automatically if it crashes (up to 999 times,
    1 minute apart)
  - keeps running with no time limit and no console window open

Run this from an *elevated* (Administrator) PowerShell window, from
inside the local-ad-blocker folder:

    cd path\to\local-ad-blocker
    powershell -ExecutionPolicy Bypass -File deploy\windows\install_windows_task.ps1
#>

$ErrorActionPreference = "Stop"

$projectDir = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$scriptPath = Join-Path $projectDir "run.py"
$pythonPath = (Get-Command python).Source

if (-not (Test-Path $scriptPath)) {
    throw "Could not find run.py under $projectDir -- run this script from inside the local-ad-blocker folder."
}

Write-Host "Project dir: $projectDir"
Write-Host "Python:      $pythonPath"

# Let other devices on the network reach port 53 on this machine.
New-NetFirewallRule -DisplayName "Local Ad Blocker DNS (UDP 53)" `
    -Direction Inbound -Protocol UDP -LocalPort 53 -Action Allow `
    -ErrorAction SilentlyContinue | Out-Null

$action = New-ScheduledTaskAction -Execute $pythonPath -Argument "`"$scriptPath`"" -WorkingDirectory $projectDir
$trigger = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBattery -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew

Register-ScheduledTask -TaskName "LocalAdBlocker" -Action $action -Trigger $trigger `
    -Principal $principal -Settings $settings `
    -Description "Local opt-in DNS ad-blocking server" -Force | Out-Null

Write-Host "Task installed. Starting it now..."
Start-ScheduledTask -TaskName "LocalAdBlocker"
Start-Sleep -Seconds 2

Get-ScheduledTask -TaskName "LocalAdBlocker" | Get-ScheduledTaskInfo | Format-List LastRunTime, LastTaskResult, NextRunTime

Write-Host ""
Write-Host "Done. Useful commands:"
Write-Host "  Check it's alive:   python scripts\check_status.py"
Write-Host "  Check task status:  Get-ScheduledTask -TaskName LocalAdBlocker | Get-ScheduledTaskInfo"
Write-Host "  Tail the log:       Get-Content ad_blocker.log -Tail 30 -Wait"
Write-Host "  Stop it:            Stop-ScheduledTask -TaskName LocalAdBlocker"
Write-Host "  Remove it:          Unregister-ScheduledTask -TaskName LocalAdBlocker -Confirm:`$false"
