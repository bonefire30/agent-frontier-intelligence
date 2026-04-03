"""
Alembic Environment Configuration
"""

import os
import sys
from logging.config import fileConfig

# Ensure project root in path for config import
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from alembic import context
from sqlalchemy import create_engine

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = None


def get_db_url() -> str:
    """Build database URL from config or environment."""
    try:
        from config import DB_CONFIG
        db = DB_CONFIG
    except ImportError:
        db = {
            "host": os.getenv("DB_HOST", "localhost"),
            "port": int(os.getenv("DB_PORT", "5432")),
            "database": os.getenv("DB_NAME", "afi_intelligence"),
            "user": os.getenv("DB_USER", "postgres"),
            "password": os.getenv("AFI_DB_PASSWORD", "123456"),
        }
    return (
        f"postgresql://{db['user']}:{db['password']}"
        f"@{db['host']}:{db['port']}/{db['database']}"
    )


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (generates SQL)."""
    url = config.get_main_option("sqlalchemy.url") or get_db_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode (applies to DB)."""
    db_url = config.get_main_option("sqlalchemy.url") or get_db_url()
    engine = create_engine(db_url)

    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
