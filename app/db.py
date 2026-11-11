"""Conexão com o PostgreSQL (SQLAlchemy 2).

Em desenvolvimento, sem FISCALIZACAO_PG_URL, sobe o PostgreSQL embutido do pacote pgserver numa pasta local
(fora do OneDrive). Em servidor, use sempre FISCALIZACAO_PG_URL.
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from sqlalchemy import Engine, MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

# Nomes estáveis para constraints: as migrações do Alembic ficam previsíveis.
CONVENCAO = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=CONVENCAO)


def url_local(pasta: Path) -> str:
    """Sobe (ou reaproveita) o PostgreSQL embutido e devolve a URL para o SQLAlchemy."""
    import pgserver   # import tardio: em servidor o pacote nem precisa existir

    pasta.mkdir(parents=True, exist_ok=True)
    srv = pgserver.get_server(pasta, cleanup_mode=None)   # não apaga os dados ao sair
    base = srv.get_uri().replace("postgresql://", "postgresql+psycopg://", 1)
    adm = create_engine(base, isolation_level="AUTOCOMMIT")
    with adm.connect() as c:   # banco próprio do sistema, não o "postgres" padrão
        if not c.exec_driver_sql("SELECT 1 FROM pg_database WHERE datname = 'fiscalizacao'").scalar():
            c.exec_driver_sql("CREATE DATABASE fiscalizacao")
    adm.dispose()
    return base.rsplit("/", 1)[0] + "/fiscalizacao"


def url_do_banco() -> str:
    from .config import carregar

    cfg = carregar()
    return cfg.pg_url or url_local(cfg.pg_dir)


@lru_cache(maxsize=4)
def motor(url: str | None = None) -> Engine:
    return create_engine(url or url_do_banco(), pool_pre_ping=True, future=True)


def fabrica(url: str | None = None) -> sessionmaker[Session]:
    return sessionmaker(bind=motor(url), expire_on_commit=False, future=True)


@contextmanager
def sessao(url: str | None = None) -> Iterator[Session]:
    """Uma transação: confirma no fim, desfaz em erro."""
    s = fabrica(url)()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()
