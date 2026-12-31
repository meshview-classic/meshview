"""The daily backup is complete, leaves no half files, and does not stop other work."""

import asyncio
import gzip
import json
import sqlite3
import threading
from contextlib import closing
from types import SimpleNamespace

import pytest


@pytest.fixture
def startdb(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # importing startdb opens its log file
    import startdb

    monkeypatch.setattr(startdb, "backup_status_file", str(tmp_path / "status.json"))
    return startdb


@pytest.fixture
def database(tmp_path):
    """A database with 1000 rows that are only in its -wal file. The connection stays open."""
    with closing(sqlite3.connect(tmp_path / "packets.db")) as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA wal_autocheckpoint=0")
        connection.execute("CREATE TABLE packet (id INTEGER PRIMARY KEY, payload BLOB)")
        connection.commit()
        connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        connection.executemany(
            "INSERT INTO packet (payload) VALUES (?)", [(b"hello %d" % i,) for i in range(1000)]
        )
        connection.commit()
        yield connection


def back_up(startdb, tmp_path):
    """Run a backup into tmp_path/backups and return its status."""
    url = f"sqlite+aiosqlite:///{tmp_path / 'packets.db'}"
    asyncio.run(startdb.backup_database(url, str(tmp_path / "backups")))
    return json.loads((tmp_path / "status.json").read_text())


def names(folder):
    return sorted(path.name for path in folder.iterdir())


def rows_in(backup_file, folder):
    """Unpack a backup alone into a new folder and count its rows."""
    folder.mkdir()
    (folder / "restored.db").write_bytes(gzip.decompress(backup_file.read_bytes()))
    with closing(sqlite3.connect(folder / "restored.db")) as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        return connection.execute("SELECT count(*) FROM packet").fetchone()[0]


def test_a_backup_has_the_rows_of_the_wal_file(startdb, database, tmp_path):
    status = back_up(startdb, tmp_path)
    assert status["status"] == "ok", status["error"]
    (backup_file,) = (tmp_path / "backups").iterdir()
    assert status["backup_file"] == str(backup_file)
    # packets.db alone, without its -wal file, is only a small part of the backup.
    original, compressed = status["original_size_bytes"], status["compressed_size_bytes"]
    assert original == len(gzip.decompress(backup_file.read_bytes()))
    assert original > (tmp_path / "packets.db").stat().st_size
    assert compressed == backup_file.stat().st_size
    assert status["compression_percent"] == round((1 - compressed / original) * 100, 1)
    assert rows_in(backup_file, tmp_path / "restored") == 1000


def test_a_folder_with_special_characters(startdb, tmp_path):
    folder = tmp_path / "50%41 #1?mode=x"
    folder.mkdir()
    with closing(sqlite3.connect(folder / "packets.db")) as connection:
        connection.execute("CREATE TABLE packet (id INTEGER PRIMARY KEY)")
    startdb.write_backup(folder / "packets.db", folder / "packets_backup_20260101_020000.db.gz")
    assert rows_in(folder / "packets_backup_20260101_020000.db.gz", tmp_path / "restored") == 0


def test_a_failed_backup_leaves_no_file(startdb, database, tmp_path, monkeypatch):
    backups = tmp_path / "backups"
    backups.mkdir()
    earlier = backups / "packets_backup_20260101_020000.db.gz"
    earlier.write_bytes(b"earlier")
    modes = {}

    def fail(source, target):
        modes.update({path.name: path.stat().st_mode & 0o777 for path in backups.iterdir()})
        target.write(b"half")
        raise OSError("No space left on device")

    monkeypatch.setattr(startdb.shutil, "copyfileobj", fail)
    status = back_up(startdb, tmp_path)
    assert (status["status"], status["error"]) == ("error", "No space left on device")
    assert names(backups) == [earlier.name]
    assert earlier.read_bytes() == b"earlier"

    # Private messages are in the temporary files too. `earlier` has the mode of a finished file.
    allowed = modes.pop(earlier.name)
    assert len(modes) >= 2
    assert all(mode & ~allowed == 0 for mode in modes.values())


def test_a_failed_backup_with_another_name_leaves_no_file(startdb, database, tmp_path, monkeypatch):
    backups = tmp_path / "backups"
    backups.mkdir()
    (backups / "notes.tmp").write_bytes(b"keep")

    def fail(source, target):
        for ending in ("-wal", "-shm", "-journal"):
            (backups / f"mine.db.tmp{ending}").write_bytes(b"half")
        raise OSError("No space left on device")

    monkeypatch.setattr(startdb.shutil, "copyfileobj", fail)
    with pytest.raises(OSError, match="No space left"):
        startdb.write_backup(tmp_path / "packets.db", backups / "mine.db.gz")
    assert names(backups) == ["notes.tmp"]


@pytest.mark.parametrize("missing", [0, 1])
def test_a_backup_starts_only_if_its_copy_fits(startdb, database, tmp_path, monkeypatch, missing):
    # On a full disk, Meshview could not store packets any more.
    needed = sum((tmp_path / name).stat().st_size for name in ("packets.db", "packets.db-wal"))
    asked = []

    def disk_usage(path):
        asked.append(path)
        return SimpleNamespace(free=needed - missing)

    monkeypatch.setattr(startdb.shutil, "disk_usage", disk_usage)
    status = back_up(startdb, tmp_path)

    assert asked == [tmp_path / "backups"]
    if missing:
        assert status["status"] == "error"
        assert "Not enough free space" in status["error"]
        assert str(tmp_path / "backups") in status["error"]
        assert names(tmp_path / "backups") == []
    else:
        assert status["status"] == "ok", status["error"]


def test_a_backup_folder_that_cannot_be_used(startdb, database, tmp_path):
    (tmp_path / "backups").write_text("a file, not a folder")
    status = back_up(startdb, tmp_path)
    assert status["status"] == "error" and status["error"]


def test_what_a_killed_backup_left_is_removed(startdb, database, tmp_path):
    backups = tmp_path / "backups"
    backups.mkdir()
    left = "packets_backup_20260101_020000.db"
    for name in (".tmp", ".tmp-journal", ".tmp-wal", ".tmp-shm", ".gz.tmp"):
        (backups / (left + name)).write_bytes(b"half")
    others = [
        "notes.tmp",
        "other_backup_20260101_020000.db.tmp",
        "packets_backup_20260101_020000.db.gz",
        "packets_backup_mine.tmp",
        "packets_backup_old_backup_20260101_020000.db.tmp",  # of packets_backup_old.db
    ]
    for name in others:
        (backups / name).write_bytes(b"keep")

    status = back_up(startdb, tmp_path)
    assert status["status"] == "ok", status["error"]
    new = status["backup_file"].rsplit("/", 1)[-1]
    assert names(backups) == sorted([*others, new])


def test_other_work_goes_on_during_a_backup(startdb, database, tmp_path, monkeypatch):
    other_work_done = threading.Event()
    waited = []

    def write_backup(db_file, backup_file):
        waited.append(other_work_done.wait(timeout=5))
        backup_file.write_bytes(b"")
        return 0

    async def other_work():
        other_work_done.set()

    async def both():
        url = f"sqlite+aiosqlite:///{tmp_path / 'packets.db'}"
        await asyncio.gather(startdb.backup_database(url, str(tmp_path / "backups")), other_work())

    monkeypatch.setattr(startdb, "write_backup", write_backup, raising=False)
    asyncio.run(both())
    assert waited == [True]


def test_a_damaged_copy_is_a_failed_backup(startdb, tmp_path):
    # SQLite copies a damaged database without an error.
    database_file = tmp_path / "packets.db"
    with closing(sqlite3.connect(database_file)) as connection:
        connection.execute("CREATE TABLE packet (id INTEGER PRIMARY KEY, payload BLOB)")
        connection.executemany("INSERT INTO packet (payload) VALUES (?)", [(b"x" * 200,)] * 1000)
        connection.commit()
        page_size = connection.execute("PRAGMA page_size").fetchone()[0]
    with open(database_file, "r+b") as file:
        file.seek(page_size * 20)
        file.write(b"\xff" * page_size * 3)
    backups = tmp_path / "backups"
    backups.mkdir()
    earlier = backups / "packets_backup_20260101_020000.db.gz"
    earlier.write_bytes(b"earlier")

    status = back_up(startdb, tmp_path)
    assert status["status"] == "error"
    assert "damaged" in status["error"]
    assert names(backups) == [earlier.name]


def test_a_folder_without_shared_memory(startdb, database, tmp_path, monkeypatch):
    # Some network shares have none. SQLite needs it to read a database in WAL mode, unless it is
    # the only one that uses it.
    connect = sqlite3.connect

    def connect_without(path, uri=False):
        if uri:
            return connect(path, uri=True)
        return connect(f"{path.as_uri()}?vfs=unix-none", uri=True)

    monkeypatch.setattr(startdb.sqlite3, "connect", connect_without)
    status = back_up(startdb, tmp_path)
    monkeypatch.undo()
    assert status["status"] == "ok", status["error"]
    assert rows_in(tmp_path / "backups" / status["backup_file"], tmp_path / "restored") == 1000
