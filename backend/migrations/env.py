"""Alembic environment: how migrations connect to the database.

The URL comes from app settings (DATABASE_URL env var, else the root .env),
so Alembic always talks to the same database as the app.
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from app.config import get_settings
from app.db.models import Base
from app.db.session import sqlalchemy_url

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Used by "alembic revision --autogenerate" to compare models with the database.
target_metadata = Base.metadata


def database_url() -> str:
    # Tests pass their own database: config.attributes["database_url"].
    override = config.attributes.get("database_url")
    return override or sqlalchemy_url(get_settings().database_url)


def run_migrations_offline() -> None:
    """'alembic upgrade head --sql': print the SQL instead of running it."""
    context.configure(url=database_url(), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(database_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
