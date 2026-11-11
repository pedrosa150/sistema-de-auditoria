"""PostgreSQL de teste: um servidor embutido por sessão, banco "modelo" migrado pelo Alembic e
um banco novo por teste, copiado do modelo (CREATE DATABASE ... TEMPLATE)."""
import itertools
import os
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
os.environ.setdefault("FISCALIZACAO_SEM_LOGIN", "1")   # testes nunca usam Google
os.environ.setdefault("FISCALIZACAO_HOST", "127.0.0.1")

_contador = itertools.count()


@pytest.fixture(scope="session")
def servidor_pg(tmp_path_factory):
    import pgserver
    srv = pgserver.get_server(tmp_path_factory.mktemp("pg"), cleanup_mode="stop")
    base = srv.get_uri().replace("postgresql://", "postgresql+psycopg://", 1)
    raiz = base.rsplit("/", 1)[0]
    adm = create_engine(base, isolation_level="AUTOCOMMIT")
    with adm.connect() as c:
        c.execute(text("CREATE DATABASE modelo"))
    from alembic import command
    from alembic.config import Config
    cfg = Config(str(RAIZ / "alembic.ini"))
    cfg.set_main_option("script_location", str(RAIZ / "migrations"))
    cfg.attributes["url"] = f"{raiz}/modelo"
    command.upgrade(cfg, "head")
    yield {"raiz": raiz, "adm": adm, "alembic": cfg}
    adm.dispose()


@pytest.fixture
def url_pg(servidor_pg):
    nome = f"t{next(_contador)}"
    with servidor_pg["adm"].connect() as c:
        c.execute(text(f"CREATE DATABASE {nome} TEMPLATE modelo"))
    url = f"{servidor_pg['raiz']}/{nome}"
    yield url
    from app.db import motor
    motor.cache_clear()
    with servidor_pg["adm"].connect() as c:
        c.execute(text(f"DROP DATABASE {nome} WITH (FORCE)"))


@pytest.fixture
def s(url_pg):
    """Sessão de banco; cada teste confirma ou desfaz explicitamente."""
    motor = create_engine(url_pg, future=True)
    sessao = sessionmaker(bind=motor, expire_on_commit=False)()
    yield sessao
    sessao.close()
    motor.dispose()
