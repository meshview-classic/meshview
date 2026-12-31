"""Meshview says when its backups do not work, and when the last good one was."""

import asyncio
import datetime
import gzip
import json
import logging
import os
import sqlite3
import time
from contextlib import closing
from types import SimpleNamespace

import pytest

from meshview.backup_health import backup_warning, last_good_at

NOW = datetime.datetime(2026, 12, 31, 12, tzinfo=datetime.UTC)
POSTGRES = "postgresql+asyncpg://user:pass@db.internal/meshview"


def ago(**time):
    return (NOW - datetime.timedelta(**time)).isoformat()


@pytest.mark.parametrize(
    "status, expected",
    [
        ({"status": "error", "last_good_at": ago(hours=1)}, True),
        ({"status": "error"}, True),
        ({"status": "ok", "last_good_at": ago(days=1)}, False),
        ({"status": "ok", "last_good_at": ago(days=2, minutes=1)}, True),
        ({"status": "ok", "last_good_at": ago(hours=-1)}, False),
        ({"status": "ok", "last_good_at": ago(days=-2)}, True),
        ({"status": "ok", "completed_at": ago(days=1)}, False),
        ({"status": "ok", "completed_at": ago(days=3)}, True),
        ({"status": "ok"}, False),
        ({"status": "running", "last_good_at": ago(days=1)}, False),
        ({"status": "running", "last_good_at": ago(days=3)}, True),
        ({"status": "running", "last_good_at": ago(days=1), "failed_before": True}, True),
        ({"status": "unknown", "waiting_since": ago(days=1)}, False),
        ({"status": "unknown", "waiting_since": ago(days=3)}, True),
        ({"status": "unknown", "last_good_at": ago(days=1), "waiting_since": ago(days=3)}, False),
        ({"status": "unknown"}, False),
        ({"status": "unsupported", "last_good_at": ago(days=3)}, False),
        ({}, False),
    ],
)
def test_when_to_warn(status, expected):
    assert backup_warning(status, NOW) is expected


@pytest.mark.parametrize(
    "status, expected",
    [
        ({"last_good_at": "2026-12-31T12:00:00+00:00"}, NOW),
        ({"last_good_at": "2026-12-31T14:00:00+02:00"}, NOW),
        ({"last_good_at": "2026-12-31T12:00:00"}, NOW),
        ({"status": "ok", "completed_at": "2026-12-31T12:00:00+00:00"}, NOW),
        ({"status": "error", "completed_at": "2026-12-31T12:00:00+00:00"}, None),
        ({"last_good_at": 5}, None),
        ({"last_good_at": "yesterday"}, None),
        ({"last_good_at": None}, None),
        ({}, None),
    ],
)
def test_the_last_good_backup(status, expected):
    assert last_good_at(status) == expected


@pytest.fixture
def startdb(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # importing startdb opens its log file
    import startdb

    monkeypatch.setattr(startdb, "backup_status_file", str(tmp_path / "status.json"))
    with closing(sqlite3.connect(tmp_path / "packets.db")) as connection:
        connection.execute("CREATE TABLE packet (id INTEGER PRIMARY KEY)")
    (tmp_path / "backups").mkdir()
    return startdb


@pytest.fixture
def url(tmp_path):
    return f"sqlite+aiosqlite:///{tmp_path / 'packets.db'}"


def read_status(tmp_path):
    return json.loads((tmp_path / "status.json").read_text())


def write_status(tmp_path, status):
    text = status if isinstance(status, str) else json.dumps(status)
    (tmp_path / "status.json").write_text(text)


def back_up(startdb, url, tmp_path):
    asyncio.run(startdb.backup_database(url, str(tmp_path / "backups")))
    return read_status(tmp_path)


def prepare(startdb, url, tmp_path):
    startdb.prepare_backup_status(url, str(tmp_path / "backups"))
    return read_status(tmp_path)


def warnings(caplog):
    return [
        record.message
        for record in caplog.records
        if record.levelno == logging.WARNING and "daily backup is not working" in record.message
    ]


def fail(source, target):
    raise OSError("No space left on device")


def recently(**time):
    return (datetime.datetime.now(datetime.UTC) - datetime.timedelta(**time)).isoformat()


def is_now(text):
    age = datetime.datetime.now(datetime.UTC) - datetime.datetime.fromisoformat(text)
    return abs(age) < datetime.timedelta(minutes=1)


def test_a_failure_does_not_forget_the_last_good_backup(
    startdb, url, tmp_path, monkeypatch, caplog
):
    good = back_up(startdb, url, tmp_path)
    assert good["last_good_at"] == good["completed_at"]
    assert good["waiting_since"] is None
    assert warnings(caplog) == []

    monkeypatch.setattr(startdb.shutil, "copyfileobj", fail)
    for _ in range(2):
        failed = back_up(startdb, url, tmp_path)
        assert (failed["status"], failed["last_good_at"]) == ("error", good["last_good_at"])
    assert len(warnings(caplog)) == 2
    assert "The daily backup is not working. Last good backup: 20" in warnings(caplog)[0]


def test_a_running_backup_remembers_the_last_good_one(startdb, url, tmp_path, monkeypatch):
    good = back_up(startdb, url, tmp_path)
    seen = []

    def write_backup(db_file, backup_file):
        seen.append(read_status(tmp_path))
        raise OSError("stop here")

    monkeypatch.setattr(startdb, "write_backup", write_backup)
    back_up(startdb, url, tmp_path)
    assert (seen[0]["status"], seen[0]["last_good_at"]) == ("running", good["last_good_at"])


def test_a_failure_without_any_good_backup(startdb, url, tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(startdb.shutil, "copyfileobj", fail)
    assert back_up(startdb, url, tmp_path)["last_good_at"] is None
    assert warnings(caplog)[0].endswith("Last good backup: none")


def test_the_first_start(startdb, url, tmp_path, caplog):
    status = prepare(startdb, url, tmp_path)
    assert (status["status"], status["last_good_at"]) == ("unknown", None)
    assert is_now(status["waiting_since"])
    assert warnings(caplog) == []


def test_backups_never_started(startdb, url, tmp_path, caplog):
    since = recently(days=3)
    write_status(tmp_path, {"status": "unknown", "waiting_since": since})
    assert prepare(startdb, url, tmp_path)["waiting_since"] == since
    assert len(warnings(caplog)) == 1


def test_an_update_after_a_good_backup(startdb, url, tmp_path, caplog):
    completed = recently(hours=5)
    old = {"status": "ok", "completed_at": completed, "backup_file": "x.db.gz"}
    write_status(tmp_path, old)
    status = prepare(startdb, url, tmp_path)
    assert status["last_good_at"] == completed
    assert status.items() >= old.items()
    assert warnings(caplog) == []


def test_an_update_after_a_failed_backup(startdb, url, tmp_path, caplog):
    made_at = datetime.datetime(2026, 5, 2, tzinfo=datetime.UTC)
    for day in ("20260501", "20260502"):
        path = tmp_path / "backups" / f"packets_backup_{day}_020000.db.gz"
        with gzip.open(path, "wb") as file:
            file.write((tmp_path / "packets.db").read_bytes())
        os.utime(path, (made_at.timestamp(), made_at.timestamp()))
    write_status(tmp_path, {"status": "error", "completed_at": recently(hours=5)})
    status = prepare(startdb, url, tmp_path)
    assert (status["status"], last_good_at(status)) == ("error", made_at)
    assert len(warnings(caplog)) == 1


def test_a_killed_backup_failed(startdb, url, tmp_path, caplog):
    good = recently(hours=20)
    write_status(tmp_path, {"status": "running", "completed_at": None, "last_good_at": good})
    status = prepare(startdb, url, tmp_path)
    assert (status["status"], status["last_good_at"]) == ("error", good)
    assert status["error"]
    assert len(warnings(caplog)) == 1


DEEP = "[" * 200_000


@pytest.mark.parametrize("damaged", ["[]", "{not json", '{"last_good_at": 5}', '"ok"', "", DEEP])
def test_a_status_file_that_makes_no_sense(startdb, url, tmp_path, damaged):
    write_status(tmp_path, damaged)
    status = prepare(startdb, url, tmp_path)
    assert (status["status"], status["last_good_at"]) == ("unknown", None)
    assert is_now(status["waiting_since"])
    write_status(tmp_path, damaged)
    assert back_up(startdb, url, tmp_path)["status"] == "ok"


@pytest.mark.parametrize("zone", ["America/New_York", "Asia/Tokyo"])
@pytest.mark.parametrize("last_good", ["0001-01-01T00:00:00+00:00", "9999-12-31T23:00:00+00:00"])
def test_a_time_at_the_end_of_the_calendar(startdb, url, tmp_path, monkeypatch, zone, last_good):
    monkeypatch.setenv("TZ", zone)
    time.tzset()
    try:
        write_status(tmp_path, {"status": "error", "last_good_at": last_good})
        prepare(startdb, url, tmp_path)
        monkeypatch.setattr(startdb.shutil, "copyfileobj", fail)
        assert back_up(startdb, url, tmp_path)["status"] == "error"
    finally:
        monkeypatch.undo()
        time.tzset()


def test_an_unknown_error_does_not_stop_the_start(startdb, url, tmp_path, monkeypatch, caplog):
    def broken(*args):
        raise RuntimeError("nobody thought of this")

    monkeypatch.setattr(startdb, "own_backups", broken)
    startdb.prepare_backup_status(url, str(tmp_path / "backups"))
    assert "nobody thought of this" in caplog.text


def test_the_warning_stays_while_the_next_backup_runs(startdb, url, tmp_path, monkeypatch):
    back_up(startdb, url, tmp_path)
    seen = []

    def write_backup(db_file, backup_file):
        seen.append(backup_warning(read_status(tmp_path), datetime.datetime.now(datetime.UTC)))
        raise OSError("stop here")

    monkeypatch.setattr(startdb, "write_backup", write_backup)
    back_up(startdb, url, tmp_path)
    back_up(startdb, url, tmp_path)
    assert seen == [False, True]


def test_a_backup_folder_that_is_missing(startdb, url, tmp_path):
    (tmp_path / "backups").rmdir()
    assert prepare(startdb, url, tmp_path)["status"] == "unknown"


def test_postgresql_never_warns(startdb, tmp_path, caplog):
    write_status(tmp_path, {"status": "error"})
    assert prepare(startdb, POSTGRES, tmp_path) == {"status": "error"}
    assert back_up(startdb, POSTGRES, tmp_path)["status"] == "unsupported"
    assert warnings(caplog) == []


SQLITE = "sqlite+aiosqlite:////srv/meshview/packets.db"


@pytest.fixture
def health(monkeypatch, tmp_path):
    """Returns the backup part of /health for a status file, which can also be missing."""
    from meshview.web_api import api

    def read(status=None, enabled="True", database=SQLITE):
        config = {
            "logging": {"db_cleanup_logfile": str(tmp_path / "dbcleanup.log")},
            "cleanup": {"backup_enabled": enabled},
            "database": {"connection_string": database},
        }
        monkeypatch.setattr(api, "CONFIG", config)
        if status is not None:
            text = status if isinstance(status, str) else json.dumps(status)
            (tmp_path / "dbbackup.status.json").write_text(text)
        backup = api._get_backup_health()
        assert "/srv/" not in json.dumps(backup) and str(tmp_path) not in json.dumps(backup)
        return backup

    return read


def test_health_after_a_good_backup(health):
    good = recently(hours=3)
    backup = health({"status": "ok", "last_good_at": good, "waiting_since": None})
    assert (backup["status"], backup["warning"], backup["last_good_at"]) == ("ok", False, good)
    assert backup["last_run"] == {"status": "ok"}


def test_health_after_a_failure(health):
    good = recently(hours=30)
    failed = {"status": "error", "error": "No file /srv/x", "last_good_at": good}
    failed["failed_before"] = True
    backup = health(failed)
    assert (backup["status"], backup["warning"], backup["last_good_at"]) == ("error", True, good)
    assert backup["last_run"] == {"status": "error", "error": "Backup failed"}


@pytest.mark.parametrize(
    "status, expected",
    [
        ({"status": "ok", "last_good_at": recently(days=3)}, True),
        ({"status": "running", "last_good_at": recently(days=1)}, False),
        ({"status": "unknown", "waiting_since": recently(days=3)}, True),
        ({"status": "ok", "last_good_at": "/srv/x"}, False),
    ],
)
def test_health_warns_of_old_backups(health, status, expected):
    assert health(status)["warning"] is expected


def test_health_before_the_first_backup(health):
    without_a_file = health()
    assert without_a_file["status"] == "unknown"
    assert (without_a_file["warning"], without_a_file["last_good_at"]) == (False, None)
    assert health({"status": "unknown", "waiting_since": recently(days=1)}) == without_a_file


@pytest.mark.parametrize("damaged", ["[]", "{not json", '"ok"', ""])
def test_health_with_a_status_file_that_makes_no_sense(health, damaged):
    backup = health(damaged)
    assert (backup["status"], backup["warning"], backup["last_good_at"]) == ("error", True, None)
    assert backup["error"] == "Unable to read backup status"


@pytest.mark.parametrize("status", [None, "{not json", {"status": "error"}])
def test_health_does_not_warn_without_backups(health, status):
    assert health(status, enabled="False")["warning"] is False
    assert health(status, database=POSTGRES)["warning"] is False


def test_a_failed_backup_leaves_meshview_healthy(health, monkeypatch):
    # Docker or a load balancer could restart or drop a server that says otherwise.
    from meshview.web_api import api

    class Session:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *error):
            pass

        async def execute(self, query):
            return SimpleNamespace(scalar=lambda: None)

    monkeypatch.setattr(api.database, "async_session", Session, raising=False)
    health({"status": "error"})
    response = asyncio.run(api.health_check(None))
    answer = json.loads(response.text)
    assert (response.status, answer["status"]) == (200, "healthy")
    assert answer["backup"]["warning"] is True
