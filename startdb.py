import asyncio
import datetime
import errno
import gzip
import json
import logging
import os
import re
import shutil
import sqlite3
import stat
import zlib
from collections.abc import Mapping
from contextlib import closing
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.engine.url import make_url

from meshview import migrations, models, mqtt_database, mqtt_reader, mqtt_store
from meshview.backup_health import backup_warning, last_good_at, parse_time
from meshview.config import CONFIG
from meshview.deps import check_optional_deps

# -------------------------
# Basic logging configuration
# -------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(filename)s:%(lineno)d [pid:%(process)d] %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

# -------------------------
# Logging for cleanup
# -------------------------
cleanup_logger = logging.getLogger("dbcleanup")
cleanup_logger.setLevel(logging.INFO)
cleanup_logfile = CONFIG.get("logging", {}).get("db_cleanup_logfile", "dbcleanup.log")
file_handler = logging.FileHandler(cleanup_logfile)
file_handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s [%(levelname)s] %(message)s')
file_handler.setFormatter(formatter)
cleanup_logger.addHandler(file_handler)
cleanup_status_file = str(Path(cleanup_logfile).with_suffix(".status.json"))
backup_status_file = str(Path(cleanup_logfile).with_name("dbbackup.status.json"))


# -------------------------
# Helper functions
# -------------------------
def get_bool(config, section, key, default=False):
    return str(config.get(section, {}).get(key, default)).lower() in ("1", "true", "yes", "on")


def get_int(config, section, key, default=0):
    try:
        return int(config.get(section, {}).get(key, default))
    except ValueError:
        return default


def _rowcount(value):
    return value if value is not None and value >= 0 else None


async def _delete_rows(session, model, *conditions) -> int | None:
    """Delete once per condition and count the rows, or None when a count is unknown.

    One delete with the conditions joined by OR does not finish on PostgreSQL when many packets are
    old.
    """
    counts = []
    for condition in conditions:
        result = await session.execute(
            delete(model).where(condition),
            # Nothing is loaded in this session. By default SQLAlchemy would fetch every
            # deleted key to keep it up to date.
            execution_options={"synchronize_session": False},
        )
        counts.append(_rowcount(result.rowcount))
    return None if None in counts else sum(counts)


def write_cleanup_status(status: dict) -> None:
    status_path = Path(cleanup_status_file)
    tmp_path = status_path.with_suffix(f"{status_path.suffix}.tmp")
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(status, f, indent=2)
        tmp_path.replace(status_path)
    except Exception as e:
        cleanup_logger.warning(f"Failed to write cleanup status file: {e}")


def write_backup_status(status: dict) -> None:
    status_path = Path(backup_status_file)
    tmp_path = status_path.with_suffix(f"{status_path.suffix}.tmp")
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(status, f, indent=2)
        tmp_path.replace(status_path)
    except Exception as e:
        cleanup_logger.warning(f"Failed to write backup status file: {e}")


def read_backup_status() -> dict:
    """What the last backup wrote, or an empty status if there is nothing to read."""
    try:
        with open(backup_status_file, encoding="utf-8") as f:
            status = json.load(f)
    except FileNotFoundError:
        return {}
    except Exception as e:  # deeply nested JSON raises a RecursionError
        cleanup_logger.warning(f"Failed to read backup status file: {e}")
        return {}
    return status if isinstance(status, dict) else {}


def _iso(time: datetime.datetime | None) -> str | None:
    return time.isoformat() if time else None


def warn_about_backups(status: dict) -> None:
    now = datetime.datetime.now(datetime.UTC)
    if not backup_warning(status, now):
        return
    last_good = "none"
    if good := last_good_at(status):
        try:
            last_good = good.astimezone().strftime("%Y-%m-%d %H:%M")
        except (OverflowError, ValueError, OSError):  # year 1 or 9999, from a damaged file
            last_good = good.isoformat()
        hours = int((now - good).total_seconds() // 3600)
        if hours >= 48:
            last_good += f" ({hours // 24} days ago)"
        elif hours >= 0:
            last_good += f" ({hours} h ago)"
    cleanup_logger.warning(f"The daily backup is not working. Last good backup: {last_good}")


# -------------------------
# Shared DB lock
# -------------------------
db_lock = asyncio.Lock()


# -------------------------
# Database backup function
# -------------------------
def _remove_unfinished(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError as e:
        cleanup_logger.warning(f"Could not remove the unfinished backup {path}: {e}")


def _remove_killed_backups(db_file: Path, backup_dir: Path) -> None:
    """Remove what killed backups of this database left, and nothing else."""
    name = re.compile(
        re.escape(db_file.stem) + r"_backup_\d{8}_\d{6}\.db(\.gz)?\.tmp(-wal|-shm|-journal)?"
    )
    for path in list(backup_dir.iterdir()):
        if name.fullmatch(path.name):
            _remove_unfinished(path)


def _check_free_space(db_file: Path, backup_dir: Path) -> None:
    """Stop if the copy does not fit. A full disk also stops Meshview from storing packets."""
    needed = db_file.stat().st_size
    wal_file = db_file.with_name(f"{db_file.name}-wal")
    if wal_file.exists():
        needed += wal_file.stat().st_size
    free = shutil.disk_usage(backup_dir).free
    if needed > free:
        raise OSError(
            f"Not enough free space in {backup_dir}: the backup needs {needed / (1024 * 1024):.2f} MB "
            f"for a copy of the database, and {free / (1024 * 1024):.2f} MB are free"
        )


def _write_to_disk(path: Path) -> None:
    """Wait until a file is on the disk. Not every file system can do that."""
    with open(path, "rb+") as file:
        try:
            os.fsync(file.fileno())
        except OSError as e:
            if e.errno not in (errno.EINVAL, errno.ENOSYS, errno.ENOTSUP):
                raise


def write_backup(db_file: Path, backup_file: Path) -> int:
    """Write a compressed copy of a SQLite database that is in use. Blocks until it is done.

    Returns the size of the copy before it was compressed.
    """
    # They can be as large as the database.
    _remove_killed_backups(db_file, backup_file.parent)
    _check_free_space(db_file, backup_file.parent)

    compressed = backup_file.with_name(f"{backup_file.name}.tmp")
    copy = backup_file.with_name(f"{backup_file.name.removesuffix('.gz')}.tmp")
    try:
        # SQLite's own copy, because the newest data is in the -wal file and not in db_file.
        source_uri = f"{db_file.resolve().as_uri()}?mode=ro"
        with (
            closing(sqlite3.connect(source_uri, uri=True)) as source,
            closing(sqlite3.connect(copy)) as target,
        ):
            # Without this, reading a copy in WAL mode needs shared memory, which some network
            # shares lack.
            target.execute("PRAGMA locking_mode=EXCLUSIVE")
            source.backup(target)
            # A damaged database is copied without an error.
            result = target.execute("PRAGMA quick_check(1)").fetchone()[0]
            if result != "ok":
                raise sqlite3.DatabaseError(f"The copy of the database is damaged: {result}")
        size = copy.stat().st_size
        with open(copy, "rb") as f_in, gzip.open(compressed, "wb", compresslevel=9) as f_out:
            shutil.copyfileobj(f_in, f_out)
        # Old backups are deleted next, so a power cut must not take this one.
        _write_to_disk(compressed)
        compressed.replace(backup_file)
        return size
    finally:
        _remove_unfinished(compressed)
        for ending in ("", "-wal", "-shm", "-journal"):
            _remove_unfinished(copy.with_name(f"{copy.name}{ending}"))


def read_backups_to_keep(cleanup: Mapping[str, str]) -> int | None:
    """How many of its own backups Meshview keeps, or None for all. A wrong value keeps all."""
    value = cleanup.get("backups_to_keep", "").strip()
    if not value:
        return None
    if re.fullmatch(r"[0-9]{1,6}", value) and int(value) > 0:
        return int(value)
    cleanup_logger.warning(
        f"Expected a whole number from 1 up for [cleanup] backups_to_keep, not {value!r}. "
        "Keeping all backups."
    )
    return None


def _name_inside(path: Path) -> str | None:
    """The file name that Python stored in a gzip file, or None if it is no such file, or a link."""
    try:
        # O_NONBLOCK: opening a pipe would wait for its other end.
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            if not stat.S_ISREG(os.fstat(descriptor).st_mode):
                return None
            header = os.read(descriptor, 1024)
        finally:
            os.close(descriptor)
    except OSError as e:
        if e.errno != errno.ELOOP:  # a link
            cleanup_logger.warning(f"{path.name} cannot be read: {e}. It stays and does not count.")
        return None
    # Method 8, and 8 as the only flag: a name follows the 10 bytes, up to a zero byte. Python
    # writes 255 as the system, the command gzip another number.
    if header[:4] != b"\x1f\x8b\x08\x08" or header[9:10] != b"\xff" or b"\0" not in header[10:]:
        return None
    return header[10:].split(b"\0", 1)[0].decode("latin-1")


def _is_complete(path: Path) -> bool:
    """Whether a backup can be unpacked and holds a whole database, by the size in its header."""
    try:
        with gzip.open(path, "rb") as file:
            header = file.read(100)
            size = len(header)
            while chunk := file.read(1024 * 1024):
                size += len(chunk)
    except (OSError, EOFError, zlib.error):
        return False
    if len(header) < 100 or not header.startswith(b"SQLite format 3\0"):
        return False
    page_size = int.from_bytes(header[16:18])
    pages = int.from_bytes(header[28:32])
    return size >= pages * (65536 if page_size == 1 else page_size)


def own_backups(db_file: Path, backup_dir: Path) -> list[Path]:
    """The backups that Meshview itself made of this database, newest first.

    Backups by hand can have the same kind of name, but another one inside. A date ahead of now
    comes from a wrong clock, and would make the file the newest one for good.
    """
    name = re.compile(re.escape(db_file.stem) + r"_backup_([0-9]{8}_[0-9]{6})\.db\.gz")
    latest = datetime.datetime.now() + datetime.timedelta(days=1)
    found = []
    for path in backup_dir.iterdir():
        match = name.fullmatch(path.name)
        if not match:
            continue
        try:
            made_at = datetime.datetime.strptime(match[1], "%Y%m%d_%H%M%S")
        except ValueError:
            continue
        if made_at > latest:
            continue
        name_inside = _name_inside(path)
        if name_inside == path.name.removesuffix(".gz"):
            # Up to 1.2.0, a backup was written under its final name, and a failed one stayed.
            if not _is_complete(path):
                cleanup_logger.info(f"{path.name} is incomplete. It stays and does not count.")
                continue
        elif name_inside != f"{path.name}.tmp":
            continue
        found.append((made_at, path))
    return [path for _, path in sorted(found, reverse=True)]


def remove_old_backups(db_file: Path, new_backup: Path, keep: int | None) -> None:
    """Delete Meshview's own oldest backups, so that `keep` are left with the new one."""
    if keep is None or not new_backup.is_file():
        return
    try:
        others = [
            path for path in own_backups(db_file, new_backup.parent) if path.name != new_backup.name
        ]
    except OSError as e:
        cleanup_logger.warning(f"Could not look for old backups: {e}")
        return
    for path in others[max(keep, 1) - 1 :]:
        try:
            path.unlink()
            cleanup_logger.info(f"Deleted the old backup {path.name}")
        except OSError as e:
            cleanup_logger.warning(f"Could not delete the old backup {path}: {e}")


def prepare_backup_status(database_url: str, backup_dir: str) -> None:
    """Bring the status file up to date at the start, and warn if backups do not work."""
    try:
        _prepare_backup_status(database_url, backup_dir)
    except Exception:
        # Storing packets matters more.
        cleanup_logger.exception("Could not check the last backup")


def _prepare_backup_status(database_url: str, backup_dir: str) -> None:
    url = make_url(database_url)
    if not url.drivername.startswith("sqlite") or url.database in (None, "", ":memory:"):
        return
    status = read_backup_status()
    if status.get("status") == "running":
        status["status"] = "error"
        status["error"] = "Meshview stopped before the backup was done"
    elif status.get("status") not in ("ok", "error"):
        status["status"] = "unknown"

    good = last_good_at(status)
    if good is None:
        try:
            newest = own_backups(Path(url.database), Path(backup_dir))[:1]
            if newest:
                good = datetime.datetime.fromtimestamp(newest[0].stat().st_mtime, datetime.UTC)
        except OSError:
            pass  # The folder is made with the first backup.
    status["last_good_at"] = _iso(good)
    if good is None:
        since = parse_time(status.get("waiting_since")) or datetime.datetime.now(datetime.UTC)
        status["waiting_since"] = _iso(since)
    else:
        status["waiting_since"] = None
    write_backup_status(status)
    warn_about_backups(status)


async def backup_database(
    database_url: str, backup_dir: str = ".", keep: int | None = None
) -> None:
    """
    Create a compressed backup of the database file. Other tasks go on meanwhile.

    Args:
        database_url: SQLAlchemy connection string
        backup_dir: Directory to store backups (default: current directory)
        keep: How many of Meshview's own backups to keep, with the new one (default: all)
    """
    before = read_backup_status()
    backup_status = {
        "status": "running",
        "started_at": datetime.datetime.now(datetime.UTC).isoformat(),
        "completed_at": None,
        "backup_dir": backup_dir,
        "database_path": None,
        "backup_file": None,
        "original_size_bytes": None,
        "compressed_size_bytes": None,
        "compression_percent": None,
        "error": None,
        "last_good_at": _iso(last_good_at(before)),
        "waiting_since": _iso(parse_time(before.get("waiting_since"))),
        # So that a warning stays while this one is running.
        "failed_before": before.get("status") == "error",
    }
    write_backup_status(backup_status)

    try:
        url = make_url(database_url)
        if not url.drivername.startswith("sqlite"):
            cleanup_logger.warning("Backup only supported for SQLite databases")
            backup_status["status"] = "unsupported"
            backup_status["error"] = "Backup only supported for SQLite databases"
            return

        if not url.database or url.database == ":memory:":
            cleanup_logger.error("Could not extract database path from connection string")
            backup_status["status"] = "error"
            backup_status["error"] = "Could not extract database path from connection string"
            return

        db_file = Path(url.database)
        backup_status["database_path"] = str(db_file)
        if not db_file.exists():
            cleanup_logger.error(f"Database file not found: {db_file}")
            backup_status["status"] = "error"
            backup_status["error"] = f"Database file not found: {db_file}"
            return

        # Create backup directory if it doesn't exist
        backup_path = Path(backup_dir)
        backup_path.mkdir(parents=True, exist_ok=True)

        # Generate backup filename with timestamp
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_filename = f"{db_file.stem}_backup_{timestamp}.db.gz"
        backup_file = backup_path / backup_filename
        backup_status["backup_file"] = str(backup_file)

        cleanup_logger.info(f"Creating backup: {backup_file}")

        # The size of the copy, because db_file lacks what is in the -wal file.
        original_size_bytes = await asyncio.to_thread(write_backup, db_file, backup_file)
        compressed_size_bytes = backup_file.stat().st_size
        original_size = original_size_bytes / (1024 * 1024)  # MB
        compressed_size = compressed_size_bytes / (1024 * 1024)  # MB
        compression_ratio = (1 - compressed_size / original_size) * 100 if original_size > 0 else 0
        backup_status["original_size_bytes"] = original_size_bytes
        backup_status["compressed_size_bytes"] = compressed_size_bytes
        backup_status["compression_percent"] = round(compression_ratio, 1)
        backup_status["status"] = "ok"

        cleanup_logger.info(
            f"Backup created successfully: {backup_file.name} "
            f"({original_size:.2f} MB -> {compressed_size:.2f} MB, "
            f"{compression_ratio:.1f}% compression)"
        )
        await asyncio.to_thread(remove_old_backups, db_file, backup_file, keep)

    except Exception as e:
        cleanup_logger.error(f"Error creating database backup: {e}")
        backup_status["status"] = "error"
        backup_status["error"] = str(e)
    finally:
        backup_status["completed_at"] = datetime.datetime.now(datetime.UTC).isoformat()
        if backup_status["status"] == "ok":
            backup_status["last_good_at"] = backup_status["completed_at"]
            backup_status["waiting_since"] = None
        write_backup_status(backup_status)
        warn_about_backups(backup_status)


# -------------------------
# Database backup scheduler
# -------------------------
async def daily_backup_at(
    hour: int = 2, minute: int = 0, backup_dir: str = ".", keep: int | None = None
):
    while True:
        now = datetime.datetime.now()
        next_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if next_run <= now:
            next_run += datetime.timedelta(days=1)
        delay = (next_run - now).total_seconds()
        cleanup_logger.info(f"Next backup scheduled at {next_run}")
        await asyncio.sleep(delay)

        database_url = CONFIG["database"]["connection_string"]
        await backup_database(database_url, backup_dir, keep)


# -------------------------
# Daily snapshot scheduler
# -------------------------
async def daily_snapshot_at(hour: int = 1, minute: int = 0):
    while True:
        now = datetime.datetime.now()
        next_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if next_run <= now:
            next_run += datetime.timedelta(days=1)
        delay = (next_run - now).total_seconds()
        cleanup_logger.info(f"Next daily snapshot scheduled at {next_run}")
        await asyncio.sleep(delay)

        try:
            async with db_lock:
                await mqtt_store.capture_daily_snapshot()
            cleanup_logger.info("Daily snapshot captured successfully.")
        except Exception as e:
            cleanup_logger.error(f"Error capturing daily snapshot: {e}")


# -------------------------
# Gateway check
# -------------------------
async def refresh_gateways_hourly():
    # The first check waits as well: after a day offline, the gateways must report again first.
    while True:
        await asyncio.sleep(3600)
        try:
            async with db_lock:
                await mqtt_store.refresh_gateways()
        except Exception as e:
            cleanup_logger.error(f"Error checking the gateways: {e}")


# -------------------------
# Database cleanup using ORM
# -------------------------
async def daily_cleanup_at(
    hour: int = 2,
    minute: int = 0,
    days_to_keep: int = 14,
    vacuum_db: bool = True,
    wait_for_backup: bool = False,
):
    while True:
        now = datetime.datetime.now()
        next_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if next_run <= now:
            next_run += datetime.timedelta(days=1)
        delay = (next_run - now).total_seconds()
        cleanup_logger.info(f"Next cleanup scheduled at {next_run}")
        await asyncio.sleep(delay)

        # If backup is enabled, wait a bit to let backup complete first
        if wait_for_backup:
            cleanup_logger.info("Waiting 60 seconds for backup to complete...")
            await asyncio.sleep(60)

        cutoff_dt = datetime.datetime.now(datetime.UTC) - datetime.timedelta(days=days_to_keep)
        cutoff_us = int(cutoff_dt.timestamp() * 1_000_000)
        cleanup_logger.info(f"Running cleanup for records older than {cutoff_dt.isoformat()}...")
        rows_deleted = {
            "packet": None,
            "packet_seen": None,
            "traceroute": None,
            "node": None,
        }
        cleanup_status = {
            "status": "running",
            "started_at": datetime.datetime.now(datetime.UTC).isoformat(),
            "completed_at": None,
            "cutoff_at": cutoff_dt.isoformat(),
            "days_to_keep": days_to_keep,
            "vacuum_requested": vacuum_db,
            "vacuum_completed": False,
            "rows_deleted": rows_deleted,
            "error": None,
        }
        write_cleanup_status(cleanup_status)

        try:
            async with db_lock:  # Pause ingestion
                cleanup_logger.info("Ingestion paused for cleanup.")

                async with mqtt_database.async_session() as session:
                    # What points to a packet goes first, or PostgreSQL refuses to delete the
                    # packet. It also goes when it is newer than the packet it points to.
                    old_packets = select(models.Packet.id).where(
                        models.Packet.import_time_us < cutoff_us
                    )

                    # -------------------------
                    # PacketSeen
                    # -------------------------
                    rows_deleted["packet_seen"] = await _delete_rows(
                        session,
                        models.PacketSeen,
                        models.PacketSeen.import_time_us < cutoff_us,
                        models.PacketSeen.packet_id.in_(old_packets),
                    )
                    cleanup_logger.info(
                        f"Deleted {rows_deleted['packet_seen']} rows from PacketSeen"
                    )

                    # -------------------------
                    # Traceroute
                    # -------------------------
                    rows_deleted["traceroute"] = await _delete_rows(
                        session,
                        models.Traceroute,
                        models.Traceroute.import_time_us < cutoff_us,
                        models.Traceroute.packet_id.in_(old_packets),
                    )
                    cleanup_logger.info(
                        f"Deleted {rows_deleted['traceroute']} rows from Traceroute"
                    )

                    # -------------------------
                    # Packet
                    # -------------------------
                    result = await session.execute(
                        delete(models.Packet).where(models.Packet.import_time_us < cutoff_us)
                    )
                    rows_deleted["packet"] = _rowcount(result.rowcount)
                    cleanup_logger.info(f"Deleted {result.rowcount} rows from Packet")

                    # -------------------------
                    # Node
                    # -------------------------
                    result = await session.execute(
                        delete(models.Node).where(models.Node.last_seen_us < cutoff_us)
                    )
                    rows_deleted["node"] = _rowcount(result.rowcount)
                    cleanup_logger.info(f"Deleted {result.rowcount} rows from Node")

                    await session.commit()

                if vacuum_db and mqtt_database.engine.dialect.name == "sqlite":
                    cleanup_logger.info("Running VACUUM...")
                    async with mqtt_database.engine.begin() as conn:
                        await conn.exec_driver_sql("VACUUM;")
                    cleanup_logger.info("VACUUM completed.")
                    cleanup_status["vacuum_completed"] = True
                elif vacuum_db:
                    cleanup_logger.info("VACUUM skipped (not supported for this database).")

                cleanup_logger.info("Cleanup completed successfully.")
                cleanup_logger.info("Ingestion resumed after cleanup.")
                cleanup_status["status"] = "ok"

        except Exception as e:
            cleanup_logger.error(f"Error during cleanup: {e}")
            cleanup_status["status"] = "error"
            cleanup_status["error"] = str(e)
        finally:
            cleanup_status["completed_at"] = datetime.datetime.now(datetime.UTC).isoformat()
            write_cleanup_status(cleanup_status)


# -------------------------
# MQTT loading
# -------------------------
async def load_database_from_mqtt(
    mqtt_server: str,
    mqtt_port: int,
    topics: list,
    mqtt_user: str | None = None,
    mqtt_passwd: str | None = None,
):
    logger = logging.getLogger(__name__)
    async for topic, env in mqtt_reader.get_topic_envelopes(
        mqtt_server, mqtt_port, topics, mqtt_user, mqtt_passwd
    ):
        async with db_lock:  # Block if cleanup is running
            try:
                await mqtt_store.process_envelope(topic, env)
            except Exception:
                # One bad or unexpected message must not stop ingestion for everyone.
                logger.exception("Failed to store a message from topic %r; skipping it", topic)


# -------------------------
# Main function
# -------------------------
async def main():
    check_optional_deps()
    logger = logging.getLogger(__name__)

    # Initialize database
    database_url = CONFIG["database"]["connection_string"]
    mqtt_database.init_database(database_url)

    # Create migration status table
    await migrations.create_migration_status_table(mqtt_database.engine)

    # Set migration in progress flag
    await migrations.set_migration_in_progress(mqtt_database.engine, True)
    logger.info("Migration status set to 'in progress'")

    try:
        # Check if migrations are needed before running them
        logger.info("Checking for pending database migrations...")
        if await migrations.is_database_up_to_date(mqtt_database.engine, database_url):
            logger.info("Database schema is already up to date, skipping migrations")
        else:
            logger.info("Database schema needs updating, running migrations...")
            migrations.run_migrations(database_url)
            logger.info("Database migrations completed")

        # Create tables if needed (for backwards compatibility)
        logger.info("Creating database tables...")
        await mqtt_database.create_tables()
        logger.info("Database tables created")

        # Load MQTT gateway cache after DB init/migrations
        await mqtt_store.load_gateway_cache()
        await mqtt_store.load_gateway_presets()

    finally:
        # Clear migration in progress flag
        logger.info("Clearing migration status...")
        await migrations.set_migration_in_progress(mqtt_database.engine, False)
        logger.info("Migration status cleared - database ready")

    mqtt_user = CONFIG["mqtt"].get("username") or None
    mqtt_passwd = CONFIG["mqtt"].get("password") or None
    mqtt_topics = json.loads(CONFIG["mqtt"]["topics"])

    cleanup_enabled = get_bool(CONFIG, "cleanup", "enabled", False)
    cleanup_days = get_int(CONFIG, "cleanup", "days_to_keep", 14)
    vacuum_db = get_bool(CONFIG, "cleanup", "vacuum", False)
    cleanup_hour = get_int(CONFIG, "cleanup", "hour", 2)
    cleanup_minute = get_int(CONFIG, "cleanup", "minute", 0)

    backup_enabled = get_bool(CONFIG, "cleanup", "backup_enabled", False)
    backup_dir = CONFIG.get("cleanup", {}).get("backup_dir", "./backups")
    backup_hour = get_int(CONFIG, "cleanup", "backup_hour", cleanup_hour)
    backup_minute = get_int(CONFIG, "cleanup", "backup_minute", cleanup_minute)
    snapshot_hour = get_int(CONFIG, "snapshot", "hour", 1)
    snapshot_minute = get_int(CONFIG, "snapshot", "minute", 0)

    logger.info(f"Starting MQTT ingestion from {CONFIG['mqtt']['server']}:{CONFIG['mqtt']['port']}")
    if cleanup_enabled:
        logger.info(
            f"Daily cleanup enabled: keeping {cleanup_days} days of data at {cleanup_hour:02d}:{cleanup_minute:02d}"
        )
    if backup_enabled:
        backups_to_keep = read_backups_to_keep(CONFIG.get("cleanup", {}))
        logger.info(
            f"Daily backups enabled: storing in {backup_dir} at {backup_hour:02d}:{backup_minute:02d}, "
            + (
                f"keeping the newest {backups_to_keep}"
                if backups_to_keep
                else "keeping all backups"
            )
        )
        prepare_backup_status(database_url, backup_dir)
    logger.info(f"Daily snapshots enabled: capturing at {snapshot_hour:02d}:{snapshot_minute:02d}")

    async with asyncio.TaskGroup() as tg:
        tg.create_task(
            load_database_from_mqtt(
                CONFIG["mqtt"]["server"],
                int(CONFIG["mqtt"]["port"]),
                mqtt_topics,
                mqtt_user,
                mqtt_passwd,
            )
        )

        # Start backup task if enabled
        if backup_enabled:
            tg.create_task(daily_backup_at(backup_hour, backup_minute, backup_dir, backups_to_keep))

        # Start cleanup task if enabled (waits for backup if both run at same time)
        if cleanup_enabled:
            wait_for_backup = (
                backup_enabled
                and (backup_hour == cleanup_hour)
                and (backup_minute == cleanup_minute)
            )
            tg.create_task(
                daily_cleanup_at(
                    cleanup_hour, cleanup_minute, cleanup_days, vacuum_db, wait_for_backup
                )
            )

        tg.create_task(daily_snapshot_at(snapshot_hour, snapshot_minute))
        tg.create_task(refresh_gateways_hourly())

        if not cleanup_enabled and not backup_enabled:
            cleanup_logger.info("Daily cleanup and backups are both disabled by configuration.")
            cleanup_logger.info("Daily snapshots remain enabled by schedule configuration.")


# -------------------------
# Entry point
# -------------------------
if __name__ == '__main__':
    asyncio.run(main())
