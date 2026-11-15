from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine


def build_database_url(*, host: str, port: int, user: str, password: str, database: str) -> URL:
    """Build the connection URL with SQLAlchemy so special characters in the password
    (`@`, `:`, `/`, `#`...) are escaped correctly. Never build this URL with an f-string."""
    return URL.create(
        drivername="postgresql+asyncpg",
        username=user,
        password=password,
        host=host,
        port=port,
        database=database,
    )


def create_engine(url: URL, *, pool_size: int = 5) -> AsyncEngine:
    """Create the async engine. It connects lazily, so creating it never touches the network."""
    return create_async_engine(url, pool_size=pool_size, max_overflow=5, pool_pre_ping=True)
