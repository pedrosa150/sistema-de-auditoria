"""Contrato 055363/2025 — Hospital São Mateus, Cirurgia de Cabeça e Pescoço
(docs/plano_contrato_cabeca_pescoco_saomateus.md).

Mesmo Edital 06/2025 e mesmo texto do Lago Sul (054990/2025, testes/test_cabeca_pescoco_lagosul.py): aqui o que é
próprio deste contrato (2 pacotes, anatomopatológico a R$ 40,78, valores, banco), o TSH/T4 cobrado junto com o pacote,
a regra R29 e o formato da planilha de entrada do São Mateus (dados fictícios).
"""
from datetime import date

import openpyxl
import pytest

from nucleo import banco
from nucleo.calculo import consolidar, montar_caso
from nucleo.importar import (datas_da_consulta_pos, excedente_extra, gravar, ler_competencia_no_texto, ler_planilha,
                             sigtap_formatado)
from nucleo.parametros import carregar, contratos_disponiveis
from nucleo.regras import Contexto, aplicar_regras
from nucleo.servico import decisoes_propostas

S = carregar("055363-2025")
L = carregar("054990-2025")
TOTAL, PARCIAL = S.pacotes[1], S.pacotes[2]
HOJE = date(2026, 11, 26)
REF = date(2026, 8, 1)
CONSULTA = "03.01.01.007-2"
OBS_TSH = ("4.7.1.5. Pacientes com suspeita de Hipertireoidismo deverão realizar os exames TSH e T4 livre, os quais "
           "deverão ser pagos pela tabela SIGTAP, diante do exposto solicito o pagamento conforme edital de contrato.")


def caso(pac=TOTAL, docs=None, extras=None, **campos):
    d = {doc.id: {"status": "presente"} for doc in S.documentos_do_pacote(pac.id)}
    d["declaracao_obito"] = {"status": "nao_se_aplica"}
    for k, v in {"anamnese_pre": "2026-08-03", "descricao_cirurgica": "2026-08-15", "consulta_pos_1": "2026-08-24",
                 "anatomopatologico": "2026-09-01", "consulta_pos_2": "2026-09-14"}.items():
        d[k]["data_documento"] = v
    for k, v in (docs or {}).items():
        d[k] = {**d.get(k, {}), **v}
    at = {"id": 1, "nome": "PACIENTE FICTICIA", "chave_sisreg": "123", "aih_planilha": "999",
          "valor_cobrado": pac.valor_total, "data_autorizacao": "2026-07-25", "data_consulta_pre": "2026-08-03",
          "data_admissao": "2026-08-15", "data_alta": "2026-08-16", "data_consulta_pos_1": "2026-08-24",
          "risco_cardiologista": 1, "status": "conferido", "correcoes": {}}
    at.update(campos)
    return montar_caso(at, pac, d, {i.sigtap: i.qtd_prevista for i in pac.itens}, extras or [], REF)


def regras(c):
    return aplicar_regras(c, Contexto(S, HOJE, []))


def proposta(c):
    return consolidar(c, decisoes_propostas([a.__dict__ | {"chave": a.chave} for a in regras(c)]))


# ------------------------------------------------------------------ parâmetros (cl. 3.1, 4.7.1 e 5.1)
def test_contrato_cadastrado_com_nome_proprio():
    assert "055363-2025" in contratos_disponiveis()
    assert S.contrato["numero"] == "055363/2025" and S.contrato["hospital"] == "HOSPITAL SÃO MATEUS"
    assert S.contrato["hospital_curto"] == "São Mateus - Cabeça e Pescoço"
    assert S.contrato["prefixo_arquivos"] == "SaoMateus-CabecaPescoco"


def test_dois_pacotes_com_os_valores_do_contrato():
    """cl. 5.1: total 400 + 130 + 6.800 + 40,78 = 7.370,78; parcial 400 + 130 + 4.751,69 + 40,78 = 5.322,47."""
    for pac, valor, anual in ((TOTAL, 7370.78, 245), (PARCIAL, 5322.47, 110)):
        assert round(sum(i.qtd_prevista * i.valor(REF) for i in pac.itens), 2) == pac.valor_total == valor
        assert pac.qtd_anual == anual and pac.qtd_itens == 7
    assert (TOTAL.sigtap_principal, PARCIAL.sigtap_principal) == ("04.02.01.004-3", "04.02.01.003-5")
    assert {p.inicio for pac in (TOTAL, PARCIAL) for it in pac.itens for p in it.precos} == {date(2025, 9, 22)}


def test_valor_total_com_a_contingencia_do_contrato():
    """R$ 2.449.859,97 = 1.805.841,10 + 585.471,70 + 58.547,17; a contingência é 10% só do parcial (o texto diz "sobre o
    valor total"). O sistema guarda o total como está no contrato."""
    total, parcial = round(TOTAL.valor_total * 245, 2), round(PARCIAL.valor_total * 110, 2)
    assert (total, parcial) == (1805841.10, 585471.70)
    assert round(total + parcial + round(parcial * 0.10, 2), 2) == S.contrato["valor_total_cl_5_1"] == 2449859.97


def test_mesmas_regras_do_lago_sul_cabeca_pescoco():
    assert S.prazos == L.prazos and S.imr == L.imr
    assert S.regras["desligadas"] == L.regras["desligadas"] and S.regras["tipos_extras"] == L.regras["tipos_extras"]
    assert [d.id for d in S.documentos.values()] == [d.id for d in L.documentos.values()]
    assert TOTAL.consulta_apos_resultado == PARCIAL.consulta_apos_resultado == L.pacotes[1].consulta_apos_resultado


def test_banco_proprio():
    outros = {banco.caminho_contrato(c) for c in ("054990-2025", "055041-2025", "055047-2025", "055050-2025",
                                                  "055052-2025", "055157-2025", "058167-2026")}
    assert banco.caminho_contrato("055363-2025") not in outros


# ------------------------------------------------------------------ casos dos auditores (Julho e Agosto/26)
def test_caso_limpo_sem_apontamento():
    assert regras(caso()) == regras(caso(PARCIAL)) == []


def test_parcial_glosa_a_segunda_pos_ausente():
    """Julho/26 J.R.S. (parcial): 2ª consulta pós não encaminhada = R$ 100,00."""
    assert proposta(caso(PARCIAL, docs={"consulta_pos_2": {"status": "ausente"}})).glosa == pytest.approx(100.00)


def test_pre_anestesica_ausente_glosa_100():
    """Julho/26 J.D.B.D.C.: consulta pré-anestésica não encaminhada (glosa R$ 100,00)."""
    assert proposta(caso(docs={"pre_anestesica": {"status": "ausente"}})).glosa == pytest.approx(100.00)


def test_tsh_t4_com_laudo_paga_sem_laudo_glosa():
    """Agosto/26: com laudo, paga os R$ 20,56 (S.D.J.S.); sem laudo, glosa (I.F.D.S.B.)."""
    com = [{"id": 1, "tipo": "exame", "qtd": 1, "valor_cobrado": 20.56, "tem_justificativa": 1}]
    sem = [{"id": 1, "tipo": "exame", "qtd": 1, "valor_cobrado": 20.56, "tem_justificativa": 0}]
    r = proposta(caso(extras=com))
    assert (r.total_cobrado, r.glosa) == (pytest.approx(7391.34), 0)
    assert proposta(caso(extras=sem)).glosa == pytest.approx(20.56)


def test_sem_documento_de_identificacao_glosa_total_com_o_extra():
    """Agosto/26 J.C.R.: documento de identificação não enviado = glosa total (R$ 7.391,34, com o TSH/T4)."""
    extra = [{"id": 1, "tipo": "exame", "qtd": 1, "valor_cobrado": 20.56, "tem_justificativa": 1}]
    r = proposta(caso(extras=extra, docs={"doc_foto": {"status": "ausente"}}))
    assert r.glosa_total and r.glosa == pytest.approx(7391.34)


def test_r29_consulta_pre_antes_da_autorizacao_so_alerta():
    """Agosto/26 D.G.D.S.: consulta pré 26/01/2026, autorização 16/07/2026 → alerta (o auditor decide glosar)."""
    c = caso(PARCIAL, data_autorizacao="2026-07-16", data_consulta_pre="2026-01-26",
             docs={"anamnese_pre": {"data_documento": "2026-01-26"}})
    r29 = [a for a in regras(c) if a.regra == "R29"]
    assert [(a.efeito, a.clausula) for a in r29] == [("alerta", "cl. 4.6.1; 4.9.1; Ap. I 5")]
    assert "26/01/2026" in r29[0].mensagem and "16/07/2026" in r29[0].mensagem
    assert proposta(c).glosa == 0                                     # alerta aceito pela proposta: sem glosa
    assert not [a for a in regras(caso()) if a.regra == "R29"]      # pré depois da autorização: nada


def test_r29_vale_em_todos_os_contratos():
    """Pedro, 26/11/2026: em todos os contratos, só alerta; sem cláusula própria, a da regulação (R01)."""
    for cod in ("055041-2025", "055047-2025", "055050-2025", "055052-2025", "058167-2026", "054990-2025"):
        assert carregar(cod).regra_ligada("R29"), cod


# ------------------------------------------------------------------ planilha de entrada no formato do São Mateus
def test_leitores_do_formato_do_sao_mateus():
    assert ler_competencia_no_texto("RESUMO FATURAS CONTRATO Nº 055363/2025\nCOMPETÊNCIA :08/2026") == (8, 2026)
    assert ler_competencia_no_texto("CONTRATO Nº 055363/2025") is None
    assert sigtap_formatado(402010043) == "04.02.01.004-3" and sigtap_formatado("0402010035") == "04.02.01.003-5"
    assert sigtap_formatado("04.06.02.056-6") == "04.06.02.056-6" and sigtap_formatado("123") == "123"
    assert datas_da_consulta_pos("24/08;14/09/2026") == (date(2026, 8, 24), date(2026, 9, 14))
    assert datas_da_consulta_pos("31/08;14/09/26") == (date(2026, 8, 31), date(2026, 9, 14))
    assert datas_da_consulta_pos("24/08/2026") is None


def test_excedente_so_vira_extra_quando_a_observacao_cita_o_exame():
    linha = {"valor": 7391.34, "observacao": OBS_TSH, "procedimento": "TIREOIDECTOMIA TOTAL"}
    assert excedente_extra(linha, TOTAL, REF) == pytest.approx(20.56)
    assert excedente_extra(linha | {"observacao": "Cobrança do pacote"}, TOTAL, REF) is None   # sobra fica na R08
    assert excedente_extra(linha | {"valor": 7370.78}, TOTAL, REF) is None
    assert excedente_extra(linha, L.pacotes[1], REF) is None                # Lago Sul: opção desligada


def _planilha_sao_mateus(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Table 1"
    ws.append(["RESUMO FATURAS CIRURGIAS HOSPITAL SÃO MATEUS CONTRATO Nº 055363/2025\nCOMPETÊNCIA :08/2026"])
    ws2 = wb.create_sheet("Table 2")
    ws2.append(["Nº", "NOTA FISCAL", "NOME DO PACIENTE", "CODIGO SIGTAP", "Nº CHAVE", "AIHS",
                "DATA CONSULTA MEDICA PRÉ-\nCIRURGICA", "DATA DE ADMISSÃO", "DATA DA  ALTA",
                "DATA CONSULTA PÓS OPERATÓRIA", "PROCEDIMENTO", "VALOR SIGTAP", "VALOR TOTAL", "OBSERVAÇÃO"])
    ws2.append([1, None, "PACIENTE FICTICIA UM", 402010043, 11111, "532650000001-1", date(2026, 8, 3),
                date(2026, 8, 15), date(2026, 8, 16), "24/08;14/09/2026", "TIREOIDECTOMIA TOTAL", "R$ 451,37",
                "R$ 7.391,34", OBS_TSH])
    ws2.append([2, None, "PACIENTE FICTICIA DOIS", 402010035, 22222, "532650000002-2", date(2026, 8, 3),
                date(2026, 8, 15), date(2026, 8, 16), date(2026, 8, 24), "TIREOIDECTOMIA PARCIAL", "R$ 425,63",
                "R$ 5.322,47", None])
    ws2.append([None] * 11 + ["R$ 877,00", "R$ 12.713,81"])
    arq = tmp_path / "entrada.xlsx"
    wb.save(arq)
    return arq


def test_planilha_do_sao_mateus(tmp_path):
    l = ler_planilha(str(_planilha_sao_mateus(tmp_path)))
    assert (l.cabecalho.contrato, l.cabecalho.rotulo) == ("055363/2025", "08/2026") and not l.avisos
    assert [(x["sigtap"], x["valor"]) for x in l.linhas] == [("04.02.01.004-3", 7391.34), ("04.02.01.003-5", 5322.47)]
    assert (l.linhas[0]["data_consulta_pos_1"], l.linhas[0]["data_consulta_pos_2_planilha"]) == (
        date(2026, 8, 24), date(2026, 9, 14))
    assert l.total_declarado == pytest.approx(12713.81)          # "VALOR TOTAL", nunca o "VALOR SIGTAP"


def test_gravar_separa_o_tsh_t4_e_mantem_o_total(tmp_path):
    l = ler_planilha(str(_planilha_sao_mateus(tmp_path)))
    conn = banco.conectar(tmp_path / "x.db", "055363-2025")
    banco.sincronizar_parametros(conn, S)
    gravar(conn, l.cabecalho, l.linhas, S, "x.xlsx", l.total_declarado, None, None, 0)
    ats = {r["nome"]: r for r in conn.execute("SELECT * FROM atendimento")}
    um, dois = ats["PACIENTE FICTICIA UM"], ats["PACIENTE FICTICIA DOIS"]
    assert (um["valor_cobrado"], dois["valor_cobrado"]) == (7370.78, 5322.47)
    extras = [tuple(r) for r in conn.execute("SELECT atendimento_id, tipo, valor_cobrado, tem_justificativa FROM item_extra")]
    assert extras == [(um["id"], "exame", 20.56, 0)]
    cob = {r["sigtap"]: r["qtd_cobrada"] for r in conn.execute("SELECT * FROM item_cobrado WHERE atendimento_id=?",
                                                               (um["id"],))}
    assert cob[CONSULTA] == 4 and sum(cob.values()) == 7     # pacote cheio


def test_r30_tsh_t4_acima_de_20_56_glosa_a_diferenca_mesmo_com_laudo():
    """Revisão v6, N.1: TSH/T4 de R$ 500,00 com o laudo → glosa de R$ 479,44 (previsto 1 × R$ 20,56, cl. 4.7.1.5)."""
    from nucleo.calculo import separar_excedente
    c = caso(extras=[{"id": 1, "tipo": "exame", "qtd": 1, "valor_cobrado": 500.00, "tem_justificativa": 1}])
    r30 = [a for a in regras(c) if a.regra == "R30"]
    assert [(a.valor_em_risco, a.clausula) for a in r30] == [(479.44, "cl. 4.7.1.5")]
    assert proposta(c).glosa == pytest.approx(479.44)
    assert separar_excedente(500.00, TOTAL.excedente_como_extra) == (20.56, 1)
