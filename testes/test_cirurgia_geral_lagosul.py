"""Contrato 055569/2026 — Hospital Lago Sul (Daher), Cirurgia Geral (docs/plano_contrato_cirurgia_geral_lagosul.md).

Mesmo edital (08/2025) e mesmo pacote da colecistectomia do São Mateus - Cirurgia Geral (055157/2025), com a planilha do
Daher: sem OBSERVAÇÃO, itens cobrados no PROCEDIMENTO ("COLECISTECTOMIA COM VIDEO / 3 Consultas / OCI / Exame Anatomo
Patologico", R$ 7.823,90). Dados fictícios.
"""
from datetime import date

import openpyxl
import pytest

from nucleo import banco, observacao
from nucleo.calculo import consolidar, montar_caso
from nucleo.importar import gravar, inferir_cobrados, itens_declarados, itens_declarados_texto, ler_planilha
from nucleo.parametros import carregar, contratos_disponiveis
from nucleo.regras import Contexto, aplicar_regras
from nucleo.servico import decisoes_propostas

C = carregar("055569-2026")
SM = carregar("055157-2025")
PAC = C.pacotes[1]
HOJE = date(2026, 11, 27)
REF = date(2026, 8, 1)
CONSULTA, OCI, COLE, AP = "03.01.01.007-2", "09.02.01.001-8", "04.07.03.003-4", "02.03.02.003-0"
PROCEDIMENTO = "COLECISTECTOMIA COM VIDEO / 3 Consultas /  OCI / Exame Anatomo Patologico"
CHEIO = {CONSULTA: 4, OCI: 1, COLE: 1, AP: 1}
TRES_CONSULTAS = {CONSULTA: 3, OCI: 1, COLE: 1, AP: 1}        # o que o Daher cobra em Agosto/26 (R$ 7.823,90)


def caso(docs=None, cobrados=None, extras=None, **campos):
    d = {doc.id: {"status": "presente"} for doc in C.documentos_do_pacote(1)}
    d["declaracao_obito"] = {"status": "nao_se_aplica"}
    datas = {"anamnese_pre": "2026-08-07", "descricao_cirurgica": "2026-08-15", "consulta_pos_1": "2026-08-20",
             "anatomopatologico": "2026-08-25", "consulta_pos_2": "2026-08-28"}
    for k, v in datas.items():
        d[k]["data_documento"] = v
    for k, v in (docs or {}).items():
        d[k] = {**d.get(k, {}), **v}
    cob = cobrados if cobrados is not None else CHEIO
    at = {"id": 1, "nome": "PACIENTE FICTICIA", "chave_sisreg": "123", "aih_planilha": "999",
          "valor_cobrado": round(sum(q * PAC.item(s).valor(REF) for s, q in cob.items()), 2),
          "data_autorizacao": "2026-08-01", "data_consulta_pre": "2026-08-07", "data_admissao": "2026-08-15",
          "data_alta": "2026-08-16", "data_consulta_pos_1": "2026-08-20", "data_nascimento": date(1980, 1, 1),
          "risco_cardiologista": 1, "status": "conferido", "correcoes": {}}
    at.update(campos)
    return montar_caso(at, PAC, d, cob, extras or [], REF)


def regras(c):
    return aplicar_regras(c, Contexto(C, HOJE, []))


def proposta(c):
    return consolidar(c, decisoes_propostas([a.__dict__ | {"chave": a.chave} for a in regras(c)]))


# ------------------------------------------------------------------ parâmetros (cl. 4.3.5 e 5.1)
def test_contrato_cadastrado_com_nome_proprio():
    assert "055569-2026" in contratos_disponiveis()
    assert C.contrato["numero"] == "055569/2026" and C.contrato["hospital"] == "HOSPITAL LAGO SUL S/A"
    assert C.contrato["hospital_curto"] == "Lago Sul - Cirurgia Geral"
    assert C.contrato["prefixo_arquivos"] == "LagoSul-CirurgiaGeral"
    assert C.contrato["linha_edital"] == "Edital de Credenciamento nº 08/2025 - Contrato Nº 055569/2026"


def test_so_a_colecistectomia_com_o_valor_do_contrato():
    assert list(C.pacotes) == [1]
    assert (PAC.sigtap_principal, PAC.valor_total, PAC.qtd_anual, PAC.qtd_itens) == (COLE, 7923.90, 184, 7)
    assert round(sum(i.qtd_prevista * i.valor(REF) for i in PAC.itens), 2) == 7923.90
    assert {p.inicio for it in PAC.itens for p in it.precos} == {date(2026, 3, 4)}   # assinatura da SES


def test_valor_total_da_clausula_5_1():
    """184 × R$ 7.923,90 = R$ 1.457.997,60 + contingência de 10% = R$ 1.603.797,36."""
    lote = round(PAC.valor_total * PAC.qtd_anual, 2)
    assert lote == 1457997.60
    assert round(lote * 1.10, 2) == C.contrato["valor_total_cl_5_1"] == 1603797.36


def test_mesmo_pacote_prazos_e_imr_do_sao_mateus():
    """Mesmo edital: o pacote, os documentos, os prazos e o IMR são os do São Mateus - Cirurgia Geral; mudam só o
    cabeçalho, a quantidade anual, a data dos preços e a numeração das cláusulas gerais."""
    sm = SM.pacotes[1]
    assert [(i.sigtap, i.qtd_prevista, i.precos[0].valor, i.documentos) for i in PAC.itens] == \
           [(i.sigtap, i.qtd_prevista, i.precos[0].valor, i.documentos) for i in sm.itens]
    for campo in ("valor_total", "tem_oci", "consulta_apos_resultado", "prazo_consulta_pos", "excedente_como_extra"):
        assert getattr(PAC, campo) == getattr(sm, campo), campo
    assert C.prazos == {**SM.prazos} and C.imr == SM.imr
    assert [(d.id, d.escopo, d.efeito) for d in C.documentos_do_pacote(1)] == \
           [(d.id, d.escopo, d.efeito) for d in SM.documentos_do_pacote(1) if d.id != "lacre_opme"]
    assert "lacre_opme" not in C.documentos and "opme" not in C.regras["tipos_extras"]


def test_clausulas_renumeradas_conferidas_no_contrato():
    cl = C.regras["clausulas"]
    assert (cl["R03"], cl["R10"], cl["R18"], cl["R20"]) == (
        "cl. 4.3.12.3", "cl. 4.3.6.5 II; 4.3.6.7", "cl. 4.3.5.1.5; 4.3.6.8; 4.3.6.9", "cl. 4.3.6.6")
    assert "4.3.13.1" in cl["R01"] and "4.3.13.1" in cl["R29"]
    textos = str(C.regras) + str(C.frases) + str([d.clausula for d in C.documentos.values()]) + \
        str([i.base for i in PAC.itens])
    assert "4.3.9." not in textos and "4.3.15." not in textos and "4.3.16." not in textos
    assert "4.3.12.3" in C.frases["menor_idade"] and "4.3.6.6" in C.frases["alerta_risco_internacao"]


def test_regras_desligadas():
    for r in ("R09", "R11", "R16", "R19", "R26", "R28"):
        assert not C.regra_ligada(r), r
    for r in ("R03", "R12", "R13", "R29", "R30"):
        assert C.regra_ligada(r), r


def test_banco_proprio():
    outros = {banco.caminho_contrato(c) for c in contratos_disponiveis() if c != "055569-2026"}
    assert len(outros) == len(contratos_disponiveis()) - 1 and banco.caminho_contrato("055569-2026") not in outros


# ------------------------------------------------------------------ número do contrato na planilha
def test_numero_da_planilha_com_erro_de_ano_aceito_com_aviso():
    """Agosto/26: "CONTRATO: Nº 055569/2025 – COLECISTECTOMIA" (Pedro, 27/11/2026: aceitar com aviso)."""
    assert C.situacao_contrato_planilha("055569/2026") == "igual"
    assert C.situacao_contrato_planilha("055569/2025") == "aceito"
    assert C.situacao_contrato_planilha("055157/2025") == "outro"
    assert C.situacao_contrato_planilha(None) == "igual"


def test_numero_da_planilha_nos_outros_contratos_nao_muda():
    for cod in contratos_disponiveis():
        if cod == "055569-2026":
            continue
        p = carregar(cod)
        assert not p.contrato.get("numeros_aceitos_na_planilha"), cod
        assert p.situacao_contrato_planilha(p.contrato["numero"]) == "igual"
        assert p.situacao_contrato_planilha("055569/2025") == "outro"


# ------------------------------------------------------------------ itens do PROCEDIMENTO
def test_itens_cobrados_pelo_procedimento():
    assert itens_declarados(PROCEDIMENTO, PAC) == TRES_CONSULTAS
    assert inferir_cobrados(7823.90, PROCEDIMENTO, PAC, REF) == TRES_CONSULTAS
    assert itens_declarados_texto({"observacao": None, "procedimento": PROCEDIMENTO}, PAC) == PROCEDIMENTO
    assert not SM.pacotes[1].itens_no_procedimento       # no São Mateus continua só a OBSERVAÇÃO


def test_planilha_do_daher_importada(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["HOSPITAL DAHER LAGO SUL"])
    ws.append(["CONTRATO: Nº 055569/2025 – COLECISTECTOMIA"])
    ws.append(["08/2026"])
    ws.append(["Nº", "NOME PACIENTE", "Código SIGTAP", "Chave", "N ºAIH", "Admissão", "Data da Alta",
               "Data Consulta\nPré- Cirurgica", "Data Consulta\nPós- Cirurgica", "PROCEDIMENTO", "VALOR DO PROCEDIMENTO"])
    ws.append([1, "PACIENTE FICTICIA", "04.07.03.003-4", 123, "532650000000-1", date(2026, 8, 15), date(2026, 8, 16),
               date(2026, 8, 7), date(2026, 8, 28), PROCEDIMENTO, 7823.90])
    ws.append([None] * 9 + ["TOTAL", 7823.90])
    arq = tmp_path / "entrada.xlsx"
    wb.save(arq)
    l = ler_planilha(str(arq))
    assert (l.cabecalho.contrato, l.cabecalho.rotulo, l.total_declarado) == ("055569/2025", "08/2026", 7823.90)
    assert C.situacao_contrato_planilha(l.cabecalho.contrato) == "aceito"
    conn = banco.conectar(tmp_path / "x.db", "055569-2026")
    banco.sincronizar_parametros(conn, C)
    gravar(conn, l.cabecalho, l.linhas, C, "x.xlsx", l.total_declarado, None, None, 0)
    at = conn.execute("SELECT * FROM atendimento").fetchone()
    assert (at["valor_cobrado"], at["itens_declarados"]) == (7823.90, PROCEDIMENTO)


# ------------------------------------------------------------------ cálculo (item a item, como no São Mateus)
def test_caso_limpo_sem_apontamento():
    assert regras(caso(cobrados=TRES_CONSULTAS)) == []
    assert proposta(caso(cobrados=TRES_CONSULTAS)).glosa == 0


def test_consultas_nao_identificadas_valem_na_ordem_do_checklist():
    """"3 Consultas" sem dizer quais = pré, pré-anestésica e pós 1 até o auditor corrigir na tela (Pedro, 25/11/2026)."""
    c = caso(docs={"consulta_pos_2": {"status": "ausente"}}, cobrados=TRES_CONSULTAS)
    assert c.docs_cobrados[CONSULTA] == ["anamnese_pre", "pre_anestesica", "consulta_pos_1"]
    assert proposta(c).glosa == 0                 # a 2ª pós não foi cobrada
    c = caso(docs={"consulta_pos_1": {"status": "ausente"}}, cobrados=TRES_CONSULTAS)
    assert proposta(c).glosa == pytest.approx(100.00)
    c.docs_cobrados[CONSULTA] = ["anamnese_pre", "pre_anestesica", "consulta_pos_2"]
    assert proposta(c).glosa == 0


def test_oci_ausente_glosa_130():
    assert proposta(caso(docs={"risco_cirurgico": {"status": "ausente"}})).glosa == pytest.approx(130.00)


def test_consulta_pos_ausente_glosa_100_e_ap_40_78_sem_compensacao():
    c = caso(docs={"consulta_pos_1": {"status": "ausente"}, "anatomopatologico": {"status": "ausente"}})
    assert proposta(c).glosa == pytest.approx(140.78)


def test_prazos_das_consultas_pos_so_alerta():
    """cl. 4.3.5.1.4: pós até 10 dias e pós do histopatológico até 30 dias após a cirurgia — só alerta."""
    c = caso(data_consulta_pos_1="2026-08-28", docs={"consulta_pos_1": {"data_documento": "2026-08-28"},
                                                     "consulta_pos_2": {"data_documento": "2026-09-20"}})
    r13 = [a for a in regras(c) if a.regra == "R13"]
    assert sorted(a.detalhe for a in r13) == ["consulta_pos_1", "consulta_pos_2"]
    assert {a.efeito for a in r13} == {"alerta"} and proposta(c).glosa == 0
    assert {a.clausula for a in r13} == {"cl. 4.3.5.1.4"}


def test_pre_depois_da_cirurgia_glosa_a_consulta():
    """Agosto/26: 6 pacientes com a "pré" depois da admissão (R14, a consulta cobrada é glosada)."""
    c = caso(data_consulta_pre="2026-08-21", docs={"anamnese_pre": {"data_documento": "2026-08-21"}},
             cobrados=TRES_CONSULTAS)
    assert [a.regra for a in regras(c) if a.efeito == "glosa_item"] == ["R14"]
    assert proposta(c).glosa == pytest.approx(100.00)


def test_pediatrico_fora_do_objeto():
    """cl. 4.3.12.3: não fazem parte do objeto pacientes pediátricos → glosa total (R03)."""
    c = caso(data_nascimento=date(2012, 1, 1))
    assert proposta(c).glosa_total
    assert "cl. 4.3.12.3" in observacao.gerar(c, regras(c), {}, C)


def test_exame_extra_sem_justificativa_glosa():
    c = caso(extras=[{"id": 1, "tipo": "exame", "qtd": 1, "valor_cobrado": 50.00, "tem_justificativa": 0}])
    assert [a.regra for a in regras(c) if a.efeito == "glosa_item"] == ["R18"]
    assert [a.clausula for a in regras(c) if a.regra == "R18"] == ["cl. 4.3.5.1.5; 4.3.6.8; 4.3.6.9"]
