import argparse
import configparser
import logging
import os
from collections.abc import Mapping

logger = logging.getLogger(__name__)

# Parse command-line arguments
parser = argparse.ArgumentParser(description="MeshView Configuration Loader")
parser.add_argument(
    "--config",
    type=str,
    default=os.environ.get("MESHVIEW_CONFIG") or "config.ini",
    help="Path to config.ini file (default: the variable MESHVIEW_CONFIG, else config.ini)",
)
args, _ = parser.parse_known_args()

# Initialize config parser
config_parser = configparser.ConfigParser()
if not config_parser.read(args.config):
    raise FileNotFoundError(f"Config file '{args.config}' not found! Ensure the file exists.")


def _read(section: str, option: str) -> str:
    """Read a value, in which %% stands for %. A value with a single % is taken as written."""
    try:
        return config_parser.get(section, option)
    except configparser.InterpolationError:
        return config_parser.get(section, option, raw=True)


CONFIG = {
    section: {option: _read(section, option) for option in config_parser.options(section)}
    for section in config_parser.sections()
}


def stats_cache_seconds(server: Mapping[str, str]) -> int:
    """Read the lifetime of unfiltered packet totals in seconds."""
    try:
        seconds = int(server.get("stats_cache_seconds", "300"))
        if seconds > 0:
            return seconds
    except ValueError:
        pass
    logger.warning("Expected a positive integer for [server] stats_cache_seconds. Using 300.")
    return 300
