[CmdletBinding()]
param(
    [string]$DeviceName = "win-dev",
    [string]$FastModel = "qwen3:4b",
    [string]$DeepModel = "deepseek-r1:14b",
    [switch]$NonInteractive
)

$ErrorActionPreference = "Stop"

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$DataDir = Join-Path $env:LOCALAPPDATA "AURA-dev"

if (-not $NonInteractive) {
    $inputDev = Read-Host "Device label for Bearer token [$DeviceName]"
    if ($inputDev.Trim()) { $DeviceName = $inputDev.Trim() }
    $inputFast = Read-Host "Fast Ollama model [$FastModel]"
    if ($inputFast.Trim()) { $FastModel = $inputFast.Trim() }
    $inputDeep = Read-Host "Deep Ollama model [$DeepModel]"
    if ($inputDeep.Trim()) { $DeepModel = $inputDeep.Trim() }
}

Write-Host "[1/5] Preparing external runtime workspace under $DataDir..."
& (Join-Path $PSScriptRoot "init_dev_env.ps1")

$CertCrt = Join-Path $DataDir "certs\ca.crt"
$SrvKey = Join-Path $DataDir "certs\server.key"
$SrvCrt = Join-Path $DataDir "certs\server.crt"
if (-not ((Test-Path $CertCrt) -and (Test-Path $SrvKey) -and (Test-Path $SrvCrt))) {
    Write-Host "[2/5] Generating local Private CA and SAN certificates..."
    & (Join-Path $PSScriptRoot "gen_dev_certs.ps1")
} else {
    Write-Host "[2/5] Existing Private CA certificates found (kept intact)."
}

Write-Host "[3/5] Generating cryptographic DB key and device Bearer token..."
$PythonExe = Join-Path $RepoRoot "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    $PythonExe = (Get-Command python -ErrorAction Stop).Source
}

$CredJson = & $PythonExe -c "import hashlib, json, secrets; dbk = secrets.token_urlsafe(32); tok = secrets.token_urlsafe(32); print(json.dumps({'db_key': dbk, 'token': tok, 'sha256': hashlib.sha256(tok.encode()).hexdigest()}))"
$Creds = $CredJson | ConvertFrom-Json

$EnvPath = Join-Path $DataDir ".env"
$EnvContent = @"
# External AURA Dev Configuration (never stored inside Git)
AURA_DATA_DIR=$DataDir
AURA_BIND_HOST=127.0.0.1
AURA_PORT=8443
AURA_ALLOW_INSECURE_LOCALHOST=false

AURA_TLS_CERT=$SrvCrt
AURA_TLS_KEY=$SrvKey

AURA_DB_KEY=$($Creds.db_key)
AURA_DEV_ALLOW_PLAINTEXT_DB=false
AURA_DEVICE_TOKENS_SHA256=$($DeviceName):$($Creds.sha256)

OLLAMA_BASE_URL=http://127.0.0.1:11434
FAST_MODEL=$FastModel
DEEP_MODEL=$DeepModel
OLLAMA_FAST_KEEP_ALIVE=-1
OLLAMA_DEEP_KEEP_ALIVE=30m
OLLAMA_NUM_CTX=4096

SEARXNG_BASE_URL=http://127.0.0.1:8080
FASTEMBED_MODEL=BAAI/bge-small-en-v1.5
"@
Set-Content -Path $EnvPath -Value $EnvContent -Encoding UTF8

Write-Host "[4/5] Writing external user override starters (zero repo changes)..."
$UserCfgPath = Join-Path $DataDir "user_config.json"
if (-not (Test-Path $UserCfgPath)) {
    @'
{
  "rag_top_k": 4,
  "search_max_results": 4,
  "search_fetch_top_pages": 2,
  "auto_deep_word_threshold": 65
}
'@ | Set-Content -Path $UserCfgPath -Encoding UTF8
}

$PersonaPath = Join-Path $DataDir "persona.md"
if (-not (Test-Path $PersonaPath)) {
    @'
<!-- Optional personal instructions loaded outside Git (max 2000 chars) -->
Be concise, practical, and prioritize actionable technical explanations.
'@ | Set-Content -Path $PersonaPath -Encoding UTF8
}

Write-Host "[5/5] Setup Complete!"
Write-Host ""
Write-Host "================ AURA LOCAL PAIRING CARD ================"
Write-Host "Server Base URL     : https://127.0.0.1:8443"
Write-Host "Device Bearer Token : $($Creds.token)"
Write-Host "Pinned Private CA   : $CertCrt"
Write-Host "External User Config: $UserCfgPath"
Write-Host "External Persona    : $PersonaPath"
Write-Host "========================================================="
Write-Host ""
Write-Host "Next steps:"
Write-Host "  1. Ensure Ollama has models pulled: ollama pull $FastModel ; ollama pull $DeepModel"
Write-Host "  2. Start backend: .\scripts\run_backend_dev.ps1"
Write-Host "  3. Launch client & paste the Pairing Card into Connection & Keys (Shield icon)."
