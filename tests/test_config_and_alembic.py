"""Where Meshview, alembic and the helper scripts find the settings and the database."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import mvrun

ROOT = Path(__file__).parent.parent
SCRIPTS = ["create_migration.py", "create_example_migration.py"]
LINKED = ["alembic", "alembic.ini", "meshview", "protobufs", "main.py", "startdb.py", *SCRIPTS]


def run(folder, *args, variable=None):
    """Run Python in a folder that looks like the Meshview folder, but has its own files."""
    for name in LINKED:
        if not (folder / name).exists():
            (folder / name).symlink_to(ROOT / name)
    env = {name: value for name, value in os.environ.items() if name != "MESHVIEW_CONFIG"}
    if variable is not None:
        env["MESHVIEW_CONFIG"] = variable
    return subprocess.run(
        [sys.executable, *args], cwd=folder, env=env, capture_output=True, text=True, timeout=60
    )


def write_config(path, address):
    path.write_text(f"[database]\nconnection_string = {address}\n")


def assert_stopped(result, folder):
    output = result.stdout + result.stderr
    assert result.returncode != 0
    assert output.count("FAILED:") == 1
    assert "MESHVIEW_CONFIG" in output
    assert "Traceback" not in output
    assert not (folder / "packets.db").exists()


@pytest.mark.parametrize(
    "config", [None, "not an ini", "[server]\nport = 1\n", "[database]\nconnection_string =\n"]
)
@pytest.mark.parametrize(
    "command", [["current"], ["downgrade", "44612e74a798"], ["upgrade", "head", "--sql"]]
)
def test_alembic_stops_without_a_config(tmp_path, config, command):
    if config is not None:
        (tmp_path / "config.ini").write_text(config)

    assert_stopped(run(tmp_path, "-m", "alembic", *command), tmp_path)


UNREADABLE = pytest.mark.parametrize(
    "address",
    [
        "postgresql+asyncpg://meshview:s3@cr:et@localhost:5432/meshview",
        "postgresql+asyncpg://meshview:s3cret@localhost:54et/meshview",
        "postgresql+asyncpg:/meshview:s3cret@localhost/meshview",
    ],
)


def assert_not_shown(result):
    output = result.stdout + result.stderr
    assert result.returncode != 0
    assert "The database address cannot be read" in output
    assert "Traceback" not in output
    for part in ("s3", "cr:", "et@", "54et", "localhost"):
        assert part not in output


@UNREADABLE
@pytest.mark.parametrize(
    "command",
    [
        ["-m", "alembic", "current"],
        ["-m", "alembic", "upgrade", "head", "--sql"],
        ["create_migration.py"],
    ],
)
def test_an_address_that_cannot_be_read_is_not_shown(tmp_path, command, address):
    before = copy_versions(tmp_path)
    write_config(tmp_path / "config.ini", address)

    result = run(tmp_path, *command)

    assert_not_shown(result)
    assert "config.ini" in result.stdout + result.stderr
    assert set((tmp_path / "alembic" / "versions").glob("*.py")) == before


@UNREADABLE
@pytest.mark.parametrize("command", ["main.py", "startdb.py"])
def test_meshview_does_not_show_an_address_that_cannot_be_read(tmp_path, command, address):
    config = (ROOT / "sample.config.ini").read_text()
    line = "connection_string = sqlite+aiosqlite:///packets.db"
    assert line in config
    (tmp_path / "config.ini").write_text(config.replace(line, f"connection_string = {address}"))

    assert_not_shown(run(tmp_path, command))


def test_an_address_of_the_caller_that_cannot_be_read(tmp_path):
    code = """
from alembic.util import CommandError
from meshview.migrations import run_migrations
try:
    run_migrations("postgresql+asyncpg://meshview:s3@cr:et@localhost:5432/meshview")
except CommandError as e:
    print(e)
"""

    result = run(tmp_path, "-c", code)

    assert "The database address cannot be read" in result.stdout, result.stderr
    assert "et@" not in result.stdout + result.stderr


def test_alembics_own_config_option_is_explained(tmp_path):
    """Meshview reads --config too, and then takes alembic.ini for its own settings."""
    write_config(tmp_path / "config.ini", "sqlite+aiosqlite:///packets.db")

    result = run(tmp_path, "-m", "alembic", "--config", "alembic.ini", "current")

    assert_stopped(result, tmp_path)
    assert "-c alembic.ini" in result.stdout + result.stderr


def test_alembic_uses_the_variable(tmp_path):
    write_config(tmp_path / "config.ini", "sqlite+aiosqlite:///packets.db")
    write_config(tmp_path / "other.ini", "sqlite+aiosqlite:///other.db")

    result = run(tmp_path, "-m", "alembic", "upgrade", "head", variable="other.ini")

    assert result.returncode == 0, result.stderr
    assert (tmp_path / "other.db").stat().st_size > 0
    assert not (tmp_path / "packets.db").exists()


@pytest.mark.parametrize(("revision", "sql"), [("head", False), ("7b3e9d5a1c24:head", True)])
def test_the_address_of_the_caller_wins(tmp_path, revision, sql):
    write_config(tmp_path / "config.ini", "postgresql+asyncpg://nobody@127.0.0.1:1/none")
    code = (
        "from alembic import command; from meshview.migrations import get_alembic_config; "
        "command.upgrade(get_alembic_config('sqlite+aiosqlite:///a%20b.db'), "
        f"'{revision}', sql={sql})"
    )

    result = run(tmp_path, "-c", code)

    assert result.returncode == 0, result.stderr
    assert "SQLiteImpl" in result.stderr


@pytest.mark.parametrize(
    ("args", "variable", "expected"),
    [
        ([], None, "config.ini"),
        ([], "", "config.ini"),
        ([], "other.ini", "other.ini"),
        (["--config", "third.ini"], "other.ini", "third.ini"),
    ],
)
def test_the_option_wins_over_the_variable(tmp_path, args, variable, expected):
    for name in ("config.ini", "other.ini", "third.ini"):
        write_config(tmp_path / name, name)

    code = "from meshview.config import CONFIG; print(CONFIG['database']['connection_string'])"
    result = run(tmp_path, "-c", code, *args, variable=variable)

    assert result.stdout.strip() == expected, result.stderr


@pytest.mark.parametrize(
    ("args", "variable", "expected"),
    [
        ([], None, "config.ini"),
        ([], "", "config.ini"),
        ([], "other.ini", "other.ini"),
        (["--config", "third.ini"], "other.ini", "third.ini"),
    ],
)
def test_mvrun_uses_the_variable(monkeypatch, args, variable, expected):
    used = []
    monkeypatch.setattr(mvrun, "run", lambda scripts, python, config: used.append(config))
    monkeypatch.setattr(mvrun.signal, "signal", lambda *_: None)
    monkeypatch.setattr(sys, "argv", ["mvrun.py", *args])
    monkeypatch.delenv("MESHVIEW_CONFIG", raising=False)
    if variable is not None:
        monkeypatch.setenv("MESHVIEW_CONFIG", variable)

    with pytest.raises(SystemExit):
        mvrun.main()

    assert used == [expected]


def copy_versions(folder):
    """Give the folder its own alembic/, because the scripts write to it. Returns its files."""
    shutil.copytree(ROOT / "alembic", folder / "alembic")
    return set((folder / "alembic" / "versions").glob("*.py"))


def test_create_migration_stops_without_a_config(tmp_path):
    before = copy_versions(tmp_path)

    result = run(tmp_path, "create_migration.py")

    assert result.returncode == 1
    assert "MESHVIEW_CONFIG" in result.stdout
    assert "Traceback" not in result.stdout + result.stderr
    assert set((tmp_path / "alembic" / "versions").glob("*.py")) == before
    assert not (tmp_path / "packets.db").exists()


def test_create_migration_does_not_print_the_address(tmp_path):
    before = copy_versions(tmp_path)
    write_config(tmp_path / "config.ini", "sqlite+aiosqlite:///secret.db")
    assert run(tmp_path, "-m", "alembic", "upgrade", "head").returncode == 0

    result = run(tmp_path, "create_migration.py")

    assert result.returncode == 0, result.stderr
    assert "secret" not in result.stdout + result.stderr
    assert len(set((tmp_path / "alembic" / "versions").glob("*.py")) - before) == 1


def test_create_example_migration_needs_no_config(tmp_path):
    before = copy_versions(tmp_path)

    result = run(tmp_path, "create_example_migration.py")

    assert result.returncode == 0, result.stdout + result.stderr
    assert len(set((tmp_path / "alembic" / "versions").glob("*.py")) - before) == 1
    assert not (tmp_path / "packets.db").exists()


@pytest.mark.parametrize("written", ["p%40ss", "p%%40ss"])
def test_a_password_with_an_encoded_character(tmp_path, written):
    url = "postgresql+asyncpg://meshview:p%40ss@localhost/meshview"
    write_config(tmp_path / "config.ini", url.replace("p%40ss", written))
    code = (
        "from meshview.config import CONFIG; from meshview.migrations import get_alembic_config; "
        "url = CONFIG['database']['connection_string']; print(url); "
        "print(get_alembic_config(url).get_main_option('sqlalchemy.url'))"
    )

    result = run(tmp_path, "-c", code)

    assert result.stdout.split() == [url, url], result.stderr
