"""Importação SQLite → PostgreSQL (plano geral 3.3), sobre um banco montado pelo sistema atual."""
import sqlite3
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.auditoria.modelos import Decisao, DecisaoHistorico, VerificacaoDocumento
from app.competencias.importacao_sqlite import ImportacaoDivergente, ValoresComMaisDeDuasCasas, importar
from app.competencias.modelos import Competencia, PrecoAplicado
from nucleo import banco, servico
from nucleo.importar import Cabecalho, gravar, ler_planilha
from nucleo.parametros import carregar
from nucleo.regras import DECISAO_PROPOSTA

RAIZ = Path(__file__).resolve().parent.parent
POR = "teste@modo.local"
P = carregar()


@pytest.fixture(scope="module")
def sqlite_antigo(tmp_path_factory):
    """Duas competências pelo sistema atual: 08/2026 conferida e decidida (e fechada) e 07/2026 só importada."""
    exemplo = RAIZ / "exemplos" / "entrada_exemplo_08-2026.xlsx"
    caminho = tmp_path_factory.mktemp("sqlite") / "antigo.db"
    conn = banco.conectar(caminho)
    banco.sincronizar_parametros(conn, P)
    leitura = ler_planilha(str(exemplo))
    cid = gravar(conn, leitura.cabecalho, leitura.linhas, P, exemplo.name, leitura.total_declarado, por="auditor@x.gov.br")
    for a in servico.atendimentos(conn, cid):
        docs = {d.id: {"status": "nao_se_aplica" if d.padrao else "presente"} for d in P.documentos_do_pacote(a["pacote_id"])}
        if a["pacote_id"] == 3:
            docs["espermograma"] = {"status": "ausente"}
        servico.salvar_documentos(conn, a["id"], docs)
        servico.salvar_atendimento(conn, a["id"], {"status": "conferido", "justificativa_alta_precoce": "ok"})
    servico.validar_competencia(conn, cid, P, hoje=date(2026, 11, 11))
    for a in servico.atendimentos(conn, cid):
        for ap in servico.apontamentos(conn, a["id"]):
            if ap["efeito"] != "bloqueio":
                servico.decidir(conn, a["id"], ap, DECISAO_PROPOSTA[ap["efeito"]], p=P, por="auditor@x.gov.br")
    servico.fechar_competencia(conn, cid, por="auditor@x.gov.br")
    linhas = [dict(l, chave_sisreg=f"9{l['chave_sisreg']}", aih=f"9{l['aih']}") for l in leitura.linhas[:5]]
    gravar(conn, Cabecalho("055041/2025", "07/2026", 7, 2026, None), linhas, P, "jul.xlsx", None)
    with conn:   # documento que existia num YAML antigo e saiu do contrato
        conn.execute("INSERT OR IGNORE INTO documento_tipo VALUES ('email_crdf','E-mail CRDF','[1,2,3]',NULL,NULL,99)")
        conn.execute("INSERT INTO verificacao_documento (atendimento_id, documento_id, status) "
                     "SELECT id, 'email_crdf', 'ausente' FROM atendimento WHERE competencia_id=?", (cid,))
    conn.close()
    return caminho


def test_importa_e_confere_os_totais(s, sqlite_antigo):
    rel = importar(s, sqlite_antigo, POR)
    s.commit()
    comps = {c["rotulo"]: c for c in rel.competencias}
    assert comps["08/2026"]["pacientes"] == 83 and comps["08/2026"]["cobrado"] == Decimal("393761.51")
    assert comps["08/2026"]["glosa"] == 39 * Decimal("4.80") + Decimal("100.00")   # espermogramas + R14
    assert comps["07/2026"]["pacientes"] == 5
    assert rel.documentos_fora_do_contrato == {"email_crdf": 83}
    assert rel.mais_de_duas_casas == []
    situacao = dict(s.execute(select(Competencia.rotulo, Competencia.status)).all())
    assert situacao == {"08/2026": "fechada", "07/2026": "aberta"}
    # decisões com autor e histórico; preço aplicado gravado por competência
    assert s.scalar(select(func.count()).select_from(Decisao).where(Decisao.decidido_por == "auditor@x.gov.br")) > 0
    assert s.scalar(select(func.count()).select_from(DecisaoHistorico)) == s.scalar(select(func.count()).select_from(Decisao))
    assert s.scalar(select(func.count()).select_from(PrecoAplicado)) == 2 * 11
    assert s.scalar(select(func.count()).select_from(VerificacaoDocumento)
                    .where(VerificacaoDocumento.documento_codigo == "email_crdf")) == 0


def test_valor_com_mais_de_duas_casas_para_a_importacao_e_e_listado(s, sqlite_antigo, tmp_path):
    copia = tmp_path / "copia.db"
    origem, destino = sqlite3.connect(sqlite_antigo), sqlite3.connect(copia)
    origem.backup(destino)
    with destino:
        destino.execute("UPDATE atendimento SET valor_cobrado = 1213.115 WHERE id = (SELECT MIN(id) FROM atendimento "
                        "WHERE competencia_id = (SELECT id FROM competencia WHERE rotulo='07/2026'))")
    origem.close()
    destino.close()
    with pytest.raises(ValoresComMaisDeDuasCasas) as erro:
        importar(s, copia, POR)
    assert any("1213.115" in x for x in erro.value.valores)
    s.rollback()
    assert s.scalar(select(func.count()).select_from(Competencia)) == 0


def test_divergencia_desfaz_tudo(s, sqlite_antigo, monkeypatch):
    from app.competencias import importacao_sqlite as mod
    original = mod._totais_pg
    monkeypatch.setattr(mod, "_totais_pg", lambda sess, cid: {**original(sess, cid), "pacientes": -1})
    with pytest.raises(ImportacaoDivergente):
        importar(s, sqlite_antigo, POR)
    s.rollback()
    assert s.scalar(select(func.count()).select_from(Competencia)) == 0
