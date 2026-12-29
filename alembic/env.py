import asyncio
from logging.config import fileConfig

from alembic.util import CommandError
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.engine.url import make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

# Import models metadata for autogenerate support
from meshview.models import Base

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
# Use disable_existing_loggers=False to preserve app logging configuration
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

# Add your model's MetaData object here for 'autogenerate' support
target_metadata = Base.metadata


def checked(url: str, source: str) -> str:
    """The address, if SQLAlchemy can read it. Its own errors can show a part of the password."""
    try:
        make_url(url)
    except (ArgumentError, ValueError):
        raise CommandError(
            f"The database address cannot be read. Check {source}. "
            "In its password, write %40 for @, %3A for : and %2F for /."
        ) from None
    return url


def database_url() -> str:
    """The address set by the caller, else the one in Meshview's config. Never a default:
    the command would create an empty database, or change the wrong one."""
    url = config.get_main_option("sqlalchemy.url")
    if url:
        return checked(url, "connection_string in your configuration file")

    hint = "Name your config.ini with the variable MESHVIEW_CONFIG, as in MESHVIEW_CONFIG=PATH."
    try:
        from meshview.config import CONFIG, args

        url = CONFIG.get("database", {}).get("connection_string")
        reason = f"'{args.config}' has no connection_string under [database]."
        if args.config == config.config_file_name:
            hint = (
                "Meshview reads --config as its own settings. "
                f"Write -c {args.config} instead. {hint}"
            )
    except Exception as e:
        reason = str(e)
    if not url:
        raise CommandError(f"No database address: {reason}\n{hint}")
    return checked(url, f"connection_string in '{args.config}'")


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    context.configure(
        url=database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Run migrations with the given connection."""
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Run migrations in async mode."""
    # Get configuration section
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = database_url()

    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode with async support."""
    try:
        # Event loop is already running, schedule and run the coroutine
        import concurrent.futures

        with concurrent.futures.ThreadPoolExecutor() as pool:
            pool.submit(lambda: asyncio.run(run_async_migrations())).result()
    except RuntimeError:
        # No event loop running, create one
        asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
