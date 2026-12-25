"""/api/nodes says when the database fails, so that it does not look like a mesh without nodes."""

import time

import pytest
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from meshview import database, web
from meshview.models import Base, Node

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


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "query",
    [
        "node_id=99999999999999999999",
        "node_id=-99999999999999999999",
        "node_id=abc",
        "node_id=",
        "days_active=",
        "days_active=999999999",  # its microseconds do not fit the column
        "days_active=99999999999999999999",
        "days_active=-99999999999999999999",
    ],
)
async def test_impossible_filter_finds_nothing(monkeypatch, query):
    # The database is not asked: PostgreSQL refuses values that do not fit the column.
    monkeypatch.setattr(database, "async_session", fail)
    async with TestClient(TestServer(web.create_app())) as client:
        response = await client.get(f"/api/nodes?{query}")

        assert response.status == 200
        assert await response.json() == {"nodes": []}


@pytest.mark.asyncio
async def test_filters_still_find_nodes(monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session = async_sessionmaker(engine)
    monkeypatch.setattr(database, "async_session", session)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session() as db:
            db.add(Node(id="!00000005", node_id=5, last_seen_us=time.time_ns() // 1000))
            await db.commit()
        async with TestClient(TestServer(web.create_app())) as client:
            for query, found in {
                "node_id=5": [5],
                "node_id=6": [],
                "days_active=3": [5],
                "days_active=1000000": [5],
                "days_active=abc": [5],
                "node_id=5&days_active=3": [5],
            }.items():
                response = await client.get(f"/api/nodes?{query}")
                nodes = (await response.json())["nodes"]
                assert [node["node_id"] for node in nodes] == found, query
    finally:
        await engine.dispose()
