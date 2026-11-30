from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker , Session
from collections.abc import Generator

from backend.app.core.config import settings


# Build the PostgreSQL connection URL safely
database_url = URL.create(
    drivername="postgresql+psycopg",
    username=settings.postgres_user,
    password=settings.postgres_password,
    host="localhost",
    port=5432,
    database=settings.postgres_db,
)


# Create the SQLAlchemy engine
engine = create_engine(
    database_url,
    pool_pre_ping=True,
)


# Create a reusable database session factory
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
)

def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()