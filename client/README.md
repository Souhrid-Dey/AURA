# AURA Flutter Client (MIT Reference Tree)

Cross-platform Windows desktop and Android client for **AURA** featuring:
- Private-CA TLS-pinned `wss://` streaming & `https://` REST client (`AuraWsClient`, `AuraRestClient`, Pairing Card import)
- OS-backed secret & preference storage (`flutter_secure_storage` — Windows DPAPI / Android Keystore)
- Frameless Purple Neural branding, Obsidian Dark / Studio Light theme, 2nd-Brain `MemoriesSheet`, and FOSS Markdown renderer with code copy
- Dual background `Isolate` voice engine via `sherpa_onnx` (`Silero-VAD`, `Moonshine-tiny-en int8`, `VITS vits-ljs` default + opt-in `kokoro` profile) and gapless `mp_audio_stream` playback (`QueuedAudioPlayer`)
- Option A echo-safe mic gating, Mic VU meter, Push-to-Talk, manual **Stop** flush, and **Headphones** full-duplex barge-in
- On-device `DistilBERT GoEmotions int8` (`flutter_onnxruntime`) sentiment classifier with `Raw Tone` bypass
- SHA-256 verified runtime asset downloader (`assets/asset_manifest.json`: `11` defaults + opt-in `kokoro`)

*(Compiled `v_0.4.2` releases from `AURA-Product` add `Control Room`, `Libraries.dev` / `thinking-orbs` motion widgets, `Voice Presets`, `Ctrl+Space` global hotkey, `Smart Turn v3.2`, 3-way barge-in, `SetupWizard`, and Ed25519 `UpdateService`.)*
