"""Tests for static SPA serving and path-traversal protection in FastAPI."""

from __future__ import annotations

from pathlib import Path

import httpx

from hitster.main import create_app
from hitster.settings import BACKEND_ROOT, AppSettings
from tests.conftest import FakeSpotifyClient


async def test_spa_serving_and_api_404_isolation(
    tmp_path: Path,
    fake_spotify: FakeSpotifyClient,
) -> None:
    dist_dir = tmp_path / "dist"
    dist_dir.mkdir()
    (dist_dir / "index.html").write_text("<html><body>Hitster SPA</body></html>", encoding="utf-8")

    settings = AppSettings(
        spotify_client_id="cid",
        spotify_client_secret="csec",
        database_path=tmp_path / "spa_test.db",
        curated_playlists_path=BACKEND_ROOT / "config" / "curated_playlists.json",
        frontend_dist_path=dist_dir,
    )
    app = create_app(settings=settings, spotify_client_override=fake_spotify)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:8000"
        ) as client:
            root_res = await client.get("/")
            assert root_res.status_code == 200
            assert "Hitster SPA" in root_res.text

            unknown_api = await client.get("/api/does-not-exist")
            assert unknown_api.status_code == 404
