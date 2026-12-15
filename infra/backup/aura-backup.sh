#!/usr/bin/env bash
set -euo pipefail
umask 077

AURA_ROOT="${AURA_ROOT:-/opt/aura}"
DB_PATH="${AURA_ROOT}/data/aura.db"
LANCEDB_DIR="${AURA_ROOT}/data/lancedb"
VAULT_DIR="${AURA_ROOT}/vault"
RECIPIENTS_FILE="${AURA_ROOT}/backup_recipients.txt"
BACKUP_DIR="${AURA_ROOT}/backups"
STAMP="$(date -u +%Y%m%d-%H%M%S)"

if [[ ! -s "${RECIPIENTS_FILE}" ]]; then
  echo "ERROR: Missing asymmetric age recipients file: ${RECIPIENTS_FILE}" >&2
  exit 1
fi

mkdir -p "${BACKUP_DIR}"
STAGING="$(mktemp -d "${BACKUP_DIR}/staging.XXXXXX")"
trap 'rm -rf "${STAGING}"' EXIT

# 1. Online WAL-safe SQLite/SQLCipher backup (never raw cp on active .db)
if [[ -f "${DB_PATH}" ]]; then
  if command -v sqlcipher >/dev/null 2>&1; then
    sqlcipher "${DB_PATH}" ".backup '${STAGING}/aura.db'"
  else
    sqlite3 "${DB_PATH}" ".backup '${STAGING}/aura.db'"
  fi
fi

# 2. Snapshot LanceDB directory and Markdown vault
if [[ -d "${LANCEDB_DIR}" ]]; then
  tar -cf "${STAGING}/lancedb.tar" -C "${AURA_ROOT}/data" lancedb
fi
if [[ -d "${VAULT_DIR}" ]]; then
  tar -cf "${STAGING}/vault.tar" -C "${AURA_ROOT}" vault
fi

# 3. Asymmetric age encryption (public recipients key only; private decryption key stays off-VPS)
OUT_ARCHIVE="${BACKUP_DIR}/aura-backup-${STAMP}.tar.gz.age"
tar -czf - -C "${STAGING}" . | age -R /opt/aura/backup_recipients.txt -o "${OUT_ARCHIVE}"
chmod 0600 "${OUT_ARCHIVE}"

# 4. Retain 7 days of encrypted snapshots
find "${BACKUP_DIR}" -maxdepth 1 -type f -name 'aura-backup-*.tar.gz.age' -mtime +7 -delete

echo "Encrypted backup created: ${OUT_ARCHIVE}"
echo "Sync off-host over wg0 (pull from Windows/workstation): scp aura@10.100.0.1:${OUT_ARCHIVE} ."
