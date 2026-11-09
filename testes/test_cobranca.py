"""Cada consulta cobrada é comparada com o PRÓPRIO documento (pedido do auditor, 09/11/2026)."""
from datetime import date

import pytest

from nucleo.calculo import calculo_base, montar_caso
from nucleo.cobranca import consultas_declaradas, docs_cobrados_padrao, linhas_do_pacote
from nucleo.parametros import carregar
from nucleo.regras import Contexto, aplicar_regras

P = carregar()
VAS = P.pacotes[3]
CONSULTA = "03.01.01.007-2"
REF = date(2026, 7, 1)


def caso_vas(cobrados, docs_cobrados, valor, ausentes=(), obs=None):
    at = {"id": 1, "nome": "X", "chave_sisreg": "1", "aih_planilha": "1", "valor_cobrado": valor,
          "data_consulta_pre": "2026-07-09", "data_admissao": "2026-07-18", "data_alta": "2026-07-18",
          "status": "em_conferencia", "itens_declarados": obs}
    docs = {d.id: {"status": "ausente" if d.id in ausentes else "presente"} for d in P.documentos_do_pacote(3)}
    linhas = [{"sigtap": s, "qtd_cobrada": q,
               "documentos": __import__("json").dumps(docs_cobrados[s]) if s in docs_cobrados else None}
              for s, q in cobrados.items()]
    return montar_caso(at, VAS, docs, linhas, [], REF)


def r05(c):
    return [a for a in aplicar_regras(c, Contexto(P, date(2026, 11, 9), [])) if a.regra == "R05"]


def test_pre_e_pos_cobradas_so_pre_recebida_glosa_100_da_pos():
    c = caso_vas({CONSULTA: 2, "04.09.04.024-0": 1}, {CONSULTA: ["anamnese_pre", "consulta_pos_1"]}, 1108.31,
                 ausentes=("pre_anestesica", "consulta_pos_1", "espermograma"))
    _, aprovado, glosa = calculo_base(c)
    assert (aprovado, glosa) == (pytest.approx(1008.31), pytest.approx(100.0))
    ap = r05(c)
    assert len(ap) == 1 and ap[0].valor_em_risco == pytest.approx(100.0) and ap[0].docs == ["consulta_pos_1"]


def test_julho_so_pre_cobrada_e_recebida_nao_glosa_a_pos_que_nao_foi_cobrada():
    obs = "Foi cobrado consulta pre cirurgica e procedimento."
    c = caso_vas({CONSULTA: 1, "04.09.04.024-0": 1}, {}, 1008.31,
                 ausentes=("pre_anestesica", "consulta_pos_1", "espermograma"), obs=obs)
    assert c.docs_cobrados[CONSULTA] == ["anamnese_pre"]
    _, aprovado, glosa = calculo_base(c)
    assert (aprovado, glosa) == (pytest.approx(1008.31), 0)
    assert not r05(c)


def test_consulta_cobrada_e_outra_recebida_nao_se_compensam():
    # cobrou a pré-anestésica (sem documento); a pós tem documento mas não foi cobrada
    c = caso_vas({CONSULTA: 1, "04.09.04.024-0": 1}, {CONSULTA: ["pre_anestesica"]}, 1008.31,
                 ausentes=("pre_anestesica", "anamnese_pre", "espermograma"))
    _, aprovado, glosa = calculo_base(c)
    assert glosa == pytest.approx(100.0)


def test_observacao_da_planilha_indica_qual_consulta():
    rtu = P.pacotes[2]
    obs = "Foi cobrado consulta pre cirurgica, pos cirurgica,pre anestesica,risco cirurgico, procedimento"
    assert consultas_declaradas(obs, rtu) == ["anamnese_pre", "pre_anestesica", "consulta_pos_1"]
    assert docs_cobrados_padrao(rtu, CONSULTA, 3, obs) == ["anamnese_pre", "pre_anestesica", "consulta_pos_1"]
    assert docs_cobrados_padrao(VAS, CONSULTA, 1, "consulta pre cirurgica e procedimento") == ["anamnese_pre"]


def test_linhas_por_procedimento_sem_oci_na_vasectomia():
    for pid, n in ((1, 6), (2, 7), (3, 5)):
        pac = P.pacotes[pid]
        linhas = linhas_do_pacote(pac, {}, {}, {}, REF)
        assert len(linhas) == n and sum(1 for l in linhas if l["consulta"]) == (4 if pid == 2 else 3)
    assert not any(l["sigtap"] == "09.02.01.001-8" for l in linhas_do_pacote(VAS, {}, {}, {}, REF))


def test_regras_novas_refazem_rascunhos_ja_gravados():
    from nucleo import banco, servico
    from nucleo.importar import gravar
    from nucleo.importar import Cabecalho
    conn = banco.conectar(":memory:")
    banco.sincronizar_parametros(conn, P)
    linha = {"nome": "FULANO", "sigtap": "04.09.04.024-0", "chave_sisreg": "1", "aih": "1", "valor": 1008.31,
             "data_consulta_pre": date(2026, 7, 9), "data_admissao": date(2026, 7, 18), "data_alta": date(2026, 7, 18),
             "observacao": "Foi cobrado consulta pre cirurgica e procedimento."}
    cid = gravar(conn, Cabecalho("055041/2025", "07/2026", 7, 2026, None), [linha], P, "x.xlsx", 1008.31)
    at_id = servico.atendimentos(conn, cid)[0]["id"]
    with conn:   # simula rascunho gravado pela regra antiga
        conn.execute("UPDATE atendimento SET status='em_conferencia', observacao_rascunho='glosa (R$ 204,80)' WHERE id=?",
                     (at_id,))
    assert servico.atualizar_regras(conn, P) == 1
    assert "204,80" not in servico.atendimentos(conn, cid)[0]["observacao_rascunho"]
    assert servico.atualizar_regras(conn, P) == 0   # só uma vez por versão das regras
