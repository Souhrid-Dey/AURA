$ErrorActionPreference = "Stop"

$CertsDir = Join-Path $env:LOCALAPPDATA "AURA-dev\certs"
New-Item -ItemType Directory -Force -Path $CertsDir | Out-Null

$OpenSsl = (Get-Command openssl -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source)
if (-not $OpenSsl) {
    $GitOpenSsl = "C:\Program Files\Git\usr\bin\openssl.exe"
    if (Test-Path $GitOpenSsl) {
        $OpenSsl = $GitOpenSsl
    } else {
        Write-Error "OpenSSL not found on PATH or at $GitOpenSsl."
    }
}

$CaKey = Join-Path $CertsDir "ca.key"
$CaCrt = Join-Path $CertsDir "ca.crt"
$SrvKey = Join-Path $CertsDir "server.key"
$SrvCsr = Join-Path $CertsDir "server.csr"
$SrvCrt = Join-Path $CertsDir "server.crt"
$ExtCfg = Join-Path $CertsDir "san.ext"

Set-Content -Path $ExtCfg -Value "subjectAltName=IP:127.0.0.1,DNS:localhost`nbasicConstraints=CA:FALSE`nkeyUsage=digitalSignature,keyEncipherment`nextendedKeyUsage=serverAuth"

& $OpenSsl genrsa -out $CaKey 4096
& $OpenSsl req -x509 -new -nodes -key $CaKey -sha256 -days 825 -subj "/CN=AURA-Dev-CA" -out $CaCrt
& $OpenSsl genrsa -out $SrvKey 2048
& $OpenSsl req -new -key $SrvKey -subj "/CN=127.0.0.1" -out $SrvCsr
& $OpenSsl x509 -req -in $SrvCsr -CA $CaCrt -CAkey $CaKey -CAcreateserial -out $SrvCrt -days 365 -sha256 -extfile $ExtCfg

Remove-Item -Force -ErrorAction SilentlyContinue $SrvCsr, $ExtCfg
Write-Host "Generated local private-CA TLS artifacts strictly inside: $CertsDir"
