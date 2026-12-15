"""CLI entrypoint launching the AURA FastAPI orchestrator over Uvicorn."""

from __future__ import annotations

import uvicorn

from aura_core.api.app import create_app
from aura_core.config.settings import load_settings


def main() -> None:
    settings = load_settings()
    app = create_app(settings=settings)
    uvicorn_kwargs: dict[str, object] = {
        "host": settings.aura_bind_host,
        "port": settings.aura_port,
        "log_level": "info",
    }
    if settings.aura_tls_cert and settings.aura_tls_key:
        uvicorn_kwargs["ssl_certfile"] = str(settings.aura_tls_cert)
        uvicorn_kwargs["ssl_keyfile"] = str(settings.aura_tls_key)
    uvicorn.run(app, **uvicorn_kwargs)  # type: ignore[arg-type]


if __name__ == "__main__":
    main()
