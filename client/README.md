# AURA Flutter Client

Cross-platform Windows desktop and Android client for **AURA** featuring:
- Private-CA TLS-pinned `wss://` streaming & `https://` REST client (`AuraWsClient`, `AuraRestClient`)
- OS-backed secret & preference storage (`flutter_secure_storage` — Windows DPAPI / Android Keystore)
- Background `Isolate` voice engine via `sherpa_onnx` (`Silero-VAD`, `Moonshine-tiny-en int8`, `VITS vits-ljs` + `tts_normalizer`) and gapless `mp_audio_stream` playback (`QueuedAudioPlayer`)
- Option A echo-safe mic gating + manual **Stop** flush + **Headphones** full-duplex barge-in
- On-device `DistilBERT GoEmotions int8` (`flutter_onnxruntime`) sentiment classifier with `Raw Tone` bypass
- SHA-256 verified runtime asset downloader (`assets/asset_manifest.json`)

## Commands

```powershell
flutter pub get
flutter analyze
flutter test
flutter build windows --release
flutter build apk --split-per-abi --release
```

For full setup and connection instructions, see the root [README.md](../README.md) and [User Guide](../docs/USER_GUIDE.md).
