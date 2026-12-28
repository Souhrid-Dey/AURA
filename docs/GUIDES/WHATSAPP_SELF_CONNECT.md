# Guided Self-Connect: WhatsApp Bridge (Optional, Not Bundled)

> **Open-Core Note:** Built-in Telegram long-polling and scoped `channel` Bearer tokens ship in compiled **[`A.U.R.A v_0.8`](https://github.com/Souhrid-Dey/AURA/releases/tag/v_0.8)** installers (omitted from the public MIT reference baseline).

A.U.R.A takes a **Telegram-first** approach for its built-in zero-open-port messaging bridge (official Bot API, outbound HTTPS long-polling, strict allowlist). **WhatsApp is intentionally not bundled** into A.U.R.A's core binary because neither WhatsApp option is completely free of trade-offs.

You can connect **your own WhatsApp** cleanly as an **isolated external adapter** talking to A.U.R.A over `127.0.0.1` or WireGuard (`wg0`) using a **low-privilege `channel`-scoped Bearer token** (`chat`, `vault_read`, `vault_write`, `memory` — **never** `admin` or `tools_approve`).

---

## Step 1 — Create a Least-Privilege Channel Token in A.U.R.A

1. Add a scoped token entry to your `AURA_DEVICE_TOKENS_FILE` (outside Git, mode `0600`):
   ```text
   whatsapp-bridge:<SHA256_HEX_OF_RANDOM_TOKEN>:chat|vault_read|vault_write|memory
   ```
2. Reload A.U.R.A (or wait for hot-reload on file modification).
3. Verify the token **cannot** hit `/api/v1/devices` admin or `/api/v1/mcp/approvals` endpoints (`403 Forbidden`).

---

## Step 2 — Choose Your WhatsApp Adapter

### Option A — Self-Hosted FOSS Bridge (`whatsmeow` or `Baileys`)
- **Pros:** 100% FOSS, zero public inbound ports, runs locally or in an isolated container over `wg0`.
- **Important Risk:** Unofficial WhatsApp Web protocol clients **violate WhatsApp Terms of Service** and can result in temporary or permanent account bans. **Use a dedicated/secondary phone number only.**
- **Hardening rules:**
  - Run in a separate container/user with zero access to `AURA_DB_KEY`, `/opt/aura/data/`, or `/var/run/docker.sock`.
  - Allowlist **only your own sender JID** (drop all group chats and unknown senders).
  - Forward incoming text (or voice WAV → `/api/v1/speech/stt`) strictly to `https://10.100.0.1:8443` with your `whatsapp-bridge` Bearer token and pinned private CA.

### Option B — Official Meta WhatsApp Cloud API
- **Pros:** Zero account-ban risk; officially supported by Meta.
- **Trade-offs:** Requires a Meta Business account, a public HTTPS webhook endpoint (do **not** expose A.U.R.A directly — place a minimal webhook forwarder that verifies `X-Hub-Signature-256` and forwards over `wg0`), and paid template rules outside the 24-hour user-initiated window.

---

## Step 3 — Voice Notes & Safety Guardrails

- Voice notes sent from your allowlisted WhatsApp account follow the same **Voice-Note Capture → `Inbox.md`** path (Tier-1 auto-append with `/undo` snapshot in `$AURA_DATA_DIR/undo/`).
- High-risk actions (`overwrite`, `delete`, `schedule`, `admin`, `tools_approve`) are **blocked** on messaging tokens — always perform those inside your primary Windows/Android A.U.R.A app.
