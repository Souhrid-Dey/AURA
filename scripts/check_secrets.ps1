$ErrorActionPreference = "Stop"

$GitleaksCmd = Get-Command gitleaks -ErrorAction SilentlyContinue
if ($GitleaksCmd) {
    $GitleaksExe = $GitleaksCmd.Source
} else {
    $WinGetLink = Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Links\gitleaks.exe"
    if (Test-Path $WinGetLink) {
        $GitleaksExe = $WinGetLink
    } else {
        Write-Error "gitleaks is not installed or not on PATH."
    }
}

Write-Host "Running gitleaks working-tree scan (dir)..."
& $GitleaksExe dir . --config .gitleaks.toml --verbose
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Running gitleaks git-history scan..."
& $GitleaksExe detect --source . --config .gitleaks.toml --verbose
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Running gitleaks staged scan..."
& $GitleaksExe protect --staged --config .gitleaks.toml --verbose
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
