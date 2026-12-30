from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from meshview.database_url import read_url

engine = None
async_session = None


def init_database(database_connection_string):
    global engine, async_session
    url = read_url(database_connection_string)
    engine = create_async_engine(url, echo=False, hide_parameters=True)

    # The web server only reads. Unlike mode=ro, this also works before the file exists.
    if url.drivername.startswith("sqlite"):

        @event.listens_for(engine.sync_engine, "connect")
        def _set_query_only(dbapi_conn, _):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA query_only=ON;")
            cursor.close()

    async_session = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
