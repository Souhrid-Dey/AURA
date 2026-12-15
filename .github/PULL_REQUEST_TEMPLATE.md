## Summary
<!-- Briefly describe what this PR fixes or adds and why -->

## Category
- [ ] Bug fix
- [ ] New feature (100% FOSS dependencies only)
- [ ] Security hardening / Infrastructure
- [ ] Documentation update

## Security & Hygiene Checklist (Required)
- [ ] Verified **zero** secrets, `.env` files, keys, private IPs, SQLite/LanceDB files, or ONNX/GGUF model weights are staged or committed
- [ ] Verified changes preserve **zero public exposure** (`127.0.0.1` or `10.100.0.0/24` only), Bearer + anti-CSWSH checks, SSRF guards, and vault jails
- [ ] Verified changes keep LLM/SearXNG answers **unfiltered** (no censorship/moralizing layers)
- [ ] Preserved LF line endings (`*.sh`, `*.py`, `*.yml`, `*.conf`, `*.template`)
- [ ] Added or updated unit/integration tests cleanly

## Verification Output
- `pytest tests/ backend/tests/ -v`:
- `ruff check backend/`:
- `flutter analyze` & `flutter test`:
- `shellcheck` (if shell scripts modified):
- `gitleaks protect --staged --config .gitleaks.toml`:
