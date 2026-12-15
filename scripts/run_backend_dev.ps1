$ErrorActionPreference = "Stop"

$EnvFile = Join-Path $env:LOCALAPPDATA "AURA-dev\.env"
if (-not (Test-Path $EnvFile)) {
    Write-Error "Missing $EnvFile. Run scripts/init_dev_env.ps1 and populate CHANGE_ME_* values first."
}

Get-Content $EnvFile | ForEach-Object {
    $line = $_.Trim()
    if (-not $line -or $line.StartsWith("#") -or -not $line.Contains("=")) { return }
    $parts = $line.Split("=", 2)
    [Environment]::SetEnvironmentVariable($parts[0].Trim(), $parts[1].Trim(), "Process")
}

$PythonExe = Join-Path $PSScriptRoot "..\backend\.venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    Write-Error "Missing backend venv at $PythonExe."
}

& $PythonExe -m aura_core
