from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

from backend.app.db.base import Base
from backend.app.db.session import engine
from backend.app.core.config import settings
from backend.app import models


config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


target_metadata = Base.metadata

x_args = context.get_x_argument(as_dictionary=True)
target_database = x_args.get("database")

if target_database:
    migration_url = URL.create(
        drivername="postgresql+psycopg",
        username=settings.postgres_user,
        password=settings.postgres_password,
        host="localhost",
        port=5432,
        database=target_database,
    )

    migration_engine = create_engine(
        migration_url,
        pool_pre_ping=True,
    )
else:
    migration_engine = engine


def run_migrations_offline() -> None:
    url = migration_engine.url.render_as_string(
        hide_password=False
    )

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    with migration_engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
