"""Only Meshview's own old backups are deleted, only after a new one, and only if the config says so."""

import asyncio
import configparser
import datetime
import errno
import gzip
import json
import logging
import os
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent

with closing(sqlite3.connect(":memory:")) as connection:
    connection.execute("CREATE TABLE packet (id INTEGER PRIMARY KEY, payload BLOB)")
    connection.executemany("INSERT INTO packet (payload) VALUES (?)", [(b"x" * 200,)] * 1000)
    connection.commit()
    DATABASE = connection.serialize()


@pytest.fixture
def startdb(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # importing startdb opens its log file
    import startdb

    monkeypatch.setattr(startdb, "backup_status_file", str(tmp_path / "status.json"))
    return startdb


@pytest.fixture
def backups(tmp_path):
    with closing(sqlite3.connect(tmp_path / "packets.db")) as connection:
        connection.execute("CREATE TABLE packet (id INTEGER PRIMARY KEY)")
    folder = tmp_path / "backups"
    folder.mkdir()
    return folder


def name(day):
    return f"packets_backup_{day}_020000.db.gz"


def write(path, stored_name):
    with open(path, "wb") as raw, gzip.GzipFile(stored_name, "wb", fileobj=raw) as file:
        file.write(DATABASE)
    return path.name


def own(folder, day):
    """A backup as Meshview Classic 1.2.0 and older write it."""
    with gzip.open(folder / name(day), "wb") as file:
        file.write(DATABASE)
    return name(day)


def own_tmp(folder, day):
    """A backup as Meshview Classic 1.2.1 and newer write it, under another name first."""
    with gzip.open(folder / f"{name(day)}.tmp", "wb") as file:
        file.write(DATABASE)
    (folder / f"{name(day)}.tmp").rename(folder / name(day))
    return name(day)


def back_up(startdb, tmp_path, keep=None):
    """Run a real backup and return its status and the name of its file."""
    url = f"sqlite+aiosqlite:///{tmp_path / 'packets.db'}"
    asyncio.run(startdb.backup_database(url, str(tmp_path / "backups"), keep))
    status = json.loads((tmp_path / "status.json").read_text())
    return status, Path(status["backup_file"]).name


def names(folder):
    return sorted(path.name for path in folder.iterdir())


@pytest.mark.parametrize(
    "value, expected, warns",
    [
        (None, None, False),
        ("", None, False),
        ("  ", None, False),
        ("0", None, True),
        ("-3", None, True),
        ("14 days", None, True),
        ("14 # two weeks", None, True),
        ("1.5", None, True),
        ("abc", None, True),
        ("१४", None, True),
        ("9999999", None, True),
        ("1", 1, False),
        (" 14 ", 14, False),
    ],
)
def test_the_setting(startdb, caplog, value, expected, warns):
    cleanup = {} if value is None else {"backups_to_keep": value}
    assert startdb.read_backups_to_keep(cleanup) == expected
    assert [record.levelno for record in caplog.records] == [logging.WARNING] * warns


@pytest.mark.parametrize("config", ["sample.config.ini", "container/config.ini"])
def test_the_sample_configs(startdb, config):
    parser = configparser.ConfigParser()
    parser.read(ROOT / config, encoding="utf-8")
    assert startdb.read_backups_to_keep(parser["cleanup"]) == 14


def test_only_the_newest_stay(startdb, backups, tmp_path):
    for day in ("20260103", "20260101", "20260105"):
        own(backups, day)
    for day in ("20260104", "20260102"):
        own_tmp(backups, day)
    status, new = back_up(startdb, tmp_path, keep=3)
    assert status["status"] == "ok", status["error"]
    assert names(backups) == [name("20260104"), name("20260105"), new]


def test_without_the_setting_all_stay(startdb, backups, tmp_path):
    earlier = [own(backups, f"202601{day:02d}") for day in range(1, 31)]
    _, new = back_up(startdb, tmp_path)
    assert names(backups) == [*earlier, new]


def test_keep_one_leaves_the_new_one(startdb, backups, tmp_path):
    own(backups, "20260101")
    own_tmp(backups, "20260102")
    _, new = back_up(startdb, tmp_path, keep=1)
    assert names(backups) == [new]


def test_a_failed_backup_deletes_nothing(startdb, backups, tmp_path, monkeypatch):
    earlier = [own(backups, "20260101"), own(backups, "20260102")]

    def fail(source, target):
        raise OSError("No space left on device")

    monkeypatch.setattr(startdb.shutil, "copyfileobj", fail)
    status, _ = back_up(startdb, tmp_path, keep=1)
    assert status["status"] == "error"
    assert names(backups) == earlier


def by_hand(folder):
    return write(folder / name("20200101"), "packets.db")


def without_a_stored_name(folder):
    return write(folder / name("20200101"), "")


def renamed(folder):
    own(folder, "20191231")
    (folder / name("20191231")).rename(folder / name("20200101"))
    return name("20200101")


def impossible_date(folder):
    return own(folder, "20209999")


def other_database(folder):
    path = folder / "packets_backup_old_backup_20200101_020000.db.gz"
    return write(path, path.name.removesuffix(".gz"))


def longer_name(folder):
    path = folder / "my_packets_backup_20200101_020000.db.gz"
    return write(path, path.name.removesuffix(".gz"))


def no_gzip(folder):
    (folder / name("20200101")).write_bytes(b"something else")
    return name("20200101")


def empty(folder):
    (folder / name("20200101")).write_bytes(b"")
    return name("20200101")


def link(folder):
    elsewhere = folder.parent / "elsewhere"
    elsewhere.mkdir()
    own(elsewhere, "20200101")
    (folder / name("20200101")).symlink_to(elsewhere / name("20200101"))
    return name("20200101")


def a_folder(folder):
    (folder / name("20200101")).mkdir()
    return name("20200101")


def packed_with_gzip(folder):
    """By hand, but with the command gzip on a copy with such a name. It names its system."""
    write(folder / name("20200101"), name("20200101").removesuffix(".gz"))
    packed = bytearray((folder / name("20200101")).read_bytes())
    packed[9] = 3
    (folder / name("20200101")).write_bytes(packed)
    return name("20200101")


def cut_off(folder):
    """What 1.2.0 and older left when they were killed: they wrote under the final name."""
    path = folder / own(folder, "20260301")
    path.write_bytes(path.read_bytes()[:-100])
    return path.name


def half_a_database(folder):
    """The same after an error: the gzip file is whole, what is in it is not."""
    with gzip.open(folder / name("20260301"), "wb") as file:
        file.write(DATABASE[: len(DATABASE) // 2])
    return name("20260301")


def no_database(folder):
    with gzip.open(folder / name("20260301"), "wb") as file:
        file.write(b"something else")
    return name("20260301")


@pytest.mark.parametrize(
    "make",
    [
        by_hand,
        without_a_stored_name,
        renamed,
        impossible_date,
        other_database,
        longer_name,
        no_gzip,
        empty,
        link,
        a_folder,
        packed_with_gzip,
        cut_off,
        half_a_database,
        no_database,
    ],
)
def test_what_stays_and_does_not_count(startdb, backups, tmp_path, make):
    kept = make(backups)
    own(backups, "20200202")  # is deleted, so the deletion did run
    newest = own(backups, "20260101")
    _, new = back_up(startdb, tmp_path, keep=2)
    assert names(backups) == sorted([kept, newest, new])
    if make is link:
        assert (backups / kept).is_symlink()
        assert names(tmp_path / "elsewhere") == [kept]


def test_a_date_ahead_stays_and_does_not_count(startdb, backups, tmp_path):
    ahead = datetime.datetime.now() + datetime.timedelta(days=2)
    ahead = own(backups, ahead.strftime("%Y%m%d"))
    own(backups, "20260101")
    newest = own(backups, "20260102")
    _, new = back_up(startdb, tmp_path, keep=2)
    assert names(backups) == sorted([newest, new, ahead])


def test_the_new_backup_stays_with_a_clock_that_is_behind(startdb, backups, tmp_path):
    for day in ("20260101", "20260102", "20260103"):
        own(backups, day)
    new = own_tmp(backups, "19700101")
    startdb.remove_old_backups(tmp_path / "packets.db", backups / new, 2)
    assert names(backups) == [new, name("20260103")]


def test_nothing_is_deleted_without_the_new_backup(startdb, backups, tmp_path):
    earlier = [own(backups, "20260101"), own(backups, "20260102")]
    startdb.remove_old_backups(tmp_path / "packets.db", backups / name("20260103"), 1)
    assert names(backups) == earlier


def test_a_file_that_cannot_be_deleted(startdb, backups, tmp_path, monkeypatch, caplog):
    stuck = own(backups, "20260101")
    own(backups, "20260102")
    unlink = Path.unlink

    def refuse(path, missing_ok=False):
        if path.name == stuck:
            raise PermissionError("Operation not permitted")
        unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", refuse)
    status, new = back_up(startdb, tmp_path, keep=1)
    assert status["status"] == "ok", status["error"]
    assert names(backups) == [stuck, new]
    assert [stuck in r.message for r in caplog.records if r.levelno == logging.WARNING] == [True]


def test_a_folder_that_cannot_be_listed(startdb, backups, tmp_path, monkeypatch, caplog):
    earlier = own(backups, "20260101")

    def write_backup(db_file, backup_file):
        shutil.copy(backups / earlier, backup_file)
        monkeypatch.setattr(Path, "iterdir", refuse)
        return 1

    def refuse(path):
        raise PermissionError("Permission denied")

    monkeypatch.setattr(startdb, "write_backup", write_backup)
    status, new = back_up(startdb, tmp_path, keep=1)
    monkeypatch.undo()
    assert status["status"] == "ok", status["error"]
    assert names(backups) == [earlier, new]
    assert any(r.levelno == logging.WARNING for r in caplog.records)


def test_an_incomplete_backup_is_named_in_the_log(startdb, backups, tmp_path, caplog):
    incomplete = cut_off(backups)
    back_up(startdb, tmp_path, keep=1)
    assert any(incomplete in r.message and "incomplete" in r.message for r in caplog.records)


def test_a_backup_that_cannot_be_read_is_named_in_the_log(
    startdb, backups, tmp_path, monkeypatch, caplog
):
    locked = own(backups, "20260101")
    linked = link(backups)
    real = os.open

    def refuse(path, *args, **kwargs):
        if Path(path).name == locked:
            raise PermissionError(errno.EACCES, "Permission denied")
        return real(path, *args, **kwargs)

    monkeypatch.setattr(startdb.os, "open", refuse)
    status, new = back_up(startdb, tmp_path, keep=1)
    assert status["status"] == "ok", status["error"]
    assert {locked, linked, new} <= set(names(backups))
    lines = [r.message for r in caplog.records if locked in r.message]
    assert len(lines) == 1 and "Permission denied" in lines[0], lines
    # A link is not Meshview's own backup.
    assert not any(linked in r.message for r in caplog.records)


@pytest.mark.parametrize("make", [a_folder, link])
def test_what_is_no_file_is_not_opened_or_named(startdb, backups, tmp_path, caplog, make):
    other = make(backups)
    before = os.listdir("/dev/fd")
    assert startdb.own_backups(tmp_path / "packets.db", backups) == []
    assert len(os.listdir("/dev/fd")) == len(before)
    assert not any(other in r.message for r in caplog.records)


def test_nothing_is_deleted_before_the_new_backup_is_on_the_disk(
    startdb, backups, tmp_path, monkeypatch
):
    earlier = own(backups, "20260101")

    def fsync(descriptor):
        raise OSError(errno.EIO, "Input/output error")

    monkeypatch.setattr(startdb.os, "fsync", fsync)
    status, _ = back_up(startdb, tmp_path, keep=1)
    assert status["status"] == "error"
    assert names(backups) == [earlier]


def test_a_file_system_without_fsync(startdb, backups, tmp_path, monkeypatch):
    def fsync(descriptor):
        raise OSError(errno.EINVAL, "Invalid argument")

    monkeypatch.setattr(startdb.os, "fsync", fsync)
    status, _ = back_up(startdb, tmp_path)
    assert status["status"] == "ok", status["error"]
