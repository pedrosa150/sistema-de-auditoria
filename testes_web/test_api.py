"""API: login, papéis, CSRF, acesso por contrato e telas de leitura (plano geral 3.4)."""
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import config as config_mod
from app.competencias.importacao_sqlite import importar
from app.config import sem_login_permitido
from app.contas import acesso
from app.main import criar
from nucleo import banco as banco_antigo
from nucleo import servico as servico_antigo
from nucleo.parametros import carregar
from testes_web.test_importacao import sqlite_antigo  # noqa: F401  (fixture)

CSRF = {"X-Fiscalizacao": "1"}


def cfg(sem_login: bool):
    base = config_mod.Config(pg_url=None, pg_dir=None, segredo_sessao="teste" * 8, google_client_id=None,
                             google_client_secret=None, admins=("chefe@saude.df.gov.br",), host="127.0.0.1",
                             sem_login=sem_login, cookie_seguro=False)
    return base


@pytest.fixture
def sessao_db(url_pg):
    motor = create_engine(url_pg)
    s = sessionmaker(bind=motor, expire_on_commit=False)()
    yield s
    s.close()
    motor.dispose()


@pytest.fixture
def local(url_pg):
    return TestClient(criar(cfg(True), url_pg))


@pytest.fixture
def com_login(url_pg):
    """App com login de verdade; uma rota só de teste põe o e-mail na sessão (o que o retorno do Google faz)."""
    app = criar(cfg(False), url_pg)

    @app.get("/teste/entrar/{email}")
    def _entrar(email: str, request: Request):
        request.session["email"] = email
        return {"ok": True}
    return TestClient(app)


@pytest.mark.parametrize("variavel,endereco,esperado", [
    ("1", "127.0.0.1", True), ("1", "0.0.0.0", False), ("1", "", False), (None, "127.0.0.1", False),
])
def test_modo_local_so_com_variavel_e_endereco_local(variavel, endereco, esperado):
    assert sem_login_permitido(variavel, endereco) is esperado


def test_sem_segredo_de_sessao_fora_do_modo_local_nao_sobe(monkeypatch):
    monkeypatch.delenv("FISCALIZACAO_SEM_LOGIN", raising=False)
    monkeypatch.delenv("FISCALIZACAO_SESSAO", raising=False)
    with pytest.raises(RuntimeError, match="FISCALIZACAO_SESSAO"):
        config_mod.carregar()


def test_modo_local_entra_como_admin_e_troca_papel(local):
    r = local.get("/api/sessao").json()
    assert r["modo_local"] and r["usuario"]["papel"] == "admin"
    assert local.post("/api/auth/local", json={"papel": "auditor"}).status_code == 403   # sem cabeçalho CSRF
    assert local.post("/api/auth/local", json={"papel": "auditor"}, headers=CSRF).status_code == 200
    assert local.get("/api/sessao").json()["usuario"]["papel"] == "auditor"
    assert local.get("/api/usuarios").status_code == 403


def test_sem_login_exige_entrar(com_login):
    assert com_login.get("/api/contratos").status_code == 401
    assert com_login.get("/api/sessao").json()["usuario"] is None
    assert com_login.post("/api/auth/local", json={"papel": "admin"}, headers=CSRF).status_code == 404


def test_desativado_perde_o_acesso_na_requisicao_seguinte(com_login, sessao_db):
    acesso.garantir_admins(sessao_db, ["chefe@saude.df.gov.br"])
    acesso.adicionar(sessao_db, "fiscal@saude.df.gov.br", "auditor", "Fiscal", por="chefe@saude.df.gov.br")
    sessao_db.commit()
    com_login.get("/teste/entrar/fiscal@saude.df.gov.br")
    assert com_login.get("/api/contratos").status_code == 200
    acesso.alterar(sessao_db, "fiscal@saude.df.gov.br", ativo=False, por="chefe@saude.df.gov.br")
    sessao_db.commit()
    assert com_login.get("/api/contratos").status_code == 401


def test_admin_gerencia_usuarios_e_nunca_fica_sem_admin(com_login, sessao_db):
    acesso.adicionar(sessao_db, "unico@saude.df.gov.br", "admin", None, por="configuração")
    sessao_db.commit()
    com_login.get("/teste/entrar/unico@saude.df.gov.br")
    r = com_login.post("/api/usuarios", json={"email": "Novo@Saude.df.gov.br", "papel": "auditor"}, headers=CSRF)
    assert r.status_code == 201 and r.json()["email"] == "novo@saude.df.gov.br"
    r = com_login.patch("/api/usuarios/unico@saude.df.gov.br", json={"papel": "auditor"}, headers=CSRF)
    assert r.status_code == 422 and "administrador ativo" in r.json()["detail"]
    acoes = [x["acao"] for x in com_login.get("/api/registro").json()]
    assert "Adicionou usuário" in acoes


def test_auditor_so_ve_contrato_liberado(com_login, sessao_db, sqlite_antigo):  # noqa: F811
    from app.contas.modelos import UsuarioContrato
    importar(sessao_db, sqlite_antigo, "chefe@saude.df.gov.br")
    fiscal = acesso.adicionar(sessao_db, "fiscal@saude.df.gov.br", "auditor", None, por="chefe@saude.df.gov.br")
    sessao_db.commit()
    com_login.get("/teste/entrar/fiscal@saude.df.gov.br")
    assert com_login.get("/api/contratos").json() == []
    assert com_login.get("/api/contratos/1/competencias").status_code == 403
    sessao_db.add(UsuarioContrato(usuario_id=fiscal.id, contrato_id=1))
    sessao_db.commit()
    assert [c["numero"] for c in com_login.get("/api/contratos").json()] == ["055041/2025"]


def test_lista_e_fechamento_batem_com_o_sistema_atual(local, sessao_db, sqlite_antigo):  # noqa: F811
    importar(sessao_db, sqlite_antigo, "chefe@saude.df.gov.br")
    sessao_db.commit()
    comps = {c["rotulo"]: c for c in local.get("/api/contratos/1/competencias").json()}
    assert comps["08/2026"]["pacientes"] == 83 and comps["08/2026"]["conferidos"] == 83
    assert comps["08/2026"]["cobrado"] == "393761.51" and comps["08/2026"]["status"] == "fechada"

    f = local.get(f"/api/competencias/{comps['08/2026']['id']}/fechamento").json()
    antigo = banco_antigo.conectar(sqlite_antigo)
    p = carregar()
    cid = banco_antigo.linha(antigo, "SELECT id FROM competencia WHERE rotulo='08/2026'")["id"]
    linhas = servico_antigo.analise(antigo, cid, p)
    t = servico_antigo.totais(linhas)
    imr = servico_antigo.calcular_imr(antigo, cid, p, linhas)
    antigo.close()
    assert Decimal(f["totais"]["glosado"]) == Decimal(repr(t.glosado))
    assert Decimal(f["totais"]["aprovado"]) == Decimal(repr(t.aprovado))
    assert Decimal(f["imr"]["a_pagar"]) == Decimal(repr(imr.a_pagar))
    assert f["pendencias"] == [] and len(f["pacientes"]) == 83
    assert [e["tipo"] for e in f["eventos"]][-1] == "importacao"
