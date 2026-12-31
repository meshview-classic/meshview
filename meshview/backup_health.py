"""Whether the daily backup works, from what the database process wrote about it.

The database process says so in the log, the web server in /health.
"""

import datetime

MAX_AGE = datetime.timedelta(days=2)


def parse_time(value) -> datetime.datetime | None:
    """A time in UTC, or None if the value is no time."""
    try:
        time = datetime.datetime.fromisoformat(value)
        if time.tzinfo is None:
            return time.replace(tzinfo=datetime.UTC)
        return time.astimezone(datetime.UTC)
    except (TypeError, ValueError, OverflowError):
        return None


def last_good_at(status: dict) -> datetime.datetime | None:
    """When the last good backup was done. Up to 1.2.1, only a good last run says so."""
    remembered = parse_time(status.get("last_good_at"))
    if remembered is None and status.get("status") == "ok":
        return parse_time(status.get("completed_at"))
    return remembered


def backup_warning(status: dict, now: datetime.datetime) -> bool:
    """Whether the last backup failed, or no good one was made for too long."""
    if status.get("status") == "error":
        return True
    if status.get("status") == "running" and status.get("failed_before") is True:
        return True
    if status.get("status") == "unsupported":
        return False
    since = last_good_at(status) or parse_time(status.get("waiting_since"))
    if since is None:
        return False
    # A time that is ahead comes from a wrong clock, and would hide failures until then.
    return not -datetime.timedelta(days=1) <= now - since <= MAX_AGE
