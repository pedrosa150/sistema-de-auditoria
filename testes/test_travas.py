"""Fase 2 do plano: competência fechada não pode ser alterada (C4) e exclusão segura."""
from datetime import date

import pytest

from nucleo import banco, servico
from nucleo.parametros import carregar
from testes.test_regressao import VASECTOMIA, atendimento, competencia, conferir, linha

P = carregar()
HOJE = date(2026, 11, 6)


@pytest.fixture
def fechada():
    conn, cid = competencia(linha("VAS", VASECTOMIA, 1213.11, "1", "11"))
    at = atendimento(conn, cid, "VAS")
    conferir(conn, at, ausentes=("espermograma",))
    servico.validar_competencia(conn, cid, P, hoje=HOJE)
    ap = next(a for a in servico.apontamentos(conn, at["id"]) if a["regra"] == "R05")
    servico.decidir(conn, at["id"], ap, "glosar", p=P)
    servico.fechar_competencia(conn, cid)
    return conn, cid, at, ap


@pytest.mark.parametrize("acao", [
    lambda c, cid, at, ap: servico.salvar_atendimento(c, at["id"], {"houve_obito": 1}),
    lambda c, cid, at, ap: servico.salvar_documentos(c, at["id"], {"espermograma": {"status": "presente"}}),
    lambda c, cid, at, ap: servico.salvar_cobrados(c, at["id"], {}, {}),
    lambda c, cid, at, ap: servico.salvar_extras(c, at["id"], []),
    lambda c, cid, at, ap: servico.validar_atendimento(c, at["id"], P, hoje=HOJE),
    lambda c, cid, at, ap: servico.validar_competencia(c, cid, P, hoje=HOJE),
    lambda c, cid, at, ap: servico.decidir(c, at["id"], ap, "aceitar", justificativa="x"),
    lambda c, cid, at, ap: servico.desfazer_decisao(c, at["id"], ap["chave"]),
    lambda c, cid, at, ap: servico.excluir_competencia(c, cid),
    lambda c, cid, at, ap: servico.salvar_dados_competencia(c, cid, "SEI 1", None, 0),
], ids=["salvar_atendimento", "salvar_documentos", "salvar_cobrados", "salvar_extras", "validar_atendimento",
        "validar_competencia", "decidir", "desfazer_decisao", "excluir", "dados_competencia"])
def test_competencia_fechada_nao_aceita_alteracao(fechada, acao):
    conn, cid, at, ap = fechada
    with pytest.raises(servico.CompetenciaFechada):
        acao(conn, cid, at, ap)


def test_reabrir_exige_justificativa_e_registra_eventos(fechada):
    conn, cid, at, ap = fechada
    with pytest.raises(ValueError):
        servico.reabrir_competencia(conn, cid, "  ")
    servico.reabrir_competencia(conn, cid, "hospital reenviou o laudo")
    servico.salvar_atendimento(conn, at["id"], {"houve_obito": 0})          # aberta de novo
    eventos = [(e["tipo"], e["justificativa"]) for e in servico.eventos_competencia(conn, cid)]
    assert eventos == [("fechamento", None), ("reabertura", "hospital reenviou o laudo")]


def test_excluir_faz_backup_antes(tmp_path):
    caminho = tmp_path / "f.db"
    conn = banco.conectar(caminho)
    banco.sincronizar_parametros(conn, P)
    conn.execute("INSERT INTO competencia (mes, ano, rotulo, status, criado_em) VALUES (8, 2026, '08/2026', 'aberta', 'x')")
    conn.commit()
    destino = servico.excluir_competencia(conn, 1)
    assert destino and destino.exists()
    copia = banco.conectar(destino)
    assert copia.execute("SELECT COUNT(*) FROM competencia").fetchone()[0] == 1     # o backup tem a competência
    assert conn.execute("SELECT COUNT(*) FROM competencia").fetchone()[0] == 0
