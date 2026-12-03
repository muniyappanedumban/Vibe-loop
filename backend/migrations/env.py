from logging.config import fileConfig

from sqlalchemy import engine_from_config, event
from sqlalchemy import pool

from alembic import context

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
# from myapp import mymodel
# target_metadata = mymodel.Base.metadata
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.db import Base
from app import models  # noqa: F401
import importlib as _il
for _n in range(2, 18):  # add-on batch models live in their route modules
    try: _il.import_module(f'app.routes_addons_b{_n}')
    except ModuleNotFoundError: pass
from app.config import DATABASE_URL
config.set_main_option('sqlalchemy.url', DATABASE_URL.replace('%', '%%'))   # a password with %40 in it: ConfigParser reads % itself
target_metadata = Base.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata,
            transaction_per_migration=True,     # no migration keeps the locks of the one before it; a failed upgrade goes on from the last finished one
        )
        if connection.dialect.name == "postgresql":
            # Waiting for a table would hold up everybody behind us: the migration gives up instead and is run again. LOCAL: every transaction
            # anew, and not for indexes built CONCURRENTLY (autocommit), which have to wait for long transactions. A migration may set its own.
            @event.listens_for(connection, "begin")
            def _lock_timeout(c):
                if c.get_isolation_level() != "AUTOCOMMIT": c.exec_driver_sql("SET LOCAL lock_timeout = '5s'")

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
