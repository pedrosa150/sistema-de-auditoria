"""Contrato 055047/2025 — HUEB, Cirurgia Vascular (docs/plano_contrato_vascular_hueb.md).

Mesmo Edital 04/2025 e mesmo texto do 055052/2025 (HC Ceilândia): as regras são as mesmas e já estão testadas em
testes/test_vascular.py. Aqui: o que é próprio deste contrato (cabeçalho, quantidade, valor, preços, banco) e um caso
de cada regra que muda valor, para provar que os parâmetros do HUEB Vascular acionam as mesmas regras.
"""
from datetime import date

import pytest

from nucleo import banco, imr
from nucleo.calculo import consolidar, montar_caso
from nucleo.parametros import carregar, contratos_disponiveis
from nucleo.regras import Contexto, aplicar_regras
from nucleo.servico import decisoes_propostas

V = carregar("055047-2025")
HC = carregar("055052-2025")
PAC = V.pacotes[1]
HOJE = date(2026, 11, 24)
REF = date(2026, 6, 1)
SIG_PROC, SIG_DOPPLER = "04.06.02.056-6", "02.05.01.004-0"


def caso(docs=None, cobrados=None, lado=None, **campos):
    d = {doc.id: {"status": "presente"} for doc in V.documentos_do_pacote(1)}
    d["declaracao_obito"] = {"status": "nao_se_aplica"}
    d["descricao_cirurgica"]["data_documento"] = "2026-06-15"
    for k, v in (docs or {}).items():
        d[k] = {**d.get(k, {}), **v}
    at = {"id": 1, "nome": "PACIENTE FICTICIA", "chave_sisreg": "123", "aih_planilha": "999", "valor_cobrado": 3442.81,
          "data_autorizacao": "2026-05-25", "data_consulta_pre": "2026-06-05", "data_admissao": "2026-06-15",
          "data_alta": "2026-06-16", "data_consulta_pos_1": "2026-07-03", "risco_cardiologista": 1,
          "status": "conferido", "correcoes": {"lateralidade": lado} if lado else {}}
    at.update(campos)
    cob = cobrados if cobrados is not None else {i.sigtap: i.qtd_prevista for i in PAC.itens}
    return montar_caso(at, PAC, d, cob, [], REF)


def regras(c):
    return aplicar_regras(c, Contexto(V, HOJE, []))


def proposta(c):
    return consolidar(c, decisoes_propostas([a.__dict__ | {"chave": a.chave} for a in regras(c)]))


# ------------------------------------------------------------------ parâmetros (cl. 3.1 e 5.1)
def test_contrato_cadastrado_com_nome_proprio():
    assert "055047-2025" in contratos_disponiveis()
    assert V.contrato["numero"] == "055047/2025" and V.contrato["hospital"] == "HOSPITAL HUEB LTDA"
    assert V.contrato["hospital_curto"] == "HUEB - Vascular" and V.contrato["prefixo_arquivos"] == "HUEB-Vascular"
    assert V.contrato["linha_edital"] == "Edital de Credenciamento nº 04/2025 - Contrato Nº 055047/2025"


def test_pacote_e_valor_do_contrato():
    assert PAC.valor_contratual(REF) == pytest.approx(3442.81) == PAC.valor_total
    assert PAC.qtd_anual == 1162 and PAC.qtd_itens == 7
    anual = round(PAC.valor_total * PAC.qtd_anual, 2)
    assert anual == pytest.approx(4000545.22)
    assert round(anual + round(anual * 0.10, 2), 2) == pytest.approx(V.contrato["valor_total_cl_5_1"]) == 4400599.74


def test_precos_desde_a_assinatura():
    assert {p.inicio for it in PAC.itens for p in it.precos} == {date(2025, 8, 19)}


def test_regras_iguais_as_do_hc_ceilandia():
    """Mesmo edital, mesmo texto: prazos, regras ligadas, cláusulas, documentos e IMR idênticos ao 055052/2025."""
    assert V.prazos == HC.prazos and V.regras == HC.regras and V.imr == HC.imr
    assert [d.id for d in V.documentos.values()] == [d.id for d in HC.documentos.values()]
    assert PAC.variante_unilateral == HC.pacotes[1].variante_unilateral
    assert not any("opme" in d.id or "lacre" in d.id for d in V.documentos.values())


def test_banco_proprio():
    assert banco.caminho_contrato("055047-2025") not in (banco.caminho_contrato("055052-2025"),
                                                         banco.caminho_contrato("055041-2025"))


# ------------------------------------------------------------------ regras que mudam valor
def test_caso_limpo_sem_apontamento():
    assert regras(caso()) == []


def test_doppler_cobrado_sem_laudo_glosa_115_61():
    c = caso(docs={"doppler_esquerda": {"status": "ausente"}})
    assert proposta(c).glosa == pytest.approx(115.61)


def test_doppler_nao_feito_e_nao_cobrado_sem_glosa():
    cob = {i.sigtap: i.qtd_prevista for i in PAC.itens} | {SIG_DOPPLER: 0}
    c = caso(cobrados=cob, valor_cobrado=3211.59,
             docs={"doppler_direita": {"status": "ausente"}, "doppler_esquerda": {"status": "ausente"}})
    assert proposta(c).glosa == 0


def test_unilateral_glosa_2089_40():
    assert proposta(caso(lado="direita")).glosa == pytest.approx(2089.40)


def test_cirurgia_fora_da_competencia_glosa_total():
    c = caso(docs={"descricao_cirurgica": {"data_documento": "2026-05-28"}}, data_admissao="2026-05-28",
             data_alta="2026-05-29", data_consulta_pre="2026-05-20", data_autorizacao="2026-05-10")
    assert [a.regra for a in regras(c) if a.efeito == "glosa_total"] == ["R27"]


def test_imr3_entre_79_e_85_desconta_2():
    sem_doppler = caso(docs={"doppler_direita": {"status": "ausente"}, "doppler_esquerda": {"status": "ausente"}})
    # 4 pacientes sem Doppler + 3 completos: 49 − 8 = 41 de 49 = 83,67% → 2% (Pedro, 24/11/2026)
    r = imr.calcular([sem_doppler] * 4 + [caso()] * 3, 10000.0, 0, V).indicadores[2]
    assert (r.numerador, r.denominador) == (41, 49) and r.desconto == 0.02
    r = imr.calcular([sem_doppler] + [caso()] * 6, 10000.0, 0, V).indicadores[2]   # 47/49 = 95,9%
    assert r.desconto == 0.01
