"""mvrun.py never leaves one of the two processes running without the other."""

import os
import pathlib
import signal
import subprocess
import sys
import time

import pytest

MVRUN = pathlib.Path(__file__).parent.parent / "mvrun.py"
RUNS_ON = "import time; time.sleep(60)"
DIES = "import time; time.sleep(1); raise SystemExit(3)"


def is_running(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


@pytest.fixture
def start(tmp_path):
    """Run mvrun.py with stand-ins for its two scripts. Returns it and the scripts' PIDs."""
    pids = []
    started = []

    def run(database, web):
        (tmp_path / "startdb.py").write_text(database)
        (tmp_path / "main.py").write_text(web)
        mvrun = subprocess.Popen([sys.executable, MVRUN], cwd=tmp_path)
        started.append(mvrun)
        files = [tmp_path / "meshview-db.pid", tmp_path / "meshview-web.pid"]
        deadline = time.monotonic() + 10
        while not all(f.exists() and f.read_text() for f in files):
            assert time.monotonic() < deadline, "the scripts did not start"
            time.sleep(0.02)
        pids.extend(int(f.read_text()) for f in files)
        return mvrun, pids

    yield run
    for process in started:
        process.kill()
    for pid in pids:
        if is_running(pid):
            os.kill(pid, signal.SIGKILL)


@pytest.mark.parametrize(("database", "web"), [(DIES, RUNS_ON), (RUNS_ON, DIES)])
def test_one_process_dying_stops_everything(start, tmp_path, database, web):
    mvrun, pids = start(database, web)

    assert mvrun.wait(timeout=10) == 1  # not 0, so that "on-failure" restarts it too
    assert not any(is_running(pid) for pid in pids)
    assert not list(tmp_path.glob("*.pid"))


def test_a_normal_stop_is_not_a_failure(start, tmp_path):
    mvrun, pids = start(RUNS_ON, RUNS_ON)
    mvrun.send_signal(signal.SIGTERM)

    assert mvrun.wait(timeout=10) == 0
    assert not any(is_running(pid) for pid in pids)
    assert not list(tmp_path.glob("*.pid"))


def test_an_unwritable_pid_dir_does_not_matter(tmp_path):
    (tmp_path / "startdb.py").write_text(DIES)
    (tmp_path / "main.py").write_text(RUNS_ON)
    result = subprocess.run(
        [sys.executable, MVRUN, "--pid_dir", tmp_path / "missing"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert result.returncode == 1
    assert "startdb.py exited with code 3" in result.stderr
