"""The web server can read the SQLite database but never change it."""

import sqlite3
import warnings

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from meshview import database


@pytest_asyncio.fixture
async def web_database(monkeypatch, tmp_path):
    """Point the web server's engine at a file in tmp_path."""
    monkeypatch.setattr(database, "engine", None)
    monkeypatch.setattr(database, "async_session", None)
    path = tmp_path / "packets.db"
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        database.init_database(f"sqlite+aiosqlite:///{path}")
    yield path
    await database.engine.dispose()


def create_packets(path):
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE packet (id INTEGER)")
    connection.execute("INSERT INTO packet VALUES (1)")
    connection.commit()
    connection.close()


@pytest.mark.asyncio
async def test_reads_work(web_database):
    create_packets(web_database)

    async with database.async_session() as session:
        assert (await session.execute(text("SELECT id FROM packet"))).scalar() == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("statement", ["INSERT INTO packet VALUES (2)", "DROP TABLE packet"])
async def test_writes_are_refused(web_database, statement):
    create_packets(web_database)

    async with database.async_session() as session:
        with pytest.raises(OperationalError, match="readonly database"):
            await session.execute(text(statement))


@pytest.mark.asyncio
async def test_web_server_can_start_before_the_database_exists(web_database):
    async with database.async_session() as session:
        assert (await session.execute(text("SELECT 1"))).scalar() == 1
