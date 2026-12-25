"""The web server waits for a database upgrade however long it takes."""

import pytest

from meshview import migrations


@pytest.mark.asyncio
async def test_a_long_upgrade_is_waited_for(monkeypatch):
    checks = 0

    async def is_database_up_to_date(engine, database_url):
        nonlocal checks
        checks += 1
        if checks == 5:
            raise OSError("database is locked")
        return checks > 100

    async def revision(*args):
        return "abc"

    monkeypatch.setattr(migrations, "is_database_up_to_date", is_database_up_to_date)
    monkeypatch.setattr(migrations, "get_current_revision", revision)
    monkeypatch.setattr(migrations, "get_head_revision", revision)

    await migrations.wait_for_migrations(None, "", retry_delay=0)

    assert checks == 101
