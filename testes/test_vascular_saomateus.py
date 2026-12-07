"""Contrato 055176/2025 — Hospital São Mateus, Cirurgia Vascular (docs/plano_contrato_vascular_saomateus.md).

Mesmo Edital 04/2025 e mesmo texto do 055050/2025 (Lago Sul) e do 055052/2025 (HC Ceilândia): as regras são as mesmas e
já estão testadas em testes/test_vascular.py. Aqui: o que é próprio deste contrato (cabeçalho, quantidade, valor,
preços, banco), um caso de cada regra que muda valor e o formato da planilha de entrada do São Mateus (dados fictícios;
a entrada real de setembro/2026 só quando FISCALIZACAO_GABARITO_VASCULAR_SAOMATEUS está definida).
"""
import os
from datetime import date
from pathlib import Path

import openpyxl
import pytest

from nucleo import banco, imr
from nucleo.calculo import consolidar, montar_caso
from nucleo.importar import avisos_de_preco, ler_planilha, sigtap_formatado, validar_linhas
from nucleo.parametros import carregar, contratos_disponiveis
from nucleo.regras import Contexto, aplicar_regras
from nucleo.servico import decisoes_propostas

V = carregar("055176-2025")
LS = carregar("055050-2025")
PAC = V.pacotes[1]
HOJE = date(2026, 12, 7)
REF = date(2026, 9, 1)


def caso(docs=None, cobrados=None, lado=None, **campos):
    d = {doc.id: {"status": "presente"} for doc in V.documentos_do_pacote(1)}
    d["declaracao_obito"] = {"status": "nao_se_aplica"}
    d["descricao_cirurgica"]["data_documento"] = "2026-09-15"
    for k, v in (docs or {}).items():
        d[k] = {**d.get(k, {}), **v}
    at = {"id": 1, "nome": "PACIENTE FICTICIA", "chave_sisreg": "123", "aih_planilha": "999", "valor_cobrado": 3442.81,
          "data_autorizacao": "2026-08-20", "data_consulta_pre": "2026-08-31", "data_admissao": "2026-09-15",
          "data_alta": "2026-09-16", "data_consulta_pos_1": "2026-09-21", "risco_cardiologista": 1,
          "status": "conferido", "correcoes": {"lateralidade": lado} if lado else {}}
    at.update(campos)
    cob = cobrados if cobrados is not None else {i.sigtap: i.qtd_prevista for i in PAC.itens}
    return montar_caso(at, PAC, d, cob, [], REF)


def regras(c):
    return aplicar_regras(c, Contexto(V, HOJE, []))


def proposta(c):
    return consolidar(c, decisoes_propostas([a.__dict__ | {"chave": a.chave} for a in regras(c)]))


# ------------------------------------------------------------------ parâmetros (cl. 5.1 e 8.1)
def test_contrato_cadastrado_com_nome_proprio():
    assert "055176-2025" in contratos_disponiveis()
    assert V.contrato["numero"] == "055176/2025" and V.contrato["hospital"] == "HOSPITAL SÃO MATEUS"
    assert V.contrato["hospital_curto"] == "São Mateus - Vascular"
    assert V.contrato["prefixo_arquivos"] == "SaoMateus-Vascular"
    assert V.contrato["especialidade"] == "CIRURGIA VASCULAR"
    assert V.contrato["linha_edital"] == ("Edital de Credenciamento nº 04/2025 - Contrato Nº 055176/2025 - "
                                          "1º Termo Aditivo")


def test_pacote_e_valor_do_contrato():
    assert PAC.valor_contratual(REF) == pytest.approx(3442.81) == PAC.valor_total
    assert PAC.qtd_anual == 500 and PAC.qtd_itens == 7
    anual = round(PAC.valor_total * PAC.qtd_anual, 2)
    assert anual == pytest.approx(1721405.00)
    assert round(anual + round(anual * 0.10, 2), 2) == pytest.approx(V.contrato["valor_total_cl_5_1"]) == 1893545.50


def test_precos_desde_a_ultima_assinatura():
    """Assinado pela contratada em 21/08/2025 e pela SES em 25/08/2025: preços desde a última assinatura."""
    assert {p.inicio for it in PAC.itens for p in it.precos} == {date(2025, 8, 25)}
    assert avisos_de_preco(V, date(2025, 8, 24)) and not avisos_de_preco(V, date(2025, 8, 25))


def test_regras_iguais_as_do_lago_sul():
    assert V.prazos == LS.prazos and V.regras == LS.regras and V.imr == LS.imr
    assert [d.id for d in V.documentos.values()] == [d.id for d in LS.documentos.values()]
    assert {d.id: d.efeito for d in V.documentos.values()} == {d.id: d.efeito for d in LS.documentos.values()}
    assert PAC.variante_unilateral == LS.pacotes[1].variante_unilateral
    assert [(i.sigtap, i.qtd_prevista, i.valor(REF)) for i in PAC.itens] == \
           [(i.sigtap, i.qtd_prevista, i.valor(REF)) for i in LS.pacotes[1].itens]


def test_banco_proprio():
    outros = {banco.caminho_contrato(c) for c in contratos_disponiveis() if c != "055176-2025"}
    assert banco.caminho_contrato("055176-2025") not in outros


# ------------------------------------------------------------------ regras que mudam valor
def test_caso_limpo_sem_apontamento():
    assert regras(caso()) == []


def test_doppler_sem_laudo_glosa_231_22():
    c = caso(docs={"doppler_direita": {"status": "ausente"}, "doppler_esquerda": {"status": "ausente"}})
    assert proposta(c).glosa == pytest.approx(231.22)


def test_pre_anestesica_sem_comprovante_glosa_100():
    assert proposta(caso(docs={"pre_anestesica": {"status": "ausente"}})).glosa == pytest.approx(100.00)


def test_risco_cirurgico_nao_emitido_glosa_130():
    assert proposta(caso(docs={"risco_cirurgico": {"status": "ausente"}})).glosa == pytest.approx(130.00)


def test_unilateral_glosa_2089_40_e_soma_com_a_pre_anestesica():
    assert proposta(caso(lado="direita")).glosa == pytest.approx(2089.40)
    assert proposta(caso(lado="direita", docs={"pre_anestesica": {"status": "ausente"}})).glosa == \
        pytest.approx(2189.40)


def test_documento_ilegivel_glosa_total():
    c = caso(docs={"doc_foto": {"status": "irregular", "motivo": "ilegível"}})
    assert proposta(c).glosa == pytest.approx(3442.81)


def test_tcle_e_apac_so_na_observacao():
    c = caso(docs={"tcle": {"status": "irregular", "motivo": "assinado por terceiro sem parentesco"},
                   "apac_risco": {"status": "ausente"}})
    assert proposta(c).glosa == 0


def test_imr3_entre_85_e_99_desconta_1():
    sem_doppler = caso(docs={"doppler_direita": {"status": "ausente"}, "doppler_esquerda": {"status": "ausente"}})
    r = imr.calcular([sem_doppler] * 2 + [caso()] * 14, 10000.0, 0, V).indicadores[2]
    assert (r.numerador, r.denominador, r.desconto) == (108, 112, 0.01)


# ------------------------------------------------------------------ planilha de entrada no formato do São Mateus
def test_sigtap_com_hifen_sem_pontos():
    assert sigtap_formatado("040602056-6") == "04.06.02.056-6"
    assert V.pacote_por_sigtap(sigtap_formatado("040602056-6")) is PAC
    # os formatos de antes continuam iguais
    assert sigtap_formatado(402010043) == "04.02.01.004-3" and sigtap_formatado("04.06.02.056-6") == "04.06.02.056-6"


def _planilha_fake(arq: Path, pos="21/09/2026"):
    wb = openpyxl.Workbook()
    t1 = wb.active
    t1.title = "Table 1"
    t1.append(["RESUMO FATURAS CIRURGIAS HOSPITAL SÃO MATEUS CONTRATO Nº 055176/2025\nCOMPETÊNCIA :09/2026"])
    t2 = wb.create_sheet("Table 2")
    t2.append(["Nº", "NOTA FISCAL", "NOME DO PACIENTE", "CODIGO SIGTAP", "Nº CHAVE", "AIHS",
               "DATA\nCONSULTA MEDICA PRÉ-CIRURGICA", "DATA DE ADMISSÃO", "DATA DA  ALTA",
               "DATA CONSULTA PÓS OPERATÓRIA", "PROCEDIMENTO", "VALOR TOTAL", None, "OBSERVAÇÃO"])
    t2.merge_cells("L1:M1")
    t2.append([1, None, "PACIENTE FICTICIA UM", "040602056-6", 11111, "532650000001-6", date(2026, 8, 31),
               date(2026, 9, 15), date(2026, 9, 16), pos, "VARIZES BILATERAL", "R$", 3442.81, None])
    t2.append([None] * 11 + ["R$ 3.442,81", None, None])
    wb.save(arq)
    return arq


def test_planilha_do_sao_mateus(tmp_path):
    l = ler_planilha(str(_planilha_fake(tmp_path / "entrada.xlsx")))
    assert (l.cabecalho.contrato, l.cabecalho.rotulo) == ("055176/2025", "09/2026")
    li = l.linhas[0]
    assert (li["sigtap"], li["chave_sisreg"], li["aih"], li["valor"]) == (
        "04.06.02.056-6", "11111", "532650000001-6", 3442.81)
    assert (li["data_consulta_pre"], li["data_admissao"], li["data_consulta_pos_1"]) == (
        date(2026, 8, 31), date(2026, 9, 15), date(2026, 9, 21))
    assert l.total_declarado == pytest.approx(3442.81)
    assert validar_linhas(l.linhas, V, hoje=HOJE, data_ref=REF) == [[]]


def test_nao_compareceu_na_consulta_pos_so_avisa(tmp_path):
    l = ler_planilha(str(_planilha_fake(tmp_path / "entrada.xlsx", pos="NÃO COMPARECEU")))
    assert validar_linhas(l.linhas, V, hoje=HOJE, data_ref=REF) == [[
        ("alerta", "Data de consulta pós com texto no lugar da data: 'NÃO COMPARECEU' (será gravada vazia; "
                   "confira no prontuário)")]]


def test_entrada_real_de_setembro_so_leitura():
    """A planilha real de setembro/2026 (14 pacientes) importa sem erro; o único aviso é o "NÃO COMPARECEU"."""
    v = os.environ.get("FISCALIZACAO_GABARITO_VASCULAR_SAOMATEUS")
    if not v:
        pytest.skip("FISCALIZACAO_GABARITO_VASCULAR_SAOMATEUS não definida (entrada de setembro do São Mateus Vascular)")
    l = ler_planilha(str(Path(v) / "setembro-2026" / "entrada_09-2026.xlsx"))
    assert (l.cabecalho.contrato, l.cabecalho.rotulo) == ("055176/2025", "09/2026") and not l.avisos
    assert len(l.linhas) == 14 and l.total_declarado == pytest.approx(48199.34)
    assert {li["sigtap"] for li in l.linhas} == {"04.06.02.056-6"}
    probs = validar_linhas(l.linhas, V, hoje=HOJE, data_ref=REF)
    msgs = [m for pr in probs for n, m in pr]
    assert not [m for pr in probs for n, m in pr if n == "erro"]
    assert msgs == ["Data de consulta pós com texto no lugar da data: 'NÃO COMPARECEU' (será gravada vazia; "
                    "confira no prontuário)"]
