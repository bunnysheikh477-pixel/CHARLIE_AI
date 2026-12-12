param(
    [string]$ProjectDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path,
    [string]$PythonExe = "",
    [string]$TaskName = "VISIONQUESTWakeWord"
)

$ErrorActionPreference = "Stop"

if (-not $PythonExe) {
    $venvPython = Join-Path $ProjectDir "venv\Scripts\pythonw.exe"
    if (Test-Path $venvPython) {
        $PythonExe = $venvPython
    } else {
        $cmd = Get-Command pythonw.exe -ErrorAction SilentlyContinue
        if ($cmd) { $PythonExe = $cmd.Source }
    }
}
if (-not $PythonExe) {
    $cmd = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($cmd) { $PythonExe = $cmd.Source }
}
if (-not $PythonExe -or -not (Test-Path $PythonExe)) {
    throw "Python executable not found. Pass -PythonExe <path-to-pythonw.exe>."
}

$runPy = Join-Path $ProjectDir "run.py"
if (-not (Test-Path $runPy)) {
    throw "run.py not found at $runPy"
}

# Use a small VBS launcher to avoid a visible console window.
$launcher = Join-Path $ProjectDir "scripts\start_visionquest_background.vbs"
$launcherContent = @"
Set WshShell = CreateObject("WScript.Shell")
WshShell.CurrentDirectory = "$ProjectDir"
WshShell.Run chr(34) & "$PythonExe" & chr(34) & " " & chr(34) & "$runPy" & chr(34), 0, False
"@
Set-Content -Path $launcher -Value $launcherContent -Encoding ASCII

# Create/replace scheduled task (runs at user logon).
$action = New-ScheduledTaskAction -Execute "wscript.exe" -Argument "`"$launcher`""
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Days 3650)
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Force | Out-Null

Write-Host "Registered Windows startup task '$TaskName' for $env:USERNAME."
Write-Host "It will start Vision at logon (quietly, no console window)."
Write-Host "Logs: $ProjectDir\logs (and %LOCALAPPDATA%\VISIONQUEST\logs when packaged)."
Write-Host "To disable: powershell -ExecutionPolicy Bypass -File `"$ProjectDir\scripts\disable_windows_startup.ps1`""
