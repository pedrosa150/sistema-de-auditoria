"""Ambiente do Alembic: usa a metadata dos modelos e a URL do sistema (ou a passada em config.attributes)."""
from alembic import context
from sqlalchemy import create_engine

import app.modelos  # noqa: F401  (registra todas as tabelas)
from app.db import Base, url_do_banco

config = context.config


def rodar() -> None:
    url = config.attributes.get("url") or config.get_main_option("sqlalchemy.url") or url_do_banco()
    motor = create_engine(url, future=True)
    with motor.connect() as conn:
        context.configure(connection=conn, target_metadata=Base.metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
    motor.dispose()


rodar()
