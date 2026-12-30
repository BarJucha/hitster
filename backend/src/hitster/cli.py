"""CLI entry point invoked via `uv run hitster`."""

from __future__ import annotations

import uvicorn

from hitster.settings import get_settings


def run() -> None:
    """Start the Hitster server on the configured host and port."""
    settings = get_settings()
    print(
        f"\n  Hitster uruchamia się na: http://{settings.app_host}:{settings.app_port}\n"
        "  (Pamiętaj, aby otwierać adres z 127.0.0.1 zamiast localhost ze względu na Spotify OAuth)\n"
    )
    uvicorn.run(
        "hitster.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=False,
    )


if __name__ == "__main__":
    run()
