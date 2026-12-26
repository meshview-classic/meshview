"""Load sample.config.ini for the tests, so they do not need or read a local config.ini."""

import os
import pathlib
import sys
import uuid
import warnings

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.engine.url import make_url
from sqlalchemy.ext.asyncio import create_async_engine

_argv = sys.argv
sys.argv = [
    _argv[0],
    "--config",
    str(pathlib.Path(__file__).parent.parent / "sample.config.ini"),
]
try:
    import meshview.config  # noqa: F401
finally:
    sys.argv = _argv


@pytest_asyncio.fixture(params=["sqlite", "postgresql"])
async def real_database(request, monkeypatch, tmp_path):
    """Connect the web server and the database process to one empty, migrated database."""
    # Imported here because meshview.config must be loaded first, as above.
    from meshview import database, migrations, mqtt_database, mqtt_store

    server = None
    if request.param == "sqlite":
        url = f"sqlite+aiosqlite:///{tmp_path / 'packets.db'}"
    else:
        server_url = os.environ.get("TEST_POSTGRES_URL")
        if not server_url:
            pytest.skip("TEST_POSTGRES_URL is not set")
        server = create_async_engine(server_url, isolation_level="AUTOCOMMIT")
        name = f"meshview_test_{uuid.uuid4().hex}"
        async with server.connect() as connection:
            await connection.execute(text(f"CREATE DATABASE {name}"))
            # Five and a half hours from UTC, so a local hour and a local day are both wrong.
            await connection.execute(text(f"ALTER DATABASE {name} SET timezone TO 'Asia/Kolkata'"))
        url = make_url(server_url).set(database=name).render_as_string(hide_password=False)

    # monkeypatch puts the old engines and sessions back afterwards.
    for module in (database, mqtt_database):
        for attribute in ("engine", "async_session"):
            monkeypatch.setattr(module, attribute, None, raising=False)
    monkeypatch.setattr(mqtt_store, "MQTT_GATEWAY_CACHE", set())
    monkeypatch.setattr(mqtt_store, "GATEWAY_PRESETS", {})

    try:
        with warnings.catch_warnings():
            # About alembic.ini, not about what is tested here.
            warnings.filterwarnings("ignore", "No path_separator", DeprecationWarning)
            migrations.run_migrations(url)
        mqtt_database.init_database(url)
        database.init_database(url)
        yield request.param
    finally:
        for module in (database, mqtt_database):
            if module.engine is not None:
                await module.engine.dispose()
        if server is not None:
            async with server.connect() as connection:
                await connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
            await server.dispose()
