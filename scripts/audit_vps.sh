#!/usr/bin/env bash
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "ERROR: audit_vps.sh must run as root." >&2
  exit 1
fi

AURA_ROOT="${AURA_ROOT:-/opt/aura}"
CA_CERT="${AURA_ROOT}/certs/ca.crt"

echo "[1/6] Checking listening sockets via ss -tulnp..."
LISTENERS="$(ss -tulnp)"
echo "${LISTENERS}"

for forbidden_wild in "0.0.0.0:11434" "*:11434" "[::]:11434" \
                      "0.0.0.0:8080" "*:8080" "[::]:8080" \
                      "0.0.0.0:8384" "*:8384" "[::]:8384" \
                      "0.0.0.0:8443" "*:8443" "[::]:8443" \
                      "0.0.0.0:22000" "*:22000" "[::]:22000"; do
  if grep -qF "${forbidden_wild}" <<<"${LISTENERS}"; then
    echo "FAIL: Forbidden wildcard listener detected: ${forbidden_wild}" >&2
    exit 1
  fi
done

for required_bind in "127.0.0.1:11434" "127.0.0.1:8080" "127.0.0.1:8384" "10.100.0.1:8443"; do
  if ! grep -qF "${required_bind}" <<<"${LISTENERS}"; then
    echo "FAIL: Required listener missing: ${required_bind}" >&2
    exit 1
  fi
done
echo "PASS: All network daemons strictly bound to loopback or 10.100.0.1."

echo "[2/6] Checking CSWSH browser Origin rejection on wss://10.100.0.1:8443/ws/chat..."
CURL_TLS_ARGS=()
if [[ -f "${CA_CERT}" ]]; then
  CURL_TLS_ARGS+=(--cacert "${CA_CERT}")
fi
WS_NONCE="$(openssl rand -base64 16)"
CSWSH_CODE="$(curl -sS -o /dev/null -w '%{http_code}' "${CURL_TLS_ARGS[@]}" \
  -H 'Connection: Upgrade' \
  -H 'Upgrade: websocket' \
  -H 'Sec-WebSocket-Version: 13' \
  -H "Sec-WebSocket-Key: ${WS_NONCE}" \
  -H 'Origin: https://evil.example' \
  'https://10.100.0.1:8443/ws/chat' || true)"
if [[ "${CSWSH_CODE}" != "403" ]]; then
  echo "FAIL: Expected HTTP 403 on evil Origin WebSocket handshake, got ${CSWSH_CODE}" >&2
  exit 1
fi
echo "PASS: CSWSH Origin rejection returned 403."

echo "[3/6] Checking unauthenticated REST probe rejection..."
UNAUTH_CODE="$(curl -sS -o /dev/null -w '%{http_code}' "${CURL_TLS_ARGS[@]}" \
  'https://10.100.0.1:8443/api/v1/sessions' || true)"
if [[ "${UNAUTH_CODE}" != "401" && "${UNAUTH_CODE}" != "403" ]]; then
  echo "FAIL: Expected 401/403 on unauthenticated REST request, got ${UNAUTH_CODE}" >&2
  exit 1
fi
echo "PASS: Unauthenticated REST probe rejected with ${UNAUTH_CODE}."

echo "[4/6] Verifying SSRF protection suite on deployed backend..."
"${AURA_ROOT}/app/backend/.venv/bin/pytest" \
  "${AURA_ROOT}/app/backend/tests/unit/test_ssrf_and_search.py" -q
echo "PASS: SSRF guard tests passed."

echo "[5/6] Checking secret file permissions & non-root service UIDs..."
check_mode() {
  local path="$1"
  local expected_re="$2"
  if [[ -f "${path}" ]]; then
    local mode
    mode="$(stat -c '%a' "${path}")"
    if [[ ! "${mode}" =~ ${expected_re} ]]; then
      echo "FAIL: Insecure permissions ${mode} on ${path}" >&2
      exit 1
    fi
  fi
}
check_mode "/etc/wireguard/wg0.conf" "^600$"
check_mode "${AURA_ROOT}/.env" "^600$"
check_mode "${AURA_ROOT}/certs/server.key" "^600$"

for svc_user in aura syncthing; do
  if id -u "${svc_user}" >/dev/null 2>&1; then
    uid="$(id -u "${svc_user}")"
    if [[ "${uid}" -eq 0 ]]; then
      echo "FAIL: Service user ${svc_user} has UID 0" >&2
      exit 1
    fi
  fi
done
echo "PASS: File modes (0600) and non-root UIDs verified."

echo "[6/6] Checking RAM headroom via free -m..."
free -m
USED_MB="$(free -m | awk '/^Mem:/ {print $3}')"
TOTAL_MB="$(free -m | awk '/^Mem:/ {print $2}')"
echo "Memory usage: ${USED_MB} MiB / ${TOTAL_MB} MiB"
if [[ "${USED_MB}" -ge 18432 ]]; then
  echo "WARN: RAM usage exceeds 18 GiB headroom target (${USED_MB} MiB)." >&2
fi
echo "ALL VPS SECURITY & RESOURCE AUDITS PASSED."
