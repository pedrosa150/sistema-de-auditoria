"""Correções de regra do plano geral de melhoria (11/11/2026), etapa 1, itens 1.2 a 1.4.

Cenários confirmados no plano v2 (fase B), validados com hoje=11/11/2026.
"""
from datetime import date

import pytest

from nucleo import servico
from nucleo.calculo import consolidar
from nucleo.regras import Contexto, conta_do_cobrado
from testes.test_regressao import (CONSULTA, OCI, P, PROSTATA, VASECTOMIA, atendimento, cobrar_pacote_mais,
                                   competencia, conferir, linha)

HOJE = date(2026, 11, 11)
OBS_SEM_PRE = "Foi cobrado procedimento, risco, anatomo, consulta pre anestesica, 2 consultas pos"
OBS_COM_PRE = "Foi cobrado procedimento, risco, anatomo, consulta pre cirurgica, pre anestesica, 2 consultas pos"


def prostata(observacao, valor):
    l = linha("PRO", PROSTATA, valor, "7", "77", internacao_dias=2)
    l.update(observacao=observacao, data_consulta_pre=date(2026, 7, 1), data_admissao=date(2026, 7, 10),
             data_alta=date(2026, 7, 12))
    conn, cid = competencia(l)
    at = atendimento(conn, cid, "PRO")
    conferir(conn, at)
    servico.salvar_documentos(conn, at["id"], {
        "anamnese_pre": {"status": "presente", "data_documento": "2026-07-15"},       # depois da cirurgia (10/07)
        "consulta_pos_2": {"status": "presente", "data_documento": "2026-07-25"},     # antes do AP (30/07)
        "anatomopatologico": {"status": "presente", "data_documento": "2026-07-30"},
    })
    servico.validar_atendimento(conn, at["id"], P, hoje=HOJE)
    return conn, at


def glosas_por_regra(conn, at_id):
    return {a["regra"]: a["valor_em_risco"] for a in servico.apontamentos(conn, at_id)
            if a["efeito"] == "glosa_item"}


# ------------------------------------------------------------------ 1.2  R12 e R14 só glosam o que foi cobrado
def test_1_2_consulta_pre_nao_cobrada_nao_e_glosada():
    """Cenário confirmado: hoje R12 R$ 100 + R14 R$ 100; o devido é só R12 R$ 100."""
    conn, at = prostata(OBS_SEM_PRE, 7470.78)
    caso = servico.carregar_caso(conn, at["id"], P)
    assert caso.cobrados[CONSULTA] == 3 and "anamnese_pre" not in caso.docs_cobrados[CONSULTA]
    g = glosas_por_regra(conn, at["id"])
    assert "R14" not in g
    assert g.get("R12") == pytest.approx(100.0)
    # dúvida 26: não cobrada gera só observação, sem valor
    obs = [a for a in servico.apontamentos(conn, at["id"]) if a["regra"] == "R14"]
    assert [(a["efeito"], a["valor_em_risco"]) for a in obs] == [("observacao", 0)]
    rascunho = next(a for a in servico.atendimentos(conn, at["competencia_id"]) if a["id"] == at["id"])["observacao_rascunho"]
    assert "consulta pré-operatória tem data posterior à cirurgia. Como não foi cobrada, não gera glosa" in rascunho
    linha_obs = next(l for l in rascunho.splitlines() if "pré-operatória tem data posterior" in l)
    assert "R$" not in linha_obs


def test_1_2_consulta_pre_cobrada_continua_glosada():
    conn, at = prostata(OBS_COM_PRE, 7570.78)
    assert glosas_por_regra(conn, at["id"]).get("R14") == pytest.approx(100.0)


def test_1_2_segunda_pos_nao_cobrada_nao_e_glosada():
    obs = "Foi cobrado procedimento, risco, anatomo, consulta pre cirurgica, pre anestesica, consulta pos cirurgica"
    conn, at = prostata(obs, 7470.78)
    caso = servico.carregar_caso(conn, at["id"], P)
    assert "consulta_pos_2" not in caso.docs_cobrados[CONSULTA]
    g = glosas_por_regra(conn, at["id"])
    assert "R12" not in g and g.get("R14") == pytest.approx(100.0)
    obs = [a for a in servico.apontamentos(conn, at["id"]) if a["regra"] == "R12"]
    assert [a["efeito"] for a in obs] == ["observacao"]


# ------------------------------------------------------------------ 1.3  alerta falso da R08 "soma_itens"
def _vasectomia(valor, com_oci):
    conn, cid = competencia(linha("VAS", VASECTOMIA, valor, "1", "11"))
    at = atendimento(conn, cid, "VAS")
    cobrar_pacote_mais(conn, at, {OCI: 1} if com_oci else {})
    conferir(conn, at)
    servico.validar_atendimento(conn, at["id"], P, hoje=HOJE)
    return conn, at


def _tem_alerta_soma(conn, at_id):
    return any(a["chave"] == "R08||soma_itens" for a in servico.apontamentos(conn, at_id))


def test_1_3_vasectomia_com_oci_marcada_sem_alerta():
    conn, at = _vasectomia(1343.11, com_oci=True)
    assert not _tem_alerta_soma(conn, at["id"])
    assert set(glosas_por_regra(conn, at["id"])) == {"R09"}


def test_1_3_vasectomia_sem_oci_marcada_sem_alerta_a_r08_explica():
    conn, at = _vasectomia(1343.11, com_oci=False)
    assert not _tem_alerta_soma(conn, at["id"])
    assert glosas_por_regra(conn, at["id"]) == {"R08": pytest.approx(130.0)}


def test_1_3_itens_somam_mais_que_o_cobrado_gera_alerta():
    conn, at = _vasectomia(1200.00, com_oci=False)
    assert _tem_alerta_soma(conn, at["id"])


def test_1_3_tela_usa_as_quantidades_editadas():
    """A tela do paciente passa as quantidades em edição para a mesma função da R08."""
    conn, at = _vasectomia(1343.11, com_oci=True)
    caso = servico.carregar_caso(conn, at["id"], P)
    ctx = Contexto(P, HOJE)
    assert conta_do_cobrado(caso, ctx).itens_explicam
    menos_uma_consulta = {**caso.cobrados, CONSULTA: caso.cobrados[CONSULTA] - 1}
    assert not conta_do_cobrado(caso, ctx, menos_uma_consulta).itens_explicam


# ------------------------------------------------------------------ 1.4  decisão desatualizada não soma
def test_1_4_decisao_desatualizada_nao_entra_na_glosa():
    conn, cid = competencia(linha("PRO", PROSTATA, 7570.78, "2", "22", internacao_dias=2))
    at = atendimento(conn, cid, "PRO")
    conferir(conn, at, ausentes=("consulta_pos_2",))
    servico.validar_atendimento(conn, at["id"], P, hoje=HOJE)
    ap = next(a for a in servico.apontamentos(conn, at["id"]) if a["regra"] == "R05")
    servico.decidir(conn, at["id"], ap, "glosar", p=P)
    conferir(conn, at, ausentes=("consulta_pos_2", "consulta_pos_1"))
    servico.validar_atendimento(conn, at["id"], P, hoje=HOJE)
    decs = list(servico.decisoes(conn, at["id"]).values())
    assert any(d["desatualizada"] for d in decs)
    caso = servico.carregar_caso(conn, at["id"], P)
    assert consolidar(caso, decs).glosa == 0
    linha_analise = servico.analise(conn, cid, P)[0]
    assert linha_analise.resultado.glosa == 0
    assert linha_analise.glosa_pendente == pytest.approx(200.0)   # o valor volta como proposta pendente


# ------------------------------------------------------------------ 1.10  revalidar quando o YAML muda
def test_1_10_mudar_parametro_revalida_e_comentario_nao(tmp_path):
    import shutil
    from nucleo.parametros import CONTRATO_PADRAO, carregar, pasta_contrato
    conn, at = _vasectomia(1213.11, com_oci=False)
    assert servico.atualizar_regras(conn, P) == 1      # primeira vez: grava a assinatura
    assert servico.atualizar_regras(conn, P) == 0

    pasta = tmp_path / CONTRATO_PADRAO
    shutil.copytree(pasta_contrato(CONTRATO_PADRAO), pasta)
    contrato = pasta / "contrato.yaml"
    contrato.write_text("# só um comentário novo\n" + contrato.read_text(encoding="utf-8"), encoding="utf-8")
    assert carregar(pasta).assinatura == P.assinatura
    assert servico.atualizar_regras(conn, carregar(pasta)) == 0

    texto = contrato.read_text(encoding="utf-8")
    assert "tc_previa_dias: 30" in texto
    contrato.write_text(texto.replace("tc_previa_dias: 30", "tc_previa_dias: 31"), encoding="utf-8")
    p2 = carregar(pasta)
    assert p2.assinatura != P.assinatura
    assert servico.atualizar_regras(conn, p2) == 1


# ------------------------------------------------------------------ desconto do IMR: empate para cima
def test_desconto_imr_empate_arredonda_para_cima():
    from nucleo.imr import Indicador, ResultadoIMR

    def resultado(aprovado, pct):
        ind = Indicador(1, "x", "x", 0, 0, 0, "%", False, pct, "")
        return ResultadoIMR([ind], aprovado)

    # 1.000,25 × 1% = 10,0025 → 10,00 (não é empate)
    assert resultado(1000.25, 0.01).desconto == 10.00
    # 1.000,50 × 1% = 10,005 → empate: para cima, 10,01 (o round do Python dava 10,0 ou 10,01 conforme o binário)
    assert resultado(1000.50, 0.01).desconto == 10.01
    assert resultado(1000.50, 0.01).a_pagar == 990.49
    # 1.234,50 × 3% = 37,035 → 37,04
    assert resultado(1234.50, 0.03).desconto == 37.04
    # Agosto/26: 2% sobre 369.524,45 = 7.390,489 → 7.390,49
    assert resultado(369524.45, 0.02).desconto == 7390.49
