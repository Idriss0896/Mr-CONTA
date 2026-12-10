from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import settings


class Base(DeclarativeBase):
    pass


# PgBouncer (pooler Neon) fonctionne en mode transaction : les prepared
# statements doivent être désactivés, sinon « prepared statement already exists ».
# On force explicitement le pilote psycopg 3, y compris si l'URL fournie par
# Neon commence simplement par « postgresql:// ».
_url = settings.database_url or "postgresql+psycopg://postgres:postgres@localhost:5432/postgres"
if _url.startswith("postgres://"):
    _url = "postgresql+psycopg://" + _url[len("postgres://") :]
elif _url.startswith("postgresql://"):
    _url = "postgresql+psycopg://" + _url[len("postgresql://") :]

engine = create_engine(
    _url,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=5,
    pool_recycle=300,
    connect_args={"prepare_threshold": None, "sslmode": "require"},
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
