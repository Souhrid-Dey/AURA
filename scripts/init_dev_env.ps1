$ErrorActionPreference = "Stop"

$DataDir = Join-Path $env:LOCALAPPDATA "AURA-dev"
$SubDirs = @(
    "vault\inbox",
    "data",
    "models",
    "certs",
    "logs"
)

foreach ($sub in $SubDirs) {
    $fullPath = Join-Path $DataDir $sub
    New-Item -ItemType Directory -Force -Path $fullPath | Out-Null
}

$EnvTarget = Join-Path $DataDir ".env"
if (-not (Test-Path $EnvTarget)) {
    Copy-Item ".env.example" $EnvTarget
    Write-Host "Created starter dev env at $EnvTarget — populate CHANGE_ME_* values before starting the backend."
} else {
    Write-Host "Dev env already exists at $EnvTarget (left untouched)."
}

Write-Host "Initialized external AURA runtime workspace at: $DataDir"
