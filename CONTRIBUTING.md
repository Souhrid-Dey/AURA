# Contributing to A.U.R.A

Thank you for helping improve **A.U.R.A**! Please read this guide carefully so whether you are **customizing A.U.R.A for yourself**, **forking**, or **opening a Pull Request**, everything stays clean, secure, and conflict-free.

---

## Users vs. Developers: Do You Even Need to Edit Code?

| Goal | Recommended Approach |
| :--- | :--- |
| **Use A.U.R.A & customize models, context size, persona, or voice speed** | **Do not modify repository files.** Configure external files inside `$AURA_DATA_DIR` (`user_config.json`, `persona.md`, `.env`) or **Connection & Keys** in the app. See [docs/CONFIGURATION.md](./docs/CONFIGURATION.md). |
| **Maintain personal UI tweaks or experimental forks** | **Fork** the repository on GitHub and maintain your changes cleanly on your own branch while pulling upstream `main`. |
| **Contribute bug fixes, docs, tests, or new FOSS features** | **Fork -> Branch -> Pull Request** against `main` following the workflow below. Direct pushes to `main` are reserved/protected. |

---

## Non-Negotiable Architecture Rules

Every Pull Request must respect A.U.R.A's core invariants:

1. **100% FOSS Only:** No paid APIs, proprietary SDKs, closed SaaS relays, or telemetry trackers.
2. **Zero Public Exposure & Fail-Closed Security:**
   - Never bind backend/LLM/search/GUI services to `0.0.0.0` or skip TLS/Bearer/CSWSH checks.
   - Preserve SSRF DNS validation, `/vault` symlink/traversal jails, `.sync-conflict-*` exclusion, zero LLM shell tools, and `<external_data trust="untrusted_data">` delimiters.
   - Preserve digest pinning (`@sha256:` for Docker images in `infra/`, SHA-256 checksums in `client/assets/asset_manifest.json`) and zero Watchtower / zero `docker.sock`.
3. **Unfiltered Answers:** Never add moralizing filters, SafeSearch censorship (`safe_search: 0`), or factual alterations onto LLM or web search outputs.
4. **Zero Secrets or Runtime Files in Git:** Never commit `.env`, WireGuard keys, TLS keys, SQLite/LanceDB files, `.onnx`/`.gguf` models, real IPs, or personal notes.
5. **Cross-Platform Line Endings:** Preserve `LF` (`\n`) on scripts, Python, YAML, Dockerfiles, Markdown, and systemd files per [`.gitattributes`](./.gitattributes).

---

## Development Setup & Pull Request Workflow

### 1. Fork & Create a Topic Branch
```bash
git clone https://github.com/<your-username>/AURA.git
cd AURA
git checkout -b feat/short-descriptive-name
```
*(Follow conventional branch/commit prefixes such as `feat/...`, `fix/...`, `perf/...`, `docs/...`, `sec/...`.)*

### 2. Local Toolchain Setup
- **Backend:** Python `3.12+` with `pip install -e ./backend` and `pip install -r requirements-dev.txt` inside `backend/.venv`.
- **Client:** Flutter stable (`flutter pub get` inside `client/`).
- **Quality & Security Tools:** `ruff`, `shellcheck`, `pre-commit install`, `gitleaks`.

### 3. Write Tests First (TDD)
- Add or update unit/integration tests before implementing changes (`backend/tests/`, `tests/`, or `client/test/`).
- Keep functions modular, avoid duplicating logic, and update relevant docs (`README.md`, `docs/`) if user-visible behavior changes.

### 4. Verify Locally Before Opening a PR
Run every check cleanly and ensure zero warnings or errors:

```powershell
# Repo state & secret scan
git status --short
gitleaks detect --source . --config .gitleaks.toml --verbose

# Python backend, schema contracts, infra templates & hygiene
.\backend\.venv\Scripts\python.exe -m pytest tests\ backend\tests\ -v
.\backend\.venv\Scripts\ruff.exe check backend\

# Shell script lint (Linux/Bash)
shellcheck infra\firewall\setup_ufw.sh infra\scripts\bootstrap_vps.sh infra\scripts\configure_vps.sh infra\backup\aura-backup.sh scripts\audit_vps.sh

# Flutter client
Set-Location client
flutter analyze
flutter test
Set-Location ..
```

### 5. Submit Pull Request
Open your PR against `main` using [`.github/PULL_REQUEST_TEMPLATE.md`](./.github/PULL_REQUEST_TEMPLATE.md), summarizing **what** changed, **why**, and pasting verification results (never paste secrets or private outputs). CI checks in [`.github/workflows/ci.yml`](./.github/workflows/ci.yml) run automatically on every PR.
