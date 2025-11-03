from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.engine.url import make_url
from typing import Generator
from app.core.config import get_settings

settings = get_settings()

_db_url = make_url(str(settings.database_url))

engine = create_engine(
    str(settings.database_url),
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    pool_recycle=1800,
    future=True,
)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False, class_=Session)

def get_db() -> Generator[Session, None, None]:
    """
    Dependency that yields a SQLAlchemy Session and ensures it's closed.

    Usage:
        def endpoint(db: Session = Depends(get_db)):
            ...
    """
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()