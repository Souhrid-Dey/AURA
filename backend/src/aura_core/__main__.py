"""CLI entrypoint launching AURA Uvicorn server or encrypted database backup."""

from __future__ import annotations

import argparse
import ssl
from pathlib import Path

import uvicorn

from aura_core.api.app import create_app
from aura_core.config.settings import AuraSettings, load_settings
from aura_core.storage.db import DatabaseStore


def run_backup(settings: AuraSettings, dest_path: Path) -> Path:
    """Create an online integrity-checked encrypted SQLCipher backup at `dest_path`."""
    store = DatabaseStore(
        db_path=settings.db_path,
        db_key=settings.aura_db_key,
        allow_plaintext_dev=settings.aura_dev_allow_plaintext_db,
    )
    store.init()
    try:
        store.verify_integrity()
        store.backup_to(dest_path)
    finally:
        store.close()
    return dest_path


def run_server(settings: AuraSettings) -> None:
    """Launch the AURA FastAPI orchestrator over Uvicorn."""
    app = create_app(settings=settings)
    uvicorn_kwargs: dict[str, object] = {
        "host": settings.aura_bind_host,
        "port": settings.aura_port,
        "log_level": "info",
        "ws_ping_interval": 30.0,
        "ws_ping_timeout": 30.0,
        "ws_max_size": 1_048_576,
    }
    if settings.aura_tls_cert and settings.aura_tls_key:
        uvicorn_kwargs["ssl_certfile"] = str(settings.aura_tls_cert)
        uvicorn_kwargs["ssl_keyfile"] = str(settings.aura_tls_key)
    if settings.aura_tls_client_ca:
        uvicorn_kwargs["ssl_ca_certs"] = str(settings.aura_tls_client_ca)
        uvicorn_kwargs["ssl_cert_reqs"] = ssl.CERT_REQUIRED
    uvicorn.run(app, **uvicorn_kwargs)  # type: ignore[arg-type]


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="aura_core")
    sub = parser.add_subparsers(dest="command")
    backup_p = sub.add_parser("backup", help="Create encrypted online SQLCipher backup")
    backup_p.add_argument("--dest", required=True, type=Path, help="Output DB backup path")
    args = parser.parse_args(argv)

    settings = load_settings()
    if args.command == "backup":
        out = run_backup(settings, args.dest)
        print(f"Backup verified: {out}")
        return
    run_server(settings)


if __name__ == "__main__":
    main()
