# AURA User Guide (Simple Step-by-Step Walkthrough)

Welcome to **AURA**! This guide explains how to install, connect, and use AURA in everyday language—no programming knowledge required once the server is running.

---

## 1. Installing & Opening the App

- **Windows:** Run `AURA-Setup-v_0.4.2-win64.exe` (or `AURA.exe` from the portable ZIP) downloaded from [Releases](https://github.com/Souhrid-Dey/AURA/releases).
- **Android:** Install `AURA-android-arm64-v8a-v_0.4.2.apk` on your phone (grant microphone permission when using voice modes).

---

## 2. First-Time Pairing (Takes 30 Seconds)

When connecting to your own AURA backend (either locally on Windows or over WireGuard to your VPS):

1. *(VPS Users Only)* Open the **WireGuard** app on your computer or phone and toggle your AURA tunnel **ON**.
2. Open **AURA** and tap the **Shield icon (`Connection & Keys`)** in the top-right corner.
3. Fill in the three connection fields from your setup Pairing Card:
   - **Server Base URL:** `https://127.0.0.1:8443` (same PC) or `https://10.100.0.1:8443` (VPS via WireGuard).
   - **Device Bearer Token:** Your device's secret token.
   - **Pinned Private CA PEM:** Paste the entire text inside `ca.crt` (including `-----BEGIN CERTIFICATE-----` and `-----END CERTIFICATE-----`).
4. *(Optional)* Scroll down inside the same sheet to set your preferred **Default I/O Mode**, **Reasoning Mode**, **Voice Speed** (`0.75x`–`1.50x`), and default toggles.
5. Tap **Save Secure Credentials & Defaults**. AURA connects right away without needing a restart.

---

## 3. Downloading Offline Voice & Sentiment Models

The first time you open AURA, a banner appears at the top:

> *"Offline voice & sentiment models are not downloaded yet."*

Tap **Download Models**. AURA fetches the compact open-source voice and mood models (`Silero-VAD`, `Moonshine STT`, `VITS`, and `DistilBERT GoEmotions`) once into your device's private app storage, checks every file against a built-in cryptographic SHA-256 fingerprint, and enables voice immediately.

---

## 4. Choosing How You Talk & Listen (`Control Room` + 4 Modes)

Switch smoothly from the **Control Room** between:

- **`Chat` (`Text ↔ Text` / Mic):** Type or dictate questions and read replies silently beside the matching mini orb.
- **`Answer` (`Text → Speech`):** Type questions and listen as AURA speaks replies aloud sentence by sentence.
- **`Talk` (`Speech ↔ Speech`):** Full hands-free voice conversation with the expanded Purple Neural orb and rainbow voice-wave bar.
- **Voice Presets & Hotkey:** Open **Settings** to pick `Warm Natural`, `Calm & Concise`, `Crisp Assistant`, or `Deep Studio` (plus Speed, Pitch, global dictation hotkey `Ctrl+Space`, and opt-in `Kokoro-82M` / `Smart Turn v3` / `SraVaani 1.5` Indic fallback).

### Speaker vs. Headphones Mode
- **Using Speakers (`Headphones` OFF):** While AURA is talking, your microphone pauses automatically so AURA never hears its own voice and loops. To cut AURA off mid-sentence, tap the red **Stop** button.
- **Wearing Headphones (`Headphones` ON):** Tap **Headphones** to enable **Full-Duplex Barge-In**—you can interrupt AURA anytime just by speaking.

---

## 5. Smart Modes & Toggles Explained

- **`Auto` (Recommended):** AURA uses the fast model (`qwen3:4b`) for casual chat and voice, and automatically switches to the deep thinking model (`deepseek-r1:14b`) when you ask complex, analytical, or coding questions.
- **`Fast` / `Deep`:** Force instant answers (`Fast`) or deep multi-step reasoning (`Deep`). In `Deep` mode, tap **Thinking** on AURA's reply card to inspect its step-by-step reasoning.
- **`Vault RAG`:** Reads relevant Markdown notes from your synced Obsidian/Markdown vault before answering and displays `Vault:` source chips.
- **`Web Search`:** Runs a live private web search through your self-hosted SearXNG instance and cites `Web:` sources.
- **`Raw Tone`:** Disables local mood detection so replies stay completely plain/neutral.
- **`Save to Vault`:** Found at the bottom of any assistant answer—saves the response cleanly as a new Markdown note inside `vault/inbox/`.

---

## 6. Conversations History & Encrypted Backups

- **Session Drawer:** Tap the top-left **Menu icon (`☰`)** to start a **New Chat**, switch back to an older conversation, or delete old threads.
- **Decrypting a Backup Off-Host (VPS Deployments):** Your VPS creates daily encrypted snapshots (`aura-backup-*.tar.gz.age`) using only your public key. To restore a snapshot safely on your personal computer using your offline private key (`aura-backup-key.txt`):
  ```bash
  age -d -i aura-backup-key.txt -o aura-backup.tar.gz aura-backup-20261215.tar.gz.age
  tar -xzf aura-backup.tar.gz
  ```

---

## 7. Optimal Device Count in Your Private Ecosystem

- **Recommended Sweet Spot (`2–5` Devices):** Pairing **1–2 Windows PCs** and **1–3 Android phones/tablets** gives crisp voice responsiveness and near-zero Syncthing note edit conflicts.
- **Practical Ceiling (`8–10` Registered Devices, `1–2` Active Concurrently):** While WireGuard (`10.100.0.0/24`) supports over two hundred IP addresses, a single `24 GB` Ollama VPS processes LLM turns sequentially when heavy models run—so keeping concurrent active chats to 1–2 at a time (and avoiding editing the exact same Markdown file offline across 3+ devices simultaneously) preserves seamless latency.
