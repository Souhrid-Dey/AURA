# A.U.R.A User Guide (Everyday Walkthrough)

Welcome to **A.U.R.A**. This guide walks you from downloading the installer to daily voice-and-text use—no coding or terminal knowledge required for normal operation.

---

## 1. Download & Install

- **Windows 10/11 (x64):** Download the latest **Windows Installer (`.exe`)** from [Releases](https://github.com/Souhrid-Dey/A.U.R.A/releases/latest) (or scan the QR code in the [README](../README.md)).
- **Android:** Download the latest **`arm64-v8a` APK** from [Releases](https://github.com/Souhrid-Dey/A.U.R.A/releases/latest) and grant microphone permission when using voice modes.

---

## 2. Guided Setup Wizard (First Launch)

On a brand-new install, A.U.R.A launches a chronological, checkbox-driven **6-step Setup Wizard** with plain-English tooltips:[^1]

1. **Choose Your Path**
   - **New User — Fresh Oracle Cloud VPS (Default):** Generates a personalized `cloud-init.yaml` and WireGuard config right on your device using real `X25519` keys (zero secrets leave your device). Paste `cloud-init.yaml` into Oracle Cloud VM creation, then run the backend bootstrap once to finish Syncthing and SearXNG.
   - **Already Have a VPS:** On Windows, use 1-tap allowlisted SSH buttons (`Probe`, `Bootstrap`, `Apply Model Config`, `Configure wg0 & CA`, `Audit`) with zero arbitrary shell execution and without saving your SSH key path.
   - **Add Device (6-Digit PIN):** On an already-paired device, open **Settings → Paired Devices → Mint 5-Min PIN**, connect WireGuard on the new phone/PC, and redeem the PIN for a unique revocable token.
   - **Local Self-Hosted (`>= 16 GB` RAM PC):** Skip cloud hosting completely (`Fast` + `Unfiltered` fit smoothly on 16 GB; `Deep 26B-A4B Q4_K_M` needs `>= 24 GB` RAM). An `8 GB` Android phone acts as a thin client over WireGuard.
2. **Official WireGuard App:** Install the free official **WireGuard** app (Windows or Google Play), import `client-peer.conf` (`AllowedIPs = 10.100.0.0/24`, `PersistentKeepalive = 25`), toggle it **ON**, and tap **Test Connection**.
3. **Auth, Private CA & Default Brain Mode:** Import your **Pairing Card JSON** (or enter URL, Bearer token, and `ca.crt`), then pick **Fast**, **Unfiltered**, or **Deep** as your default mode.
4. **Vault, Offline Assets & Optional Add-Ons:** Link your Obsidian vault folder (copy `infra/syncthing/.stignore.template` to `<vault>/.stignore` so `Private/` stays local-only), tap **Download Models** once for the compact offline voice/sentiment baseline, and review optional integrations (MCP, Telegram, Indic speech, opt-in disk encryption).
5. **Interrupted or Lost Connection Midway?** Restarting opens your normal **Home / Control Room** (never trapping you in the wizard) and places a **pending-setup count badge on the Settings icon**. Tap Settings anytime to open **Resume Setup Wizard** or edit any field individually.

---

## 3. Automatic Updates

Whenever a new signed release is published, A.U.R.A verifies its Ed25519 manifest automatically at startup, displays a **one-time update notification popup**, and keeps a subtle **semi-transparent matching-tone ribbon** at the top of the UI until you install or dismiss it. Every download is SHA-256 verified before launching. *(You can also tap **Check Updates** inside **Settings** anytime.)*

---

## 4. Using `Control Room`, `Talk`, `Answer` & `Chat`

- **`Control Room`:** One-tap command strip with **Fast**, **Unfiltered**, **Deep**, Vault RAG, Unfiltered Web, Unfiltered Answer, Temp Chat (`/nomem`), Remember, Recall Memory, Summarize, Push to Note, Upload, and History.
- **`Talk`:** Full-screen hands-free voice stage with the frameless **Purple Neural** particle orb and live 11-bar voice-wave indicator.
- **`Answer`:** Type a question while keeping the orb above; hear the answer spoken sentence by sentence.
- **`Chat`:** Text or mic stream with the matching mini orb beside both `AURA` and the latest reply, plus **Copy**, **Speak Aloud**, **Pin Memory**, **Save to Vault**, **Regenerate**, Undo toast on note saves, Grounding badge, and Tier-2 Approve/Deny banner.

### Speaker vs. Headphones Mode & Hotkey
- **Speakers (`Headphones` OFF):** Gates the microphone during playback to prevent echo. Tap **Stop** anytime to flush audio and cancel generation.
- **Headphones (`Headphones` ON):** Enables 3-way barge-in — speak mid-sentence to soft-pause or interrupt; A.U.R.A adapts using only the spoken prefix.
- **Mic & Dictation:** Tap to toggle or hold for WhatsApp-style Push-to-Talk; configure your desktop global hotkey (default `Ctrl+Space`) inside **Settings**.

---

## 5. Offline Voice Baseline & Optional Multilingual Speech

Tap **Download Models** once on the top banner to fetch and SHA-256 verify the **11 compact offline baseline assets** (`Silero-VAD`, `Moonshine-tiny-en int8`, `VITS vits-ljs`, and `DistilBERT GoEmotions int8`). Larger neural/Indic models remain **off until enabled** to keep default downloads small and idle memory near zero:[^2]
- **Kokoro-82M (`kokoro_natural`):** Natural on-device English neural voice selectable in **Settings → Voice**.
- **Smart Turn v3.2:** `8.68 MB` semantic end-of-turn detector preventing premature cutoffs.
- **SraVaani 1.5 INT8 + AI4Bharat Indic Parler-TTS (Host-Side):** Enables Indic & Hinglish STT (`en`, `hinglish`, `hi`, `bn`, `mr`, `kn`, `gu`, `bho`, `mai`, `mag`) and expressive persona delivery presets.

---

## 6. Inline Shortcuts, Personalization & Backups

- **Inline Shortcuts:** `/fast`, `/deep`, `/think`, `/local`, `/remember <fact>`, `/forget <topic>`, `/nomem`, `/undo [rel_path]`, `/skill <name>`, and `#folder`. Notes tagged `#private` / `aura: private` or placed inside `Private/` are excluded from RAG and Syncthing.
- **Personalization:** Toggle OLED Dark / Studio Light, set your name & bio, drag the **Factful ↔ Creative** slider, and pick a voice preset (`Warm Natural`, `Calm & Concise`, `Crisp Assistant`, `Deep Studio`).
- **Messaging & MCP:** Manage read-only MCP connectors in **Settings → Vault & MCP**. Optional Telegram uses zero-open-port outbound long-polling; WhatsApp is guided self-connect only ([WHATSAPP_SELF_CONNECT.md](./GUIDES/WHATSAPP_SELF_CONNECT.md)).
- **Optimal Device Count:** **2–5 paired Windows/Android devices** (up to 8–10 registered) keeps sync fast and conflict-free.
- **Restoring Offline Backups:** Decrypt daily `age` snapshots off-host using your offline private key:
  ```bash
  age -d -i aura-backup-key.txt -o aura-backup.tar.gz aura-backup-YYYYMMDD.tar.gz.age
  tar -xzf aura-backup.tar.gz
  ```

---

## Citations

[^1]: The 6-step resumable Setup Wizard and startup update popup/ribbon live on the private build branch ahead of the next tagged release; manual Pairing Card import remains available in [`AURA v_0.7`](https://github.com/Souhrid-Dey/A.U.R.A/releases/tag/v_0.7) under **Settings**.
[^2]: Dual-path Indic speech upgrades and voice presets were introduced in [`AURA v_0.5`](https://github.com/Souhrid-Dey/A.U.R.A/releases/tag/v_0.5).
