param()
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$python = (Get-Command python.exe).Source
$toolPaths = @{}
foreach ($name in 'codex','git','g++','pdflatex','pdftotext') {
    $toolPaths[$name] = (Get-Command $name).Source
}
$toolPaths | ConvertTo-Json | Set-Content -Encoding utf8 -LiteralPath (Join-Path $root '.edition/independent/tool-paths.json')
if ($env:CODEX_THREAD_ID) {
    $env:CODEX_THREAD_ID | Set-Content -Encoding utf8 -LiteralPath (Join-Path $root '.edition/independent/report-thread.txt')
}
$taskName = 'Day4IndependentEvidence'
$argsLine = '-B -u "' + (Join-Path $PSScriptRoot 'collector.py') + '"'
$action = New-ScheduledTaskAction -Execute $python -Argument $argsLine -WorkingDirectory $root
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 8 -RestartInterval (New-TimeSpan -Minutes 3)
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$action.Execute = (Get-Command pythonw.exe).Source
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Force | Out-Null
Start-ScheduledTask -TaskName $taskName
Get-ScheduledTask -TaskName $taskName | Select-Object TaskName,State
