"""Contrato 054990/2025 — Hospital Lago Sul S/A (Daher), Cirurgia de Cabeça e Pescoço
(docs/plano_contrato_cabeca_pescoco_lagosul.md).

Primeiro contrato de cabeça e pescoço: pacote de tireoidectomia total com a forma do pacote de próstata do HUEB
(4 consultas, a última depois do resultado do anatomopatológico). O gabarito real (Agosto/26) tem só 2 pacientes;
aqui ficam os casos que os auditores decidiram de Março a Julho/26 (dados fictícios, valores das abas da análise) e o
formato da planilha de entrada do Lago Sul (valor na 2ª aba, itens no PROCEDIMENTO).
"""
from datetime import date

import openpyxl
import pytest

from nucleo import banco, imr, observacao
from nucleo.calculo import consolidar, montar_caso
from nucleo.importar import inferir_cobrados, itens_declarados, itens_declarados_texto, ler_planilha
from nucleo.parametros import carregar, contratos_disponiveis
from nucleo.regras import Contexto, aplicar_regras
from nucleo.servico import decisoes_propostas

C = carregar("054990-2025")
PAC = C.pacotes[1]
HOJE = date(2026, 11, 25)
REF = date(2026, 8, 1)
CONSULTA, OCI, TIREOIDE, AP = "03.01.01.007-2", "09.02.01.001-8", "04.02.01.004-3", "02.03.02.003-0"
PROCEDIMENTO = "TIREOIDECTOMIA TOTAL +3 Consultas + OCI + Exame Anatomo Patologico"
CHEIO = {CONSULTA: 4, OCI: 1, TIREOIDE: 1, AP: 1}
SEM_4A_CONSULTA = {CONSULTA: 3, OCI: 1, TIREOIDE: 1, AP: 1}      # o que o Lago Sul cobra (R$ 7.270,00)


def caso(docs=None, cobrados=None, extras=None, **campos):
    d = {doc.id: {"status": "presente"} for doc in C.documentos_do_pacote(1)}
    d["declaracao_obito"] = {"status": "nao_se_aplica"}
    d["anamnese_pre"]["data_documento"] = "2026-08-05"
    d["descricao_cirurgica"]["data_documento"] = "2026-08-18"
    d["consulta_pos_1"]["data_documento"] = "2026-08-31"
    d["anatomopatologico"]["data_documento"] = "2026-09-04"
    d["consulta_pos_2"]["data_documento"] = "2026-09-14"
    for k, v in (docs or {}).items():
        d[k] = {**d.get(k, {}), **v}
    cob = cobrados if cobrados is not None else CHEIO
    at = {"id": 1, "nome": "PACIENTE FICTICIA", "chave_sisreg": "123", "aih_planilha": "999",
          "valor_cobrado": round(sum(q * PAC.item(s).valor(REF) for s, q in cob.items()), 2),
          "data_autorizacao": "2026-07-30", "data_consulta_pre": "2026-08-05", "data_admissao": "2026-08-18",
          "data_alta": "2026-08-19", "data_consulta_pos_1": "2026-08-31", "risco_cardiologista": 1,
          "status": "conferido", "correcoes": {}}
    at.update(campos)
    return montar_caso(at, PAC, d, cob, extras or [], REF)


def regras(c):
    return aplicar_regras(c, Contexto(C, HOJE, []))


def proposta(c):
    return consolidar(c, decisoes_propostas([a.__dict__ | {"chave": a.chave} for a in regras(c)]))


# ------------------------------------------------------------------ parâmetros (cl. 3.1, 4.7.1 e 5.1)
def test_contrato_cadastrado_com_nome_proprio():
    assert "054990-2025" in contratos_disponiveis()
    assert C.contrato["numero"] == "054990/2025" and C.contrato["hospital"] == "HOSPITAL LAGO SUL S/A"
    assert C.contrato["hospital_curto"] == "Lago Sul - Cabeça e Pescoço"
    assert C.contrato["prefixo_arquivos"] == "LagoSul-CabecaPescoco"
    assert "Edital de Credenciamento nº 06/2025 - Contrato Nº 054990/2025" in C.contrato["linha_edital"]


def test_pacote_e_valor_do_contrato():
    """cl. 5.1: OCI 130 + 4 consultas × 100 + tireoidectomia 6.800 + anatomopatológico 40 = 7.370; × 150 = 1.105.500."""
    assert PAC.valor_contratual(REF) == pytest.approx(7370.00) == PAC.valor_total
    assert [(i.sigtap, i.qtd_prevista, i.valor(REF)) for i in PAC.itens] == [
        (CONSULTA, 4, 100.0), (OCI, 1, 130.0), (TIREOIDE, 1, 6800.0), (AP, 1, 40.0)]
    assert PAC.qtd_anual == 150 and PAC.qtd_itens == 7
    assert round(PAC.valor_total * PAC.qtd_anual, 2) == C.contrato["valor_total_cl_5_1"] == 1105500.00


def test_precos_desde_a_assinatura():
    assert {p.inicio for it in PAC.itens for p in it.precos} == {date(2025, 8, 7)}


def test_tireoidectomia_parcial_fora_do_contrato():
    assert C.pacote_por_sigtap("04.02.01.003-5") is None and C.pacote_por_sigtap(TIREOIDE) is PAC


def test_regras_desligadas_e_prazos():
    for r in ("R03", "R09", "R11", "R16", "R19", "R26", "R28"):
        assert not C.regra_ligada(r), r
    for r in ("R01", "R02", "R05", "R06", "R08", "R10", "R12", "R14", "R15", "R20", "R23", "R27"):
        assert C.regra_ligada(r), r
    assert "idade_minima" not in C.prazos and C.prazos["consulta_cirurgia_dias"] == 30
    assert C.prazos["exames_pre_documentos"] == ["risco_cirurgico"]
    assert PAC.prazos_consulta_pos == []          # o contrato não dá prazo da consulta pós (sem R13)


def test_banco_proprio():
    outros = {banco.caminho_contrato(c) for c in ("055041-2025", "055047-2025", "055050-2025", "055052-2025",
                                                  "055157-2025", "055363-2025", "058167-2026")}
    assert banco.caminho_contrato("054990-2025") not in outros


# ------------------------------------------------------------------ casos decididos pelos auditores
def test_caso_limpo_sem_apontamento():
    assert regras(caso()) == []


def test_apac_ausente_so_observacao():
    """Pedro, 25/11/2026: como os auditores fazem desde Maio/26 (Abril/26 glosava a OCI)."""
    c = caso(docs={"apac_risco": {"status": "ausente"}})
    assert {a.efeito for a in regras(c)} == {"observacao"} and proposta(c).glosa == 0
    assert "- APAC do risco cirúrgico: não recebida." in observacao.gerar(c, regras(c), {}, C).splitlines()


def test_ap_sem_laudo_glosa_40():
    """Abril/26 J.M.D.S. e Agosto/26: "Resultado do AP: não enviado (glosa R$ 40,00)"."""
    assert proposta(caso(docs={"anatomopatologico": {"status": "ausente"}})).glosa == pytest.approx(40.00)


def test_oci_sem_carimbo_glosa_130():
    """Maio/26 R.A.D.S.M.: "OCI: sem carimbo do médico (glosa R$ 130,00)"."""
    c = caso(docs={"risco_cirurgico": {"status": "irregular", "motivo_irregularidade": "sem carimbo do médico"}})
    assert proposta(c).glosa == pytest.approx(130.00)


def test_consulta_pos_ap_cobrada_e_nao_enviada_glosa_100():
    """Maio/26 A.P.D.S.: 1ª pós não enviada e não cobrada; pós do AP não enviada e cobrada = R$ 100.
    Cobradas 3 consultas: o auditor marca na tela quais (pré, pré-anestésica e pós do AP)."""
    c = caso(docs={"consulta_pos_1": {"status": "ausente"}, "consulta_pos_2": {"status": "ausente"}},
             cobrados=SEM_4A_CONSULTA)
    c.docs_cobrados[CONSULTA] = ["anamnese_pre", "pre_anestesica", "consulta_pos_2"]
    assert proposta(c).glosa == pytest.approx(100.00)


def test_consultas_nao_identificadas_valem_na_ordem_do_checklist():
    """Pedro, 25/11/2026: "+3 Consultas" sem dizer quais = pré, pré-anestésica e pós 1 até o auditor corrigir.
    Agosto/26 V.D.S.S.X.: pré não enviada → R$ 100 + AP R$ 40 = R$ 140 (auditor: R$ 40, marcando a pré como a não
    cobrada)."""
    c = caso(docs={"anamnese_pre": {"status": "ausente"}, "anatomopatologico": {"status": "ausente"}},
             cobrados=SEM_4A_CONSULTA)
    assert c.docs_cobrados[CONSULTA] == ["anamnese_pre", "pre_anestesica", "consulta_pos_1"]
    assert proposta(c).glosa == pytest.approx(140.00)
    c.docs_cobrados[CONSULTA] = ["pre_anestesica", "consulta_pos_1", "consulta_pos_2"]
    assert proposta(c).glosa == pytest.approx(40.00)


def test_sem_compensacao_entre_itens():
    """Pedro, 25/11/2026: item a item. Agosto/26 S.F.V.: 4 consultas feitas, 3 cobradas, AP sem laudo = R$ 40
    (o auditor compensou com a 4ª consulta e não descontou)."""
    c = caso(docs={"anatomopatologico": {"status": "ausente"}}, cobrados=SEM_4A_CONSULTA)
    assert proposta(c).glosa == pytest.approx(40.00)


def test_cobranca_acima_do_pacote_glosa_20():
    """Junho/26 S.M.D.M. e Julho/26 N.A.C.: cobrado R$ 7.390,00, bloco R$ 7.370,00 → glosa R$ 20,00 (R08)."""
    cob = inferir_cobrados(7390.0, PROCEDIMENTO, PAC, REF)
    assert cob == CHEIO
    c = caso(cobrados=cob, valor_cobrado=7390.00)
    assert "R08" in {a.regra for a in regras(c)}
    assert proposta(c).glosa == pytest.approx(20.00)


def test_aih_de_outro_procedimento_sem_glosa():
    """Abril/26 D.D.S.S. ("foi enviado AIH de colecistectomia e não de tireoidectomia") era glosa total. Desde 04/12/2026
    (entendimento institucional, Documento SEI nº 206112288) a AIH irregular segue obrigatória, mas não gera glosa: vai
    para a observação e para o item 4 do relatório (mantido em 14/12/2026)."""
    from nucleo import observacao
    c = caso(docs={"aih": {"status": "irregular", "motivo_irregularidade": "AIH de colecistectomia"}},
             cobrados=SEM_4A_CONSULTA)
    r = proposta(c)
    assert not r.glosa_total and r.glosa == 0
    assert "- Espelho da AIH: irregular (AIH de colecistectomia)." in observacao.gerar(c, regras(c), {}, C).splitlines()


def test_aih_ausente_glosa_total():
    """Pedro, 14/12/2026: a AIH não apresentada volta a dar glosa total, com a frase própria na observação."""
    from nucleo import observacao
    c = caso(docs={"aih": {"status": "ausente"}}, cobrados=SEM_4A_CONSULTA)
    r = proposta(c)
    assert r.glosa_total and r.glosa == pytest.approx(c.total_cobrado)
    obs = observacao.gerar(c, regras(c), {}, C)
    assert "A Contratada não encaminhou o Espelho da AIH, o que ocasionou glosa total" in obs


def test_cirurgia_fora_da_competencia_glosa_total():
    """Julho/26 S.M.D.M.: cirurgia em 30/06/2026 cobrada em julho → glosa total; reapresentar em junho."""
    c = caso(data_admissao="2026-06-30", data_alta="2026-07-01", data_consulta_pre="2026-06-12",
             docs={"descricao_cirurgica": {"data_documento": "2026-06-30"},
                   "anamnese_pre": {"data_documento": "2026-06-12"}})
    c = montar_caso(c.at | {"correcoes": {}}, PAC, c.docs, c.cobrados, [], date(2026, 7, 1))
    assert proposta(c).glosa_total


def test_segunda_pos_antes_do_ap_glosa_a_consulta():
    """R12 (cl. 4.7.1.4 e 4.7.2.2): a última consulta pós avalia o resultado do anatomopatológico."""
    c = caso(docs={"consulta_pos_2": {"data_documento": "2026-09-01"}})
    aps = [a for a in regras(c) if a.regra == "R12"]
    assert [(a.efeito, a.item_sigtap) for a in aps] == [("glosa_item", CONSULTA)]
    assert proposta(c).glosa == pytest.approx(100.00)


def test_exame_extra_pelo_sigtap_com_justificativa_nao_glosa():
    """Julho/26 F.R.C.D.N.: PTH pago pela tabela SIGTAP (cl. 4.7.1.7)."""
    extra = [{"id": 1, "tipo": "exame", "qtd": 1, "valor_cobrado": 43.13, "tem_justificativa": 1}]
    assert "R18" not in {a.regra for a in regras(caso(extras=extra))}
    sem = [{"id": 1, "tipo": "exame", "qtd": 1, "valor_cobrado": 43.13, "tem_justificativa": 0}]
    assert "R18" in {a.regra for a in regras(caso(extras=sem))}


def test_qualquer_idade():
    """cl. 4.8.1: qualquer faixa etária (R03 desligada)."""
    assert "R03" not in {a.regra for a in regras(caso(data_nascimento=date(2015, 1, 1)))}


def test_risco_sem_cardiologista_glosa_a_oci():
    c = caso(risco_cardiologista=0)
    assert "R10" in {a.regra for a in regras(c)} and proposta(c).glosa == pytest.approx(130.00)


# ------------------------------------------------------------------ IMR (cl. 7.1.3), conferido com os auditores
def _sem(*docs):
    return caso(docs={d: {"status": "ausente"} for d in docs})


def test_imr3_junho_79_59_parcialmente_conforme_1():
    """Junho/26: 39/49 = 79,59% → parcialmente conforme (> 79%), 1%."""
    casos = [_sem("consulta_pos_1", "consulta_pos_2")] * 5 + [caso()] * 2
    r = imr.calcular(casos, 10000.0, 0, C).indicadores[2]
    assert (r.numerador, r.denominador, r.resultado, r.desconto) == (39, 49, 79.59, 0.01)


def test_imr3_agosto_78_57_totalmente_inconforme_2():
    """Agosto/26: 11/14 = 78,57% (≤ 79%) → 2%."""
    casos = [_sem("anatomopatologico"), _sem("anamnese_pre", "anatomopatologico")]
    r = imr.calcular(casos, 14360.0, 0, C)
    assert (r.indicadores[2].numerador, r.indicadores[2].denominador, r.indicadores[2].desconto) == (11, 14, 0.02)
    assert r.desconto == pytest.approx(287.20)


def test_imr_abril_11_por_cento():
    """Abril/26: itens ≤ 79% (2%) + tempo médio > 30 dias (4%) + 1 complicação em 8 = 12,5% (5%) = 11%."""
    longe = {"data_consulta_pre": "2026-07-01", "docs": {"anamnese_pre": {"data_documento": "2026-07-01"}}}
    casos = [caso(**{k: v for k, v in longe.items() if k != "docs"},
                  docs={**longe["docs"], "consulta_pos_1": {"status": "ausente"}, "consulta_pos_2": {"status": "ausente"},
                        "anatomopatologico": {"status": "ausente"}})] * 7
    casos.append(caso(houve_complicacao=1, data_consulta_pre="2026-07-01",
                      docs={"anamnese_pre": {"data_documento": "2026-07-01"}}))
    r = imr.calcular(casos, 50000.0, 0, C)
    i1, _, i3, i4 = r.indicadores
    assert (i1.desconto, i3.desconto, i4.desconto) == (0.04, 0.02, 0.05) and r.percentual == pytest.approx(0.11)


# ------------------------------------------------------------------ planilha de entrada no formato do Lago Sul
def test_itens_cobrados_pelo_procedimento():
    assert itens_declarados(PROCEDIMENTO, PAC) == SEM_4A_CONSULTA
    assert inferir_cobrados(7270.0, PROCEDIMENTO, PAC, REF) == SEM_4A_CONSULTA
    linha = {"observacao": None, "procedimento": PROCEDIMENTO}
    assert itens_declarados_texto(linha, PAC) == PROCEDIMENTO
    assert itens_declarados_texto(linha | {"observacao": "Foi cobrado consulta pre"}, PAC) == "Foi cobrado consulta pre"


def test_procedimento_nao_vale_nos_outros_contratos():
    """Só este pacote lê os itens do PROCEDIMENTO; os demais continuam só com a OBSERVAÇÃO."""
    for cod in ("055041-2025", "055047-2025", "055050-2025", "055052-2025", "055363-2025", "058167-2026"):
        for pac in carregar(cod).pacotes.values():
            assert not pac.itens_no_procedimento
            assert itens_declarados_texto({"observacao": None, "procedimento": "3 Consultas"}, pac) is None


def test_planilha_do_lago_sul_com_valor_na_segunda_aba(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Table 1"
    ws.append(["HOSPITAL DAHER LAGO SUL"])
    ws.append(["CONTRATO:  Nº 054990/2025 – TIREOIDECTOMIA"])
    ws.append(["08/2026"])
    ws.append(["Nº", "NOME PACIENTE", "Código SIGTAP", "Chave", "N ºAIH", "Admissão", "Data da Alta",
               "Data Consulta Pré- Cirurgica", "Data Consulta Pós- Cirurgica", "PROCEDIMENTO"])
    ws.append([1, "PACIENTE FICTICIA UM", "04.02.01.004-3", 11111, 5326500000001, "18/08/2026", "19/08/2026",
               "07/08/2026", "14/09/2026", PROCEDIMENTO])
    ws.append([2, "PACIENTE FICTICIA DOIS", "04.02.01.004-3", 22222, 5326500000002, "20/08/2026", "21/08/2026",
               "05/08/2026", "01/10/2026", PROCEDIMENTO])
    ws.append([None, None, None, None, None, None, None, None, None, "TOTAL"])
    ws2 = wb.create_sheet("Table 2")
    for _ in range(3):
        ws2.append([])
    for v in ("VALOR DO PROCEDIMENTO", "R$ 7.270,00", "R$ 7.390,00", "R$ 14.660,00"):
        ws2.append([v])
    arq = tmp_path / "entrada.xlsx"
    wb.save(arq)
    l = ler_planilha(str(arq))
    assert (l.cabecalho.contrato, l.cabecalho.rotulo) == ("054990/2025", "08/2026")
    assert l.avisos == ["Valor lido da aba 'Table 2' (mesma linha de cada paciente)."]
    assert [(x["chave_sisreg"], x["valor"]) for x in l.linhas] == [("11111", 7270.0), ("22222", 7390.0)]
    assert l.total_declarado == pytest.approx(14660.00)


def test_sem_coluna_de_valor_em_lugar_nenhum_continua_avisando(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["CONTRATO:  Nº 054990/2025"])
    ws.append(["08/2026"])
    ws.append(["NOME PACIENTE", "Código SIGTAP", "Chave", "N ºAIH", "PROCEDIMENTO"])
    ws.append(["PACIENTE FICTICIA", "04.02.01.004-3", 1, 2, PROCEDIMENTO])
    arq = tmp_path / "entrada.xlsx"
    wb.save(arq)
    l = ler_planilha(str(arq))
    assert l.avisos == ["Coluna não encontrada: valor"] and l.linhas[0]["valor"] is None


# ------------------------------------------------------------------ observação: itens não cobrados (Pedro, 04/12/2026)
def test_observacao_lista_o_item_nao_cobrado_em_topico():
    """"+3 Consultas": a 4ª (pós do AP) não foi cobrada e aparece no mesmo formato dos documentos gerais."""
    from nucleo import observacao
    c = caso(cobrados=SEM_4A_CONSULTA)
    linhas = observacao.gerar(c, regras(c), {}, C).splitlines()
    assert "- Consulta pós-operatória com o resultado do anatomopatológico: não cobrada." in linhas
    assert observacao.linhas_itens_nao_cobrados(c, C) == [
        "- Consulta pós-operatória com o resultado do anatomopatológico: não cobrada."]
    assert observacao.linhas_itens_nao_cobrados(caso(), C) == []        # pacote cheio: nenhuma linha
    sem_oci_nem_ap = caso(cobrados={CONSULTA: 4, TIREOIDE: 1})
    assert observacao.linhas_itens_nao_cobrados(sem_oci_nem_ap, C) == [
        "- Risco Cirúrgico: não cobrado.", "- Resultado/laudo do anatomopatológico: não cobrado."]
