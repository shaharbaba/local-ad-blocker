<#
Installs the Telegram control bot (scripts/telegram_bot.py) as a Windows
Scheduled Task: starts at boot, runs as SYSTEM (works with no one logged
in), and restarts itself automatically if it crashes.

Prerequisite: telegram_config.json must already exist in the project
folder (copy telegram_config.example.json and fill in your bot token +
chat id -- see README.md).

Run this from an *elevated* (Administrator) PowerShell window, from
inside the local-ad-blocker folder:

    powershell -ExecutionPolicy Bypass -File deploy\windows\install_windows_telegram_bot_task.ps1
#>

$ErrorActionPreference = "Stop"

$projectDir = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$scriptPath = Join-Path $projectDir "scripts\telegram_bot.py"
$configPath = Join-Path $projectDir "telegram_config.json"
$pythonPath = (Get-Command python).Source

if (-not (Test-Path $scriptPath)) {
    throw "Could not find scripts\telegram_bot.py under $projectDir -- run this script from inside the local-ad-blocker folder."
}
if (-not (Test-Path $configPath)) {
    throw "telegram_config.json not found. Copy telegram_config.example.json to telegram_config.json " +
          "and fill in your bot token and chat id first (see README.md)."
}

Write-Host "Project dir: $projectDir"
Write-Host "Python:      $pythonPath"

$action = New-ScheduledTaskAction -Execute $pythonPath -Argument "`"$scriptPath`"" -WorkingDirectory $projectDir
$trigger = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBattery -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew

Register-ScheduledTask -TaskName "LocalAdBlockerTelegramBot" -Action $action -Trigger $trigger `
    -Principal $principal -Settings $settings `
    -Description "Telegram control bot for the local ad-blocker (status/restart/logs only)" -Force | Out-Null

Write-Host "Task installed. Starting it now..."
Start-ScheduledTask -TaskName "LocalAdBlockerTelegramBot"
Start-Sleep -Seconds 2

Get-ScheduledTask -TaskName "LocalAdBlockerTelegramBot" | Get-ScheduledTaskInfo | Format-List LastRunTime, LastTaskResult, NextRunTime

Write-Host ""
Write-Host "Done. Message your bot /help on Telegram to confirm it replies."
Write-Host "Stop it:   Stop-ScheduledTask -TaskName LocalAdBlockerTelegramBot"
Write-Host "Remove it: Unregister-ScheduledTask -TaskName LocalAdBlockerTelegramBot -Confirm:`$false"
