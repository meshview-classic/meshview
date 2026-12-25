"""/api/nodes says when the database fails, so that it does not look like a mesh without nodes."""

import pytest
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from meshview import database, web
from meshview.models import Base

SECRET = "unable to open /srv/private/packets.db"


def fail():
    raise RuntimeError(SECRET)


@pytest.mark.asyncio
async def test_database_failure_is_an_error(monkeypatch, caplog):
    monkeypatch.setattr(database, "async_session", fail)
    async with TestClient(TestServer(web.create_app())) as client:
        response = await client.get("/api/nodes")

        assert response.status == 500
        assert await response.json() == {"error": "Failed to fetch nodes"}
    assert SECRET in caplog.text


@pytest.mark.asyncio
async def test_empty_mesh_is_not_an_error(monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    monkeypatch.setattr(database, "async_session", async_sessionmaker(engine))
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with TestClient(TestServer(web.create_app())) as client:
            response = await client.get("/api/nodes")

            assert response.status == 200
            assert await response.json() == {"nodes": []}
    finally:
        await engine.dispose()
