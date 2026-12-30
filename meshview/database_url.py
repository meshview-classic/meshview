"""Reading the address of the database without showing the password in it."""

from sqlalchemy.engine.url import URL, make_url
from sqlalchemy.exc import ArgumentError


class UnreadableAddress(SystemExit):
    """Ends the process with its message, unless it is caught."""


def read_url(address: str, source: str = "connection_string in your configuration file") -> URL:
    """The address, if SQLAlchemy can read it. Its own errors can show a part of the password."""
    try:
        return make_url(address)
    except (ArgumentError, ValueError):
        raise UnreadableAddress(
            f"The database address cannot be read. Check {source}. "
            "In its password, write %40 for @, %3A for : and %2F for /."
        ) from None
