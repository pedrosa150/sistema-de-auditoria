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
    # o modo sem login só atende este computador (revisão v6, 0.6): cliente de teste em 127.0.0.1
    return TestClient(criar(cfg(True), url_pg, com_front=False), client=("127.0.0.1", 50000))


@pytest.fixture
def com_login(url_pg):
    """App com login de verdade; uma rota só de teste põe o e-mail na sessão (o que o retorno do Google faz)."""
    app = criar(cfg(False), url_pg, com_front=False)   # sem o front: a rota de teste não é engolida pelo SPA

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


def test_v6_0_6_modo_local_recusa_acesso_de_outro_computador(url_pg):
    """uvicorn --host 0.0.0.0 com a variável de desenvolvimento ligada: quem vem da rede não vira admin."""
    de_fora = TestClient(criar(cfg(True), url_pg, com_front=False), client=("10.0.0.5", 50000))
    r = de_fora.get("/api/contratos")
    assert r.status_code == 403 and "deste computador" in r.json()["detail"]
    assert de_fora.get("/api/sessao").json()["usuario"] is None


def test_sem_segredo_de_sessao_fora_do_modo_local_nao_sobe(monkeypatch):
    monkeypatch.delenv("FISCALIZACAO_SEM_LOGIN", raising=False)
    monkeypatch.delenv("FISCALIZACAO_SESSAO", raising=False)
    with pytest.raises(RuntimeError, match="FISCALIZACAO_SESSAO"):
        config_mod.carregar()


def test_v4_0_1_segredo_de_sessao_curto_nao_sobe(monkeypatch):
    monkeypatch.delenv("FISCALIZACAO_SEM_LOGIN", raising=False)
    monkeypatch.setenv("FISCALIZACAO_SESSAO", "curto-demais")
    with pytest.raises(RuntimeError, match="curto demais") as e:
        config_mod.carregar()
    assert "curto-demais" not in str(e.value)          # o valor do segredo nunca aparece na mensagem
    monkeypatch.setenv("FISCALIZACAO_SESSAO", "a" * 64)
    assert config_mod.carregar().segredo_sessao == "a" * 64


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


def test_auditor_ve_todos_os_contratos_ativos(com_login, sessao_db, sqlite_antigo, tmp_path):  # noqa: F811
    """Decisão 5 (Pedro, 13/11/2026): todo auditor ativo vê todos os contratos ativos, sem vínculo por contrato.
    A tabela usuario_contrato fica sem uso, guardada para uma restrição futura."""
    from app.contratos.modelos import Contrato
    from testes_web.test_importacao import _sqlite_vascular
    importar(sessao_db, sqlite_antigo, "chefe@saude.df.gov.br")
    importar(sessao_db, _sqlite_vascular(tmp_path), "chefe@saude.df.gov.br", contrato_id="055052-2025")
    acesso.adicionar(sessao_db, "fiscal@saude.df.gov.br", "auditor", None, por="chefe@saude.df.gov.br")
    sessao_db.commit()
    com_login.get("/teste/entrar/fiscal@saude.df.gov.br")
    assert sorted(c["numero"] for c in com_login.get("/api/contratos").json()) == ["055041/2025", "055052/2025"]
    from sqlalchemy import select
    vasc = sessao_db.scalar(select(Contrato).where(Contrato.numero == "055052/2025"))
    assert com_login.get(f"/api/contratos/{vasc.id}/competencias").status_code == 200
    vasc.ativo = False                                          # contrato desativado some para todos
    sessao_db.commit()
    assert [c["numero"] for c in com_login.get("/api/contratos").json()] == ["055041/2025"]
    assert com_login.get(f"/api/contratos/{vasc.id}/competencias").status_code == 403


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


# ------------------------------------------------------------------ revisão v3, 3.1: lista = Fechamento
@pytest.fixture
def sqlite_extra_e_glosa_total(tmp_path):
    """Um paciente com item extra cobrado e, ao mesmo tempo, glosa total (AIH ausente) e glosa de item."""
    from nucleo.importar import Cabecalho, gravar
    from nucleo.regras import DECISAO_PROPOSTA
    p = carregar()
    caminho = tmp_path / "extra.db"
    conn = banco_antigo.conectar(caminho, "055041-2025")
    banco_antigo.sincronizar_parametros(conn, p)
    pac = p.pacotes[3]
    linha = {"nome": "PACIENTE FICTICIO", "sigtap": pac.sigtap_principal, "chave_sisreg": "1", "aih": "2",
             "data_consulta_pre": date(2026, 8, 1), "data_admissao": date(2026, 8, 10), "data_alta": date(2026, 8, 10),
             "data_consulta_pos_1": date(2026, 8, 20), "procedimento": "VASECTOMIA", "valor": pac.valor_total,
             "observacao": None}
    cid = gravar(conn, Cabecalho("055041/2025", "08/2026", 8, 2026, None), [linha], p, "extra.xlsx", None)
    at = servico_antigo.atendimentos(conn, cid)[0]
    docs = {d.id: {"status": "nao_se_aplica" if d.padrao else "presente"} for d in p.documentos_do_pacote(3)}
    docs["descricao_cirurgica"]["data_documento"] = "2026-08-10"
    docs["sisreg"] = {"status": "ausente"}   # glosa total (a AIH deixou de ser, 04/12/2026)
    docs["espermograma"] = {"status": "ausente"}
    servico_antigo.salvar_documentos(conn, at["id"], docs)
    servico_antigo.salvar_extras(conn, at["id"], [{"tipo": "complicacao", "qtd": 1, "valor_cobrado": 250.0,
                                                   "tem_justificativa": 1}])
    servico_antigo.salvar_atendimento(conn, at["id"], {"status": "conferido"})
    servico_antigo.validar_competencia(conn, cid, p, hoje=date(2026, 11, 16))
    for ap in servico_antigo.apontamentos(conn, at["id"]):
        if ap["efeito"] != "bloqueio":
            servico_antigo.decidir(conn, at["id"], ap, DECISAO_PROPOSTA[ap["efeito"]], p=p)
    conn.close()
    return caminho


def test_v3_3_1_lista_de_competencias_bate_com_o_fechamento(local, sessao_db, sqlite_extra_e_glosa_total):
    importar(sessao_db, sqlite_extra_e_glosa_total, "chefe@saude.df.gov.br")
    sessao_db.commit()
    comp = local.get("/api/contratos/1/competencias").json()[0]
    f = local.get(f"/api/competencias/{comp['id']}/fechamento").json()
    assert Decimal(comp["cobrado"]) == Decimal(f["totais"]["cobrado"]) == Decimal("1463.11")   # 1.213,11 + extra
    assert Decimal(comp["glosa_decidida"]) == Decimal(f["totais"]["glosado"]) == Decimal("1463.11")   # sem somar 2×


# ------------------------------------------------------------------ revisão v3, 3.2: fechamento do vascular no web
def test_v3_3_2_fechamento_do_vascular_igual_ao_streamlit(local, sessao_db, tmp_path):
    from app.auditoria.modelos import Atendimento
    from nucleo.regras import DECISAO_PROPOSTA
    from testes_web.test_importacao import _sqlite_vascular
    v = carregar("055052-2025")
    caminho = _sqlite_vascular(tmp_path)
    conn = banco_antigo.conectar(caminho, "055052-2025")
    cid = banco_antigo.linha(conn, "SELECT id FROM competencia")["id"]
    at = servico_antigo.atendimentos(conn, cid)[0]
    docs = {d.id: {"status": "nao_se_aplica" if d.padrao else "presente"} for d in v.documentos_do_pacote(1)}
    docs["descricao_cirurgica"]["data_documento"] = "2026-09-08"
    servico_antigo.salvar_documentos(conn, at["id"], docs)
    servico_antigo.salvar_extras(conn, at["id"], [{"tipo": "exame", "qtd": 1, "valor_cobrado": 80.0,
                                                   "tem_justificativa": 1}])
    servico_antigo.salvar_atendimento(conn, at["id"], {"status": "conferido",
                                                      "correcoes": '{"lateralidade": "direita"}'})
    servico_antigo.validar_competencia(conn, cid, v, hoje=date(2026, 11, 16))
    for ap in servico_antigo.apontamentos(conn, at["id"]):
        if ap["efeito"] != "bloqueio":
            servico_antigo.decidir(conn, at["id"], ap, DECISAO_PROPOSTA[ap["efeito"]], p=v)
    t = servico_antigo.totais(servico_antigo.analise(conn, cid, v))
    conn.close()

    importar(sessao_db, caminho, "chefe@saude.df.gov.br", contrato_id="055052-2025")
    sessao_db.commit()
    from sqlalchemy import select
    a = sessao_db.scalars(select(Atendimento)).first()
    assert a.lateralidade == "direita" and "lateralidade" not in (a.correcoes or {})
    cont = next(c for c in local.get("/api/contratos").json() if c["numero"] == "055052/2025")
    comp = local.get(f"/api/contratos/{cont['id']}/competencias").json()[0]
    f = local.get(f"/api/competencias/{comp['id']}/fechamento").json()
    assert Decimal(f["totais"]["glosado"]) == Decimal(repr(t.glosado)) == Decimal("2089.40")
    assert Decimal(f["totais"]["aprovado"]) == Decimal(repr(t.aprovado)) == Decimal("1433.41")   # 1.353,41 + exame


# ------------------------------------------------------------------ revisão v3, 3.4: isolamento entre contratos
@pytest.fixture
def dois_contratos_mesmo_paciente(sessao_db, tmp_path):
    """HUEB e vascular com a MESMA chave SISREG e o MESMO nome de paciente (decisões 7 e 8)."""
    from nucleo.importar import Cabecalho, gravar
    from testes_web.test_importacao import _sqlite_vascular
    p = carregar()
    caminho = tmp_path / "hueb.db"
    conn = banco_antigo.conectar(caminho, "055041-2025")
    banco_antigo.sincronizar_parametros(conn, p)
    pac = p.pacotes[3]
    linha = {"nome": "PACIENTE FICTICIO", "sigtap": pac.sigtap_principal, "chave_sisreg": "111", "aih": "77",
             "data_consulta_pre": date(2026, 9, 1), "data_admissao": date(2026, 9, 10), "data_alta": date(2026, 9, 10),
             "data_consulta_pos_1": None, "procedimento": "VASECTOMIA", "valor": pac.valor_total, "observacao": None}
    gravar(conn, Cabecalho("055041/2025", "09/2026", 9, 2026, None), [linha], p, "hueb.xlsx", None)
    conn.close()
    pasta_v = tmp_path / "v"
    pasta_v.mkdir()
    importar(sessao_db, caminho, "chefe@saude.df.gov.br")
    importar(sessao_db, _sqlite_vascular(pasta_v), "chefe@saude.df.gov.br", contrato_id="055052-2025")
    sessao_db.commit()
    from sqlalchemy import select

    from app.contratos.modelos import Contrato
    return {n: c.id for n, c in ((c.numero, c) for c in sessao_db.scalars(select(Contrato)))}


def test_v3_3_4_nenhuma_rota_de_um_contrato_devolve_dado_do_outro(local, dois_contratos_mesmo_paciente):
    ids = dois_contratos_mesmo_paciente
    for numero, outro in (("055041/2025", "055052/2025"), ("055052/2025", "055041/2025")):
        comps = local.get(f"/api/contratos/{ids[numero]}/competencias").json()
        assert len(comps) == 1
        f = local.get(f"/api/competencias/{comps[0]['id']}/fechamento").json()
        assert len(f["pacientes"]) == 1
        pacote = f["pacientes"][0]["pacote"]
        assert ("arizes" in pacote) == (numero == "055052/2025")       # cada um com o pacote do próprio contrato


def test_v3_3_4_duplicidade_so_no_mesmo_contrato(sessao_db, dois_contratos_mesmo_paciente):
    from app.auditoria.duplicidade import historico_do_contrato
    ids = dois_contratos_mesmo_paciente
    for numero in ids:
        hist = historico_do_contrato(sessao_db, ids[numero])
        assert len(hist) == 1 and hist[0]["chave_sisreg"] == "111"
    # a R04 do núcleo, com o histórico do contrato, não acusa o paciente do outro contrato
    from nucleo.calculo import montar_caso
    from nucleo.regras import Contexto, aplicar_regras
    v = carregar("055052-2025")
    pac = v.pacotes[1]
    c = montar_caso({"id": -1, "nome": "PACIENTE FICTICIO", "chave_sisreg": "111", "aih_planilha": "999",
                     "valor_cobrado": 3442.81, "status": "nao_iniciado"}, pac, {}, {}, [], date(2026, 9, 1))
    hist = historico_do_contrato(sessao_db, ids["055052/2025"])
    r04 = [a for a in aplicar_regras(c, Contexto(v, date(2026, 11, 16), hist)) if a.regra == "R04"]
    assert len(r04) == 1 and "09/2026" in r04[0].mensagem                     # só o do próprio contrato


def test_v3_3_4_exportacao_por_contrato_nao_leva_o_outro(sessao_db, dois_contratos_mesmo_paciente, tmp_path):
    import json

    from app.competencias.exportacao import exportar_contrato
    ids = dois_contratos_mesmo_paciente
    dados = exportar_contrato(sessao_db, ids["055052/2025"])
    texto = json.dumps(dados, default=str)
    assert dados["contrato"]["numero"] == "055052/2025"
    assert len(dados["competencias"]) == 1 and len(dados["competencias"][0]["atendimentos"]) == 1
    assert "VASECTOMIA" not in texto.upper() and "04.09.04.024-0" not in texto


def test_v6_0_6_cookie_seguro_por_padrao_fora_do_modo_local(monkeypatch):
    monkeypatch.delenv("FISCALIZACAO_SEM_LOGIN", raising=False)
    monkeypatch.delenv("FISCALIZACAO_COOKIE_SEGURO", raising=False)
    monkeypatch.setenv("FISCALIZACAO_SESSAO", "a" * 64)
    monkeypatch.setenv("FISCALIZACAO_HOST", "127.0.0.1")       # atrás de proxy: host local, mas é produção
    assert config_mod.carregar().cookie_seguro is True
    monkeypatch.setenv("FISCALIZACAO_COOKIE_SEGURO", "0")
    assert config_mod.carregar().cookie_seguro is False
