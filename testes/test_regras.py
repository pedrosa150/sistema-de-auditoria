"""Seção 4: cada regra tem um caso que dispara e um que não dispara."""
from datetime import date

import pytest

from nucleo.calculo import calculo_base, consolidar, montar_caso
from nucleo.parametros import carregar
from nucleo.regras import Contexto, aplicar_regras
from nucleo.servico import decisoes_propostas

P = carregar()
HOJE = date(2026, 11, 6)
REF = date(2026, 8, 1)


def todos_presentes(pid):
    return {d.id: {"status": "presente"} for d in P.documentos_do_pacote(pid)}


def caso(pid=3, docs=None, cobrados=None, extras=None, **campos):
    pac = P.pacotes[pid]
    at = {"id": 1, "nome": "FULANO DE TAL", "chave_sisreg": "123", "aih_planilha": "999",
          "valor_cobrado": pac.valor_total, "data_consulta_pre": "2026-08-01", "data_admissao": "2026-08-10",
          "data_alta": "2026-08-12" if pid != 3 else "2026-08-10", "risco_cardiologista": 1,
          "status": "conferido"}
    at.update(campos)
    d = todos_presentes(pid)
    d["descricao_cirurgica"]["data_documento"] = at["data_admissao"]   # recebida sem data é bloqueio (v3, 1.4)
    d.update(docs or {})
    cob = cobrados if cobrados is not None else {i.sigtap: i.qtd_prevista for i in pac.itens}
    return montar_caso(at, pac, d, cob, extras or [], REF)


def regras(c, historico=None):
    return aplicar_regras(c, Contexto(P, HOJE, historico or []))


def ids(aps):
    return {a.regra for a in aps}


def test_caso_limpo_nao_gera_apontamento():
    for pid in (1, 2, 3):
        assert regras(caso(pid)) == [], pid


# ---- seção 4.1: exemplo da vasectomia
def test_exemplo_vasectomia_pacote_cheio_glosa_204_80():
    docs = {k: {"status": "ausente"} for k in ("pre_anestesica", "consulta_pos_1", "espermograma")}
    c = caso(3, docs)
    _, aprovado, glosa = calculo_base(c)
    assert aprovado == pytest.approx(1008.31)
    assert glosa == pytest.approx(204.80)
    aps = regras(c)
    assert sum(a.valor_em_risco for a in aps if a.regra == "R05") == pytest.approx(204.80)


def test_exemplo_vasectomia_cobrou_1008_31_glosa_zero():
    docs = {k: {"status": "ausente"} for k in ("pre_anestesica", "consulta_pos_1", "espermograma")}
    c = caso(3, docs, cobrados={"03.01.01.007-2": 1, "04.09.04.024-0": 1}, valor_cobrado=1008.31)
    _, aprovado, glosa = calculo_base(c)
    assert (aprovado, glosa) == (pytest.approx(1008.31), 0)
    assert "R05" not in ids(regras(c))


def test_r01():
    assert "R01" in ids(regras(caso(chave_sisreg="")))
    assert "R01" in ids(regras(caso(docs={"sisreg": {"status": "ausente"}})))
    assert "R01" not in ids(regras(caso()))


def test_r02():
    assert "R02" in ids(regras(caso(data_autorizacao="2026-04-01")))
    assert "R02" not in ids(regras(caso(data_autorizacao="2026-07-01")))


def test_r03():
    assert "R03" in ids(regras(caso(data_nascimento="2010-01-01")))
    assert "R03" not in ids(regras(caso(data_nascimento="1980-01-01")))


def test_r04():
    hist = [{"id": 2, "nome": "OUTRO", "chave_sisreg": "123", "aih_planilha": "1", "rotulo": "07/2026"}]
    assert "R04" in ids(regras(caso(), hist))
    hist[0]["chave_sisreg"] = "456"
    assert "R04" not in ids(regras(caso(), hist))


def test_r05_r06():
    assert "R05" in ids(regras(caso(2, docs={"anatomopatologico": {"status": "ausente"}})))
    aps = regras(caso(2, docs={"anatomopatologico": {"status": "irregular", "motivo_irregularidade": "sem assinatura"}}))
    assert "R06" in ids(aps) and "R05" not in ids(aps)


def test_r07():
    assert "R07" in ids(regras(caso(3, cobrados={"03.01.01.007-2": 4, "04.09.04.024-0": 1, "02.02.09.026-4": 1})))
    assert "R07" not in ids(regras(caso(3)))


def test_r08():
    aps = regras(caso(3, valor_cobrado=1300.00))
    assert any(a.regra == "R08" and a.efeito == "glosa_item" and a.valor_em_risco == pytest.approx(86.89) for a in aps)
    assert "R08" not in ids(regras(caso(3)))


def test_r09():
    cob = {"03.01.01.007-2": 3, "04.09.04.024-0": 1, "02.02.09.026-4": 1, "09.02.01.001-8": 1}
    assert "R09" in ids(regras(caso(3, cobrados=cob)))
    assert "R09" not in ids(regras(caso(3)))


def test_r10():
    assert "R10" in ids(regras(caso(2, risco_cardiologista=0)))
    assert "R10" not in ids(regras(caso(2)))


def test_r11():
    aps = regras(caso(1, docs={"retirada_duplo_j": {"status": "ausente"}}))
    assert "R11" in ids(aps) and "R05" not in ids(aps)
    assert next(a for a in aps if a.regra == "R11").valor_em_risco == pytest.approx(29.84)
    assert "R11" not in ids(regras(caso(1)))


def test_r12():
    assert "R12" in ids(regras(caso(2, data_resultado_ap="2026-08-25", data_consulta_pos_2="2026-08-20")))
    assert "R12" not in ids(regras(caso(2, data_resultado_ap="2026-08-25", data_consulta_pos_2="2026-08-30")))


def test_r13():
    assert "R13" in ids(regras(caso(3, data_consulta_pos_1="2026-09-01")))
    assert "R13" not in ids(regras(caso(3, data_consulta_pos_1="2026-08-20")))


def test_r14():
    assert "R14" in ids(regras(caso(data_consulta_pre="2026-08-12")))
    assert "R14" not in ids(regras(caso()))


def test_r15():
    # o prazo de 15 dias até a 1ª consulta conta da autorização do SISREG (o encaminhamento saiu da tela)
    assert "R15" in ids(regras(caso(data_autorizacao="2026-06-01")))
    assert "R15" not in ids(regras(caso(data_autorizacao="2026-07-25")))
    assert "R15" not in ids(regras(caso(data_encaminhamento="2026-06-01")))


def test_r16():
    assert "R16" in ids(regras(caso(2, data_alta="2026-08-11")))
    assert "R16" not in ids(regras(caso(2, data_alta="2026-08-11", justificativa_alta_precoce="boa evolução")))


def test_r17():
    assert "R17" in ids(regras(caso(correcoes={"aih_planilha": "888"})))
    assert "R17" not in ids(regras(caso(correcoes={})))


def test_r18_r19():
    sem_just = [{"id": 1, "tipo": "tc", "sigtap": "02.06.03.001-0", "qtd": 1, "valor_cobrado": 138.63, "tem_justificativa": 0}]
    assert "R18" in ids(regras(caso(1, extras=sem_just)))
    previa = [{"id": 1, "tipo": "tc", "sigtap": "02.06.03.001-0", "qtd": 1, "valor_cobrado": 138.63, "tem_justificativa": 1,
               "data_exame_previo": "2026-07-25"}]
    assert "R19" in ids(regras(caso(1, extras=previa)))
    ok = [{**previa[0], "data_exame_previo": "2026-05-01"}]
    assert not ids(regras(caso(1, extras=ok))) & {"R18", "R19"}


def test_r20():
    assert "R20" in ids(regras(caso(risco_indicou_uti=1)))
    assert "R20" not in ids(regras(caso()))


def test_r21():
    aps = regras(caso(1, docs={"tcle": {"status": "irregular", "motivo_irregularidade": "assinado por outra pessoa"},
                               "boletim_anestesico": {"status": "ausente"}}))
    efeitos = {a.detalhe: a.efeito for a in aps if a.regra == "R21"}
    assert efeitos == {"tcle": "observacao", "boletim_anestesico": "alerta"}
    assert "R21" not in ids(regras(caso(1)))


def test_r22():
    assert "R22" in ids(regras(caso(data_alta="2026-08-01", data_admissao="2026-08-10")))
    assert "R22" in ids(regras(caso(data_admissao="2027-01-10", data_alta="2027-01-10")))
    assert "R22" not in ids(regras(caso()))


def test_r23_aih_ausente_glosa_total():
    """Pedro, 14/12/2026: a AIH não apresentada volta a dar glosa total."""
    c = caso(docs={"aih": {"status": "ausente"}})
    aps = [a for a in regras(c) if a.regra == "R23"]
    assert [(a.efeito, a.valor_em_risco) for a in aps] == [("glosa_total", c.total_cobrado)]
    assert aps[0].mensagem == "Espelho da AIH não encaminhado."
    r = consolidar(c, decisoes_propostas([a.__dict__ | {"chave": a.chave} for a in regras(c)]))
    assert r.glosa_total and r.glosa == pytest.approx(c.total_cobrado)


def test_r23_aih_irregular_sem_glosa():
    """Entendimento institucional, Documento SEI nº 206112288 (Pedro, 04/12 e 14/12/2026): AIH irregular
    (inconsistente) não gera glosa; fica como observação, com o motivo do auditor."""
    c = caso(docs={"aih": {"status": "irregular", "motivo_irregularidade": "não contempla o espermograma"}})
    aps = [a for a in regras(c) if a.regra == "R23"]
    assert [(a.efeito, a.valor_em_risco) for a in aps] == [("observacao", 0)]
    assert "sem repercussão financeira" in aps[0].mensagem
    assert aps[0].mensagem.startswith("Espelho da AIH irregular (não contempla o espermograma)")
    assert consolidar(c, decisoes_propostas([a.__dict__ | {"chave": a.chave} for a in regras(c)])).glosa == 0
    assert "R23" not in ids(regras(caso()))


def test_nao_conferido_so_bloqueia():
    c = caso(status="nao_iniciado", docs={k: {"status": None} for k in todos_presentes(3)})
    assert ids(regras(c)) == {"R00"}


# ---- consolidação: só decisão do auditor vale
def test_consolidar_glosa_total_e_item():
    c = caso(3)
    r = consolidar(c, [{"regra": "R01", "decisao": "glosar", "valor_final": 1213.11}])
    assert r.glosa_total and r.aprovado == 0
    r = consolidar(c, [{"regra": "R05", "decisao": "glosar", "valor_final": 4.80, "item_sigtap": "02.02.09.026-4", "qtd": 1}])
    assert r.aprovado == pytest.approx(1208.31) and r.glosa_qtd == {"02.02.09.026-4": 1}
    r = consolidar(c, [{"regra": "R05", "decisao": "aceitar", "valor_final": 0}])
    assert r.aprovado == pytest.approx(1213.11)
    r = consolidar(c, [{"regra": "R05", "decisao": "glosar", "valor_final": 4.80, "orfa": 1}])
    assert r.aprovado == pytest.approx(1213.11)


def test_r24_documento_com_foto_gera_glosa_total():
    aps = regras(caso(3, docs={"doc_foto": {"status": "ausente"}}))
    r24 = [a for a in aps if a.regra == "R24"]
    assert len(r24) == 1 and r24[0].efeito == "glosa_total"
    assert r24[0].valor_em_risco == pytest.approx(1213.11)
    assert "R21" not in ids(aps)            # não duplica como documento geral
    assert "R24" not in ids(regras(caso(3)))
    r = consolidar(caso(3), [{"regra": "R24", "decisao": "glosar", "valor_final": 1213.11}])
    assert r.glosa_total and r.aprovado == 0


def test_email_crdf_saiu_do_checklist():
    assert "email_crdf" not in P.documentos


def test_r12_usa_datas_do_checklist():
    docs = {"anatomopatologico": {"status": "presente", "data_documento": "2026-08-25"},
            "consulta_pos_2": {"status": "presente", "data_documento": "2026-08-20"}}
    assert "R12" in ids(regras(caso(2, docs=docs)))
    docs["consulta_pos_2"]["data_documento"] = "2026-08-30"
    assert "R12" not in ids(regras(caso(2, docs=docs)))


def test_toda_regra_tem_nome():
    from nucleo.regras import NOMES_REGRAS, REGRAS
    import inspect, re
    codigos = set(re.findall(r'"(R\d\d)"', "".join(inspect.getsource(r) for r in REGRAS)))
    assert codigos <= set(NOMES_REGRAS), codigos - set(NOMES_REGRAS)


# ---- C3: excesso de cobrança explicado por item não é glosado duas vezes (plano 1.2)
def _glosas_valor(c):
    return sorted((a.regra, round(a.valor_em_risco, 2)) for a in regras(c) if a.efeito == "glosa_item")


_VAS_COM_OCI = {"03.01.01.007-2": 3, "04.09.04.024-0": 1, "02.02.09.026-4": 1, "09.02.01.001-8": 1}
_VAS_SEM_OCI = {"03.01.01.007-2": 3, "04.09.04.024-0": 1, "02.02.09.026-4": 1}


@pytest.mark.parametrize("pid,valor,cobrados,esperado", [
    (3, 1343.11, _VAS_COM_OCI, [("R09", 130.0)]),
    (3, 1343.11, _VAS_SEM_OCI, [("R08", 130.0)]),
    (1, 8559.84, {"03.01.01.007-2": 4, "09.02.01.001-8": 1, "04.09.01.059-6": 1, "04.09.01.015-4": 1},
     [("R07", 100.0)]),
    (3, 1400.00, _VAS_COM_OCI, [("R08", 56.89), ("R09", 130.0)]),
])
def test_c3_r08_so_glosa_a_sobra(pid, valor, cobrados, esperado):
    assert _glosas_valor(caso(pid, cobrados=cobrados, valor_cobrado=valor)) == esperado


def test_c3_consolidar_glosa_so_a_oci():
    c = caso(3, cobrados=_VAS_COM_OCI, valor_cobrado=1343.11)
    decs = [{"regra": a.regra, "decisao": "glosar", "valor_final": a.valor_em_risco, "item_sigtap": a.item_sigtap,
             "qtd": a.qtd} for a in regras(c) if a.efeito == "glosa_item"]
    r = consolidar(c, decs)
    assert r.glosa == pytest.approx(130.0) and r.aprovado == pytest.approx(1213.11)


# ---- A5: documento sem marcação num paciente já conferido bloqueia em vez de glosar (plano 1.5)
@pytest.mark.parametrize("doc,regra", [("doc_foto", "R24"), ("aih", "R23"), ("sisreg", "R01"), ("tcle", "R21")])
def test_a5_documento_nao_marcado_vira_bloqueio(doc, regra):
    aps = [a for a in regras(caso(3, docs={doc: {"status": None}})) if a.regra == regra]
    assert len(aps) == 1 and aps[0].efeito == "bloqueio" and aps[0].valor_em_risco == 0
    assert "reconferir" in aps[0].mensagem.lower()


# ---- A3: a data do documento no checklist prevalece sobre a da planilha (plano 3.1)
def test_a3_data_do_checklist_prevalece_e_gera_divergencia():
    docs = {"anamnese_pre": {"status": "presente", "data_documento": "2026-08-05"}}
    c = caso(3, docs=docs)                                  # planilha: consulta pré em 01/08
    assert c.at["data_consulta_pre"] == date(2026, 8, 5)
    r17 = [a for a in regras(c) if a.regra == "R17"]
    assert [a.detalhe for a in r17] == ["data_consulta_pre"] and r17[0].efeito == "observacao"
    assert "01/08/2026" in r17[0].mensagem and "05/08/2026" in r17[0].mensagem


def test_a3_data_do_checklist_alimenta_as_regras_de_prazo():
    docs = {"anamnese_pre": {"status": "presente", "data_documento": "2026-08-12"}}   # depois da cirurgia (10/08)
    assert "R14" in ids(regras(caso(3, docs=docs)))


def test_a3_mesma_data_nao_gera_divergencia():
    docs = {"anamnese_pre": {"status": "presente", "data_documento": "2026-08-01"}}
    assert "R17" not in ids(regras(caso(3, docs=docs)))


def test_a3_correcao_do_auditor_vence_o_checklist():
    docs = {"anamnese_pre": {"status": "presente", "data_documento": "2026-08-05"}}
    c = caso(3, docs=docs, correcoes={"data_consulta_pre": "2026-08-03"})
    assert c.at["data_consulta_pre"] == date(2026, 8, 3)


def test_a3_segunda_consulta_pos_vai_para_a_saida():
    docs = {"consulta_pos_2": {"status": "presente", "data_documento": "2026-08-30"}}
    assert caso(2, docs=docs).at["data_consulta_pos_2"] == date(2026, 8, 30)


# ---- M1: "Salvar" deixa em conferência; só "Concluir" libera o fechamento (plano 3.5)
def test_m1_em_conferencia_bloqueia_mas_ja_mostra_as_regras():
    aps = regras(caso(3, docs={"espermograma": {"status": "ausente"}}, status="em_conferencia"))
    r00 = [a for a in aps if a.regra == "R00"]
    assert len(r00) == 1 and r00[0].efeito == "bloqueio" and "concluir" in r00[0].mensagem.lower()
    assert "R05" in ids(aps)            # as glosas já aparecem enquanto confere


def test_m1_conferido_e_com_pendencia_nao_bloqueiam():
    for status in ("conferido", "com_pendencia"):
        assert "R00" not in ids(regras(caso(3, status=status)))
