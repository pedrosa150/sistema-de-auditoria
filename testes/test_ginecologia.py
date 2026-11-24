"""Contrato 058167/2026 — HUEB, Cirurgia Ginecológica (docs/plano_contrato_ginecologia.md).

Cada regra que muda neste contrato tem um caso que dispara e um que não dispara. Números da cl. 5.1 e respostas do
Pedro (24/11/2026). Dados fictícios.
"""
from datetime import date

import openpyxl
import pytest

from nucleo import banco, imr, observacao
from nucleo.calculo import consolidar, montar_caso
from nucleo.calendario import dias_uteis, feriados, pascoa
from nucleo.importar import ler_planilha, validar_linhas
from nucleo.parametros import carregar, contratos_disponiveis
from nucleo.regras import Contexto, aplicar_regras
from nucleo.servico import decisoes_propostas

G = carregar("058167-2026")
HOJE = date(2026, 12, 1)
REF = date(2026, 10, 1)
SIG_CONSULTA, SIG_OCI, SIG_USG, SIG_AP = "03.01.01.007-2", "09.02.01.001-8", "02.05.02.018-6", "02.03.02.003-0"

# Caso limpo (competência 10/2026): autorização 21/09, consulta pré 01/10, risco 05/10, cirurgia 15/10 (7 dias
# úteis após o risco: 12/10 é feriado), AP 25/10, 1ª pós 26/10 (7 dias úteis), 2ª pós 10/11 (26 dias, depois do AP).
DATAS = {"anamnese_pre": "2026-10-01", "pre_anestesica": "2026-10-02", "risco_cirurgico": "2026-10-05",
         "usg_transvaginal": "2026-10-02", "descricao_cirurgica": "2026-10-15", "anatomopatologico": "2026-10-25",
         "consulta_pos_1": "2026-10-26", "consulta_pos_2": "2026-11-10"}


def caso(pid=1, docs=None, cobrados=None, extras=None, valor=None, **campos):
    pac = G.pacotes[pid]
    d = {doc.id: {"status": "presente"} for doc in G.documentos_do_pacote(pid)}
    for doc, data in DATAS.items():
        d[doc]["data_documento"] = data
    d["declaracao_obito"] = {"status": "nao_se_aplica"}
    for k, v in (docs or {}).items():
        d[k] = {**d.get(k, {}), **v}
    at = {"id": 1, "nome": "PACIENTE FICTICIA", "chave_sisreg": "123", "aih_planilha": "999",
          "valor_cobrado": pac.valor_total if valor is None else valor, "data_autorizacao": "2026-09-21",
          "data_consulta_pre": "2026-10-01", "data_admissao": "2026-10-15", "data_alta": "2026-10-16",
          "data_resultado_ap": "2026-10-25", "data_consulta_pos_1": "2026-10-26", "data_consulta_pos_2": "2026-11-10",
          "data_nascimento": "1975-03-10", "risco_cardiologista": 1, "status": "conferido", "correcoes": {}}
    at.update(campos)
    for campo, doc in (("data_consulta_pos_1", "consulta_pos_1"), ("data_consulta_pos_2", "consulta_pos_2"),
                       ("data_resultado_ap", "anatomopatologico"), ("data_consulta_pre", "anamnese_pre")):
        if campo in campos and d.get(doc, {}).get("status") == "presente":
            d[doc]["data_documento"] = campos[campo]
    cob = cobrados if cobrados is not None else {i.sigtap: i.qtd_prevista for i in pac.itens}
    return montar_caso(at, pac, d, cob, extras or [], REF)


def regras(c):
    return aplicar_regras(c, Contexto(G, HOJE, []))


def proposta(c):
    aps = regras(c)
    return consolidar(c, decisoes_propostas([a.__dict__ | {"chave": a.chave} for a in aps]))


def de(aps, regra):
    return [a for a in aps if a.regra == regra]


# ------------------------------------------------------------------ parâmetros (cl. 5.1)
def test_contrato_cadastrado_com_nome_proprio():
    assert "058167-2026" in contratos_disponiveis()
    assert G.contrato["numero"] == "058167/2026"
    assert G.contrato["hospital_curto"] == "HUEB - Ginecologia"
    assert G.contrato["prefixo_arquivos"] == "HUEB-Ginecologia"


@pytest.mark.parametrize("pid, principal, valor, total, anual", [
    (1, "04.09.06.013-5", 5526.71, 6181.26, 5074814.46),
    (2, "04.09.06.010-0", 5581.67, 6236.22, 991558.98),     # vaginal: código da cl. 4.5.6, valor da cl. 5.1
    (3, "04.09.06.012-7", 6354.00, 7008.55, 56068.40),
    (4, "04.09.06.015-1", 8413.78, 9068.33, 571304.79),
])
def test_pacotes_da_clausula_5_1(pid, principal, valor, total, anual):
    pac = G.pacotes[pid]
    assert pac.sigtap_principal == principal and pac.item(principal).valor(REF) == valor
    assert pac.valor_contratual(REF) == pytest.approx(total) == pac.valor_total
    assert round(pac.valor_total * pac.qtd_anual, 2) == pytest.approx(anual)
    assert pac.qtd_itens == 8                    # OCI + 4 consultas + cirurgia + USG + AP
    assert pac.item(SIG_CONSULTA).documentos == ("anamnese_pre", "pre_anestesica", "consulta_pos_1", "consulta_pos_2")


def test_valor_total_do_contrato():
    soma = round(sum(p.valor_total * p.qtd_anual for p in G.pacotes.values()), 2)
    assert soma == pytest.approx(6693746.63)
    assert round(soma + round(soma * 0.10, 2), 2) == pytest.approx(G.contrato["valor_total_cl_5_1"])


def test_checklist_do_hueb_sem_opme_e_com_fechamento_da_chave():
    ids = [d.id for d in G.documentos_do_pacote(1)]
    assert not any("opme" in i or "lacre" in i for i in ids)
    assert {"fechamento_chave", "usg_transvaginal", "consulta_pos_2", "aih", "doc_foto", "tcle"} <= set(ids)
    assert G.documentos["fechamento_chave"].efeito == "observacao"     # sobrestado cancelado (Pedro, 24/11/2026)


def test_banco_proprio():
    assert banco.caminho_contrato("058167-2026") != banco.caminho_contrato("055041-2025")


# ------------------------------------------------------------------ dias úteis (todos os feriados)
def test_feriados_nacionais_do_df_e_moveis():
    assert pascoa(2026) == date(2026, 4, 5)
    f = feriados(2026)
    for d in ("2026-04-03", "2026-10-12", "2026-11-02", "2026-11-20", "2026-11-30", "2026-02-16", "2026-06-04"):
        assert date.fromisoformat(d) in f, d
    assert date(2026, 11, 24) not in f


def test_dias_uteis():
    # 13/11 (sex) → 04/12 (sex): sem 20/11 e 30/11 → 13 dias úteis
    assert dias_uteis(date(2026, 11, 13), date(2026, 12, 4)) == 13
    assert dias_uteis(date(2026, 10, 9), date(2026, 10, 13)) == 1      # sáb, dom e 12/10 não contam
    assert dias_uteis(date(2026, 10, 13), date(2026, 10, 9)) == -1
    assert dias_uteis(None, date(2026, 10, 9)) is None


# ------------------------------------------------------------------ caso limpo
@pytest.mark.parametrize("pid", [1, 2, 3, 4])
def test_caso_limpo_nao_gera_apontamento(pid):
    assert regras(caso(pid)) == []
    assert proposta(caso(pid)).glosa == 0


# ------------------------------------------------------------------ R15: cirurgia até 15 dias úteis após o risco
def test_r15_cirurgia_16_dias_uteis_apos_o_risco_alerta():
    c = caso(docs={"risco_cirurgico": {"data_documento": "2026-09-22"}}, data_autorizacao="2026-09-01",
             data_consulta_pre="2026-09-10")
    r15 = de(regras(c), "R15")
    assert len(r15) == 1 and r15[0].efeito == "alerta" and r15[0].detalhe == "cir"
    assert "16 dias úteis" in r15[0].mensagem and "risco cirúrgico" in r15[0].mensagem


def test_r15_cirurgia_15_dias_uteis_nao_alerta_feriado_nao_conta():
    c = caso(docs={"risco_cirurgico": {"data_documento": "2026-09-23"}}, data_autorizacao="2026-09-01",
             data_consulta_pre="2026-09-10")
    assert de(regras(c), "R15") == []          # 12/10 é feriado: são 15 dias úteis, não 16


def test_r15_conta_do_risco_e_nao_da_consulta_pre():
    # consulta pré 60 dias antes da cirurgia, risco 7 dias úteis antes: nada (no HUEB seria alerta de 30 dias)
    c = caso(data_autorizacao="2026-08-10", data_consulta_pre="2026-08-16",
             docs={"anamnese_pre": {"data_documento": "2026-08-16"}})
    assert [a for a in de(regras(c), "R15") if a.detalhe == "cir"] == []


def test_r15_primeira_consulta_15_dias_corridos():
    assert [a.detalhe for a in de(regras(caso(data_autorizacao="2026-09-15")), "R15")] == ["enc"]   # 16 dias
    assert de(regras(caso(data_autorizacao="2026-09-16")), "R15") == []                          # 15 dias


# ------------------------------------------------------------------ R13: 1ª pós 15 dias úteis, 2ª pós 40 dias
def test_r13_primeira_pos_em_dias_uteis():
    assert de(regras(caso(data_consulta_pos_1="2026-11-06")), "R13") == []          # 15 dias úteis (02/11 feriado)
    r13 = de(regras(caso(data_consulta_pos_1="2026-11-09")), "R13")                 # 16 dias úteis
    assert len(r13) == 1 and r13[0].detalhe == "consulta_pos_1" and r13[0].efeito == "alerta"
    assert "16 dias úteis" in r13[0].mensagem


def test_r13_segunda_pos_em_40_dias():
    assert de(regras(caso(data_consulta_pos_2="2026-11-24")), "R13") == []          # 40 dias
    r13 = de(regras(caso(data_consulta_pos_2="2026-11-25")), "R13")                 # 41 dias
    assert len(r13) == 1 and r13[0].detalhe == "consulta_pos_2" and "41 dias" in r13[0].mensagem


def test_r13_frases_da_observacao():
    c = caso(data_consulta_pos_1="2026-11-09", data_consulta_pos_2="2026-11-25")
    txt = observacao.gerar(c, regras(c), {}, G)
    assert "1ª consulta pós-operatória realizada 16 dias úteis após a cirurgia" in txt
    assert "2ª consulta pós-operatória realizada 41 dias após a cirurgia" in txt


def test_r15_frase_da_observacao():
    c = caso(docs={"risco_cirurgico": {"data_documento": "2026-09-22"}}, data_autorizacao="2026-09-01",
             data_consulta_pre="2026-09-10")
    txt = observacao.gerar(c, regras(c), {}, G)
    assert "Cirurgia realizada 16 dias úteis após a liberação do risco cirúrgico" in txt


# ------------------------------------------------------------------ R12: 2ª pós antes do AP (como no HUEB)
def test_r12_segunda_pos_antes_do_ap_glosa_a_consulta():
    c = caso(data_consulta_pos_2="2026-10-20")       # AP em 25/10
    r12 = de(regras(c), "R12")
    assert len(r12) == 1 and r12[0].efeito == "glosa_item" and r12[0].valor_em_risco == 100.0
    assert proposta(c).glosa == pytest.approx(100.0)


def test_r12_consulta_nao_cobrada_so_observacao():
    pac = G.pacotes[1]
    cob = {i.sigtap: i.qtd_prevista for i in pac.itens} | {SIG_CONSULTA: 3}
    c = caso(cobrados=cob, valor=pac.valor_total - 100, data_consulta_pos_2="2026-10-20")
    c.docs_cobrados[SIG_CONSULTA] = ["anamnese_pre", "pre_anestesica", "consulta_pos_1"]
    r12 = de(regras(c), "R12")
    assert len(r12) == 1 and r12[0].efeito == "observacao"


# ------------------------------------------------------------------ IMR 3: consultas pós realizadas
def test_imr3_conta_so_consultas_pos_e_tira_as_justificadas():
    casos = [caso(),                                                                   # 2 de 2
             caso(docs={"consulta_pos_2": {"status": "ausente"}}),                     # 1 de 2
             caso(docs={"consulta_pos_2": {"status": "nao_se_aplica",                 # 1 de 1 (justificada)
                                           "observacao": "não compareceu"}})]
    r = imr.calcular(casos, 10000.0, 0, G)
    i3 = r.indicadores[2]
    assert (i3.numerador, i3.denominador, i3.resultado) == (4, 5, 80.0)
    assert i3.desconto == 0.01                       # acima de 79% e abaixo de 100%
    assert "consultas pós realizadas" in i3.memoria


def test_imr3_79_por_cento_ou_menos_desconta_2():
    casos = [caso(docs={"consulta_pos_1": {"status": "ausente"}, "consulta_pos_2": {"status": "ausente"}})] + \
        [caso() for _ in range(3)]                   # 6 de 8 = 75%
    assert imr.calcular(casos, 10000.0, 0, G).indicadores[2].desconto == 0.02


def test_imr3_100_por_cento_sem_desconto_mesmo_sem_usg():
    c = caso(docs={"usg_transvaginal": {"status": "ausente"}})
    assert imr.calcular([c], 10000.0, 0, G).indicadores[2].desconto == 0.0


def test_consulta_justificada_mas_cobrada_e_glosada():
    c = caso(docs={"consulta_pos_2": {"status": "nao_se_aplica"}})
    r05 = de(regras(c), "R05")
    assert len(r05) == 1 and r05[0].valor_em_risco == 100.0


# ------------------------------------------------------------------ USG "se necessário"
def test_usg_nao_feita_e_nao_cobrada_nada():
    pac = G.pacotes[1]
    cob = {i.sigtap: i.qtd_prevista for i in pac.itens if i.sigtap != SIG_USG}
    c = caso(cobrados=cob, valor=round(pac.valor_total - 83.77, 2), docs={"usg_transvaginal": {"status": "ausente"}})
    assert de(regras(c), "R05") == [] and proposta(c).glosa == 0


def test_usg_cobrada_sem_laudo_glosa_83_77():
    c = caso(docs={"usg_transvaginal": {"status": "ausente"}})
    assert proposta(c).glosa == pytest.approx(83.77)


# ------------------------------------------------------------------ extras e documentos gerais
def test_diaria_alem_de_48h_sem_relatorio_glosa():
    sem = caso(extras=[{"id": 7, "tipo": "diaria", "qtd": 1, "valor_cobrado": 300.0, "tem_justificativa": 0}])
    com = caso(extras=[{"id": 7, "tipo": "diaria", "qtd": 1, "valor_cobrado": 300.0, "tem_justificativa": 1}])
    assert [a.mensagem for a in de(regras(sem), "R18")] == ["Diária além de 48h cobrado sem justificativa."]
    assert de(regras(com), "R18") == []


def test_fechamento_da_chave_ausente_e_observacao():
    c = caso(docs={"fechamento_chave": {"status": "ausente"}})
    r21 = de(regras(c), "R21")
    assert [(a.efeito, a.detalhe) for a in r21] == [("observacao", "fechamento_chave")]
    assert proposta(c).glosa == 0
    assert "- Comprovante de fechamento da chave no SISREG: não recebido." in observacao.gerar(c, regras(c), {}, G)


def test_autorizacao_vencida_continua_alerta():
    assert [a.efeito for a in de(regras(caso(data_autorizacao="2026-07-01", data_consulta_pre="2026-07-10",
                                              docs={"anamnese_pre": {"data_documento": "2026-07-10"}})),
                                 "R02")] == ["alerta"]


def test_menor_de_idade_glosa_total():
    assert [a.efeito for a in de(regras(caso(data_nascimento="2010-01-01")), "R03")] == ["glosa_total"]


def test_observacao_lista_a_usg_e_as_duas_consultas_pos():
    txt = observacao.gerar(caso(), [], {}, G)
    assert "as 2 consultas pós-cirúrgicas" in txt and "a ultrassonografia transvaginal" in txt


# ------------------------------------------------------------------ importação (mesmo formato do HUEB)
def test_planilha_de_entrada_e_aviso_do_codigo_da_vaginal(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["HOSPITAL HUEB LTDA (HOSPITAL JARDIM BOTÂNICO)"])
    ws.append(["CIRURGIA GINECOLÓGICA CONTRATO Nº 058167/2026 - OUTUBRO 2026"])
    ws.append(["Nº", "NOME DO PACIENTE", "CÓDIGO SIGTAP", "Nº da Chave SISREG", "Nº da AIH",
               "Data Consulta Médica pré-cirúrgica", "Data de Admissão", "Data da Alta",
               "Data da Consulta Pós Operatória", "Procedimento", "Valor do Procedimento"])
    ws.append([1, "PACIENTE FICTICIA UM", "04.09.06.013-5", 111, "530000000001-1", "01/10/2026", "15/10/2026",
               "16/10/2026", "26/10/2026", "HISTERECTOMIA ABDOMINAL TOTAL", "6.181,26"])
    ws.append([2, "PACIENTE FICTICIA DOIS", "04.09.06.010-0", 222, "530000000002-2", "01/10/2026", "15/10/2026",
               "16/10/2026", "26/10/2026", "HISTERECTOMIA POR VIA VAGINAL", "6.236,22"])
    # código da abdominal com procedimento vaginal (o erro da tabela da cl. 5.1)
    ws.append([3, "PACIENTE FICTICIA TRES", "04.09.06.013-5", 333, "530000000003-3", "01/10/2026", "15/10/2026",
               "16/10/2026", "26/10/2026", "HISTERECTOMIA POR VIA VAGINAL", "6.236,22"])
    ws.append([None, None, None, None, None, None, None, None, None, "TOTAL GERAL:", "R$ 18.653,70"])
    arq = tmp_path / "entrada.xlsx"
    wb.save(arq)
    lido = ler_planilha(str(arq))
    assert (lido.cabecalho.contrato, lido.cabecalho.rotulo) == ("058167/2026", "10/2026")
    assert [G.pacote_por_sigtap(l["sigtap"]).id for l in lido.linhas] == [1, 2, 1]
    probs = validar_linhas(lido.linhas, G, hoje=HOJE, data_ref=REF)
    assert not any("corresponde" in m for _, m in probs[0] + probs[1])
    assert any("corresponde" in m for _, m in probs[2])     # aviso: procedimento vaginal com código da abdominal
    assert any("R08" in m for _, m in probs[2])             # e valor diferente do pacote abdominal
