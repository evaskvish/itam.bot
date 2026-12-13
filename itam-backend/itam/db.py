from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from itam.config import settings


class Base(DeclarativeBase):
    pass


engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=5,
    pool_timeout=5,
    connect_args={"options": "-c statement_timeout=10000 -c lock_timeout=5000"},
)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
# Separate pool: authenticated requests already hold business connections when
# they record attempts. Sharing a pool can deadlock under simultaneous requests.
limiter_engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=2,
    max_overflow=1,
    pool_timeout=5,
    connect_args={"options": "-c statement_timeout=3000 -c lock_timeout=2000"},
)
LimiterSessionLocal = sessionmaker(bind=limiter_engine, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    with SessionLocal() as db:
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
