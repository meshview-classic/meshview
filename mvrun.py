import argparse
import logging
import os
import signal
import subprocess
import sys
import time

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(filename)s:%(lineno)d [pid:%(process)d] %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

logger = logging.getLogger(__name__)

STOP_TIMEOUT = 5  # seconds a process gets to stop before it is killed

stop_requested = False


def request_stop(sig, frame):
    """Handle Ctrl-C and SIGTERM: the main loop does the stopping."""
    global stop_requested
    stop_requested = True


def start(python_executable, script_name, pid_file, *args):
    """Start a script and write its PID to a file. Its output goes directly to the console."""
    process = subprocess.Popen([python_executable, '-u', script_name, *args])
    logger.info(f"Started {script_name} with PID {process.pid}")
    try:
        with open(pid_file, 'w') as f:
            f.write(str(process.pid))
    except OSError as e:
        logger.error(f"Error writing PID file {pid_file}: {e}")
    return process


def stop_all(processes):
    """Stop every process that still runs, together so that they share the time they get."""
    for process in processes:
        if process.poll() is None:
            logger.info(f"Terminating process PID {process.pid}")
            process.terminate()

    deadline = time.monotonic() + STOP_TIMEOUT
    for process in processes:
        try:
            process.wait(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            logger.warning(f"Process PID {process.pid} did not terminate, forcing kill")
            process.kill()
            process.wait()


def cleanup_pid_file(pid_file):
    """Remove a PID file if it exists"""
    try:
        os.remove(pid_file)
    except FileNotFoundError:
        pass
    except OSError as e:
        logger.error(f"Error removing PID file {pid_file}: {e}")


def run(scripts, python_executable, config):
    """Run the scripts until one exits or a stop is requested. Returns the exit code.

    The web server alone looks healthy but shows no new packets, so when either process dies
    the other is stopped too. Docker or systemd can then restart both.
    """
    processes = {}
    try:
        for script_name, pid_file in scripts.items():
            processes[script_name] = start(
                python_executable, script_name, pid_file, '--config', config
            )

        while not stop_requested:
            for script_name, process in processes.items():
                if process.poll() is not None:
                    logger.error(
                        f"{script_name} exited with code {process.returncode}, stopping Meshview"
                    )
                    return 1
            time.sleep(0.5)

        logger.info("Stop requested, shutting down gracefully...")
        return 0
    finally:
        stop_all(processes.values())
        for pid_file in scripts.values():
            cleanup_pid_file(pid_file)
        logger.info("Shutdown complete")


def main():
    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)

    parser = argparse.ArgumentParser(
        description="Run the database process and the web server together."
    )
    parser.add_argument(
        '--config',
        help="Path to the configuration file (default: MESHVIEW_CONFIG, else config.ini).",
        default=os.environ.get('MESHVIEW_CONFIG') or 'config.ini',
    )
    parser.add_argument('--pid_dir', help="PID files path.", default='.')
    parser.add_argument('--py_exec', help="Path to the Python executable.", default=sys.executable)
    args = parser.parse_args()

    logger.info(f"Starting Meshview with config: {args.config}")
    scripts = {
        'startdb.py': os.path.join(args.pid_dir, 'meshview-db.pid'),
        'main.py': os.path.join(args.pid_dir, 'meshview-web.pid'),
    }
    sys.exit(run(scripts, args.py_exec, args.config))


if __name__ == '__main__':
    main()
