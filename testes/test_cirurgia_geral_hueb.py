"""Contrato 055148/2025 — HUEB, Cirurgia Geral (docs/plano_contrato_cirurgia_geral_hueb.md).

Mesmo edital (08/2025), texto, pacotes, preços e numeração de cláusulas do São Mateus (055157/2025) e do HC Ceilândia
(055147/2025) - Cirurgia Geral; só mudam a quantidade anual da colecistectomia (183) e o total da cl. 5.1. A planilha
de Novembro/26 do HUEB trouxe quatro situações novas (Pedro, 11/12/2026), todas cobertas aqui com dados fictícios:
tela somada ao pacote (R$ 204 = 2 telas de R$ 102), dois SIGTAP na mesma célula (drenagem de hematoma como extra),
paciente não operado (só consulta pré e risco, R$ 230) e o IMR 3 desse paciente.
"""
from datetime import date

import openpyxl
import pytest

from nucleo import banco, imr, servico
from nucleo.calculo import consolidar, itens_previstos, itens_realizados, montar_caso
from nucleo.importar import cobranca_parcial, extras_sigtap, gravar, ler_planilha, validar_linhas
from nucleo.parametros import carregar, contratos_disponiveis
from nucleo.regras import Contexto, aplicar_regras
from nucleo.servico import decisoes_propostas

C = carregar("055148-2025")
HC = carregar("055147-2025")
COLE, UMB, BIL, UNI = (C.pacotes[i] for i in (1, 2, 3, 4))
HOJE = date(2026, 12, 11)
REF = date(2026, 11, 1)
OBS_COLE = ("Foi cobrado pré consulta, pós consulta, pré anestésica, risco cirurgico, exame de anátomo e procedimento "
            "cirúrgico.")
OBS_HERNIA = "Foi cobrado pré consulta, pós consulta, pré anestesica, risco cirurgico, procedimento cirúrgico e tela."
OBS_PARCIAL = "Foi cobrado pré consulta e risco cirurgico."


def planilha(tmp_path, linhas):
    """Formato do HUEB (Novembro/26): 3 linhas de cabeçalho mescladas, títulos, "R$" e o valor em duas colunas."""
    wb = openpyxl.Workbook()
    ws = wb.active
    for t in ("PLANILHA DE FATURAMENTO", "HOSPITAL HUEB LTDA", "055148/2025 - 11/2026"):
        ws.append([t])
    ws.append(["Nº", "NOME DO PACIENTE", "CODIGO SIGTAP", "Nº DA CHAVE\nSISREG", "Nº DA AIH",
               "DATA CONSULTA MÉDICA PRE\nCIRURGICA", "DATA DE ADMISSÃO", "DATA DA ALTA",
               "DATA DA CONSULTA PÓS OPERATORIA", "PROCEDIMENTO", "VALOR DO PROCEDIMENTO", None, "OBSERVAÇÃO"])
    for n, (nome, sig, proc, valor, obs, operado) in enumerate(linhas, start=1):
        datas = ([date(2026, 10, 28), date(2026, 11, 17), date(2026, 11, 17), date(2026, 11, 30)] if operado
                 else [date(2026, 10, 28), None, None, None])
        ws.append([n, nome, sig, str(10000 + n), f"53265006{n:04d}-0" if operado else None, *datas, proc, "R$",
                   valor, obs])
    ws.append([None] * 10 + ["R$", round(sum(l[3] for l in linhas), 2), None])
    for r in ("A1:M1", "A2:M2", "A3:M3", "K4:L4"):
        ws.merge_cells(r)
    arq = tmp_path / "hueb_cg_11-2026.xlsx"
    wb.save(arq)
    return arq


LINHAS = [
    ("PACIENTE COLECISTECTOMIA", "04.07.03.003-4", "COLECISTECTOMIA\nVIDEOLAPAROSCOPICA", 7923.90, OBS_COLE, True),
    ("PACIENTE UMBILICAL", "04.07.04.012-9", "HERNIOPLASTIA UMBILICAL", 4432.00, OBS_HERNIA, True),
    ("PACIENTE BILATERAL", "04.07.04.009-9", "HERNIOPLASTIA INGUINAL\n(BILATERAL)", 7179.00, OBS_HERNIA, True),
    ("PACIENTE BILATERAL ACIMA", "04.07.04.009-9", "HERNIOPLASTIA INGUINAL\n(BILATERAL)", 7279.00, OBS_HERNIA, True),
    ("PACIENTE DRENAGEM", "04.07.04.009-9 /\n04.07.04.003-0", "HERNIOPLASTIA INGUINAL (BILATERAL)", 7616.83,
     OBS_HERNIA + " ( cobrado R$ 437,83 tabela do sigtap a drenagem de hematoma )", True),
    ("PACIENTE NAO OPERADO", "04.07.03.003-4", "COLECISTECTOMIA\nVIDEOLAPAROSCOPICA", 230.00, OBS_PARCIAL, False),
]


def importar(tmp_path):
    l = ler_planilha(str(planilha(tmp_path, LINHAS)))
    conn = banco.conectar(tmp_path / "x.db", "055148-2025")
    banco.sincronizar_parametros(conn, C)
    comp = gravar(conn, l.cabecalho, l.linhas, C, "x.xlsx", l.total_declarado, None, None, 0)
    return l, conn, comp


# ------------------------------------------------------------------ cadastro
def test_contrato_cadastrado_com_nome_proprio():
    assert "055148-2025" in contratos_disponiveis()
    assert C.contrato["numero"] == "055148/2025" and C.contrato["hospital"] == "HOSPITAL HUEB LTDA"
    assert C.contrato["hospital_curto"] == "HUEB - Cirurgia Geral"
    assert C.contrato["prefixo_arquivos"] == "HUEB-CirurgiaGeral"
    assert C.contrato["linha_edital"] == "Edital de Credenciamento nº 08/2025 - Contrato Nº 055148/2025"


def test_quatro_pacotes_com_valores_e_quantidades_do_contrato():
    assert [(p.valor_contratual(REF), p.qtd_anual) for p in (COLE, UMB, BIL, UNI)] == [
        (pytest.approx(7923.90), 183), (pytest.approx(4330.00), 60), (pytest.approx(6975.00), 37),
        (pytest.approx(5630.00), 26)]
    assert all(it.precos[0].inicio == date(2025, 8, 21) for p in C.pacotes.values() for it in p.itens)


def test_valor_total_da_clausula_5_1():
    lotes = round(sum(p.valor_total * p.qtd_anual for p in C.pacotes.values()), 2)
    assert lotes == pytest.approx(2114328.70)
    assert C.contrato["valor_total_cl_5_1"] == pytest.approx(2325761.57) == round(lotes * 1.1, 2)


def test_mesmo_texto_do_hc_cirurgia_geral():
    """Mesmo edital: pacotes, prazos, IMR, documentos, cláusulas e frases iguais aos do HC (só a quantidade da
    colecistectomia muda)."""
    assert C.prazos == HC.prazos and C.imr == HC.imr and C.regras == HC.regras and C.frases == HC.frases
    assert [(d.id, d.escopo, d.efeito, d.clausula) for d in C.documentos.values()] == [
        (d.id, d.escopo, d.efeito, d.clausula) for d in HC.documentos.values()]
    for pid, p in C.pacotes.items():
        h = HC.pacotes[pid]
        assert [(i.sigtap, i.qtd_prevista, i.documentos, i.valor(REF)) for i in p.itens] == [
            (i.sigtap, i.qtd_prevista, i.documentos, i.valor(REF)) for i in h.itens]
        assert (p.excedente_como_extra, p.variante_unilateral, p.prazo_consulta_pos) == (
            h.excedente_como_extra, h.variante_unilateral, h.prazo_consulta_pos)


def test_banco_proprio_diferente_dos_outros_do_mesmo_hospital():
    caminhos = {banco.caminho_contrato(c) for c in ("055148-2025", "055041-2025", "055047-2025", "058167-2026")}
    assert len(caminhos) == 4


# ------------------------------------------------------------------ importação de Novembro/26
def test_cabecalho_e_total(tmp_path):
    l = ler_planilha(str(planilha(tmp_path, LINHAS)))
    assert (l.cabecalho.contrato, l.cabecalho.rotulo, l.cabecalho.hospital) == ("055148/2025", "11/2026",
                                                                                 "HOSPITAL HUEB LTDA")
    assert len(l.linhas) == 6 and l.total_declarado == pytest.approx(round(sum(x["valor"] for x in l.linhas), 2))


def test_previa_sem_erro_com_os_avisos_de_cada_caso(tmp_path):
    l = ler_planilha(str(planilha(tmp_path, LINHAS)))
    probs = validar_linhas(l.linhas, C, hoje=HOJE, data_ref=REF)
    assert not [m for pr in probs for n, m in pr if n == "erro"]
    msgs = [[m for n, m in pr if "vazi" not in m] for pr in probs]
    assert msgs[0] == []
    assert msgs[1] == ["R$ 102,00 acima do pacote separados como OPME (tela) (qtd 1), previsto até 1 × R$ 125,00: "
                       "confira o lacre (R18)"]
    assert msgs[2] == ["R$ 204,00 acima do pacote separados como OPME (tela) (qtd 2), previsto até 2 × R$ 125,00: "
                       "confira o lacre (R18)"]
    assert msgs[3][1] == ("R$ 54,00 da sobra de R$ 304,00 acima do previsto no contrato (cl. 4.3.7.4): fica no valor "
                          "do pacote e a R08 glosa")
    assert msgs[4] == [
        "R$ 204,00 acima do pacote separados como OPME (tela) (qtd 2), previsto até 2 × R$ 125,00: confira o lacre (R18)",
        "SIGTAP 04.07.04.003-0 (R$ 437,83) separado como extra Complicação/intercorrência: confira a justificativa na "
        "descrição cirúrgica ou no relatório médico (R18)"]
    assert msgs[5] == ["Cobrança parcial de R$ 230,00: 1 × Consulta médica na atenção especializada (pré e "
                       "pós-cirúrgica e pré-anestésica), 1 × OCI avaliação de risco cirúrgico, como diz a observação. "
                       "Sem a cirurgia: paciente não operado?"]


def test_dois_sigtap_na_mesma_celula(tmp_path):
    l = ler_planilha(str(planilha(tmp_path, LINHAS)))
    dren = l.linhas[4]
    assert dren["sigtap"] == "04.07.04.009-9" and dren["procedimento"].endswith("+ SIGTAP 04.07.04.003-0")
    assert extras_sigtap(dren) == [("04.07.04.003-0", 437.83)]
    assert any("2 SIGTAP na mesma célula" in a for a in l.avisos)


def test_sigtap_extra_sem_valor_na_observacao_barra(tmp_path):
    linhas = [("PACIENTE DRENAGEM", "04.07.04.009-9 / 04.07.04.003-0", "HERNIOPLASTIA INGUINAL (BILATERAL)", 7616.83,
               OBS_HERNIA, True)]
    l = ler_planilha(str(planilha(tmp_path, linhas)))
    erros = [m for n, m in validar_linhas(l.linhas, C, hoje=HOJE, data_ref=REF)[0] if n == "erro"]
    assert erros == ['SIGTAP 04.07.04.003-0 sem valor: escreva na observação o valor cobrado dele (ex.: "R$ 437,83")']


def test_cobranca_parcial_so_quando_a_observacao_explica_o_valor():
    base = {"sigtap": "04.07.03.003-4", "procedimento": "COLECISTECTOMIA", "valor": 230.00}
    assert cobranca_parcial(base | {"observacao": OBS_PARCIAL}, COLE, REF) == {"03.01.01.007-2": 1,
                                                                              "09.02.01.001-8": 1}
    assert cobranca_parcial(base | {"observacao": "Foi cobrado risco cirurgico."}, COLE, REF) is None
    assert cobranca_parcial(base | {"observacao": None}, COLE, REF) is None
    # sem a observação explicar, R$ 230 continua barrado (separador de milhar trocado?)
    linha = {"nome": "X", "chave_sisreg": "1", "aih": "2", "data_consulta_pre": date(2026, 10, 28),
             "data_admissao": None, "data_alta": None, "data_consulta_pos_1": None, "observacao": None} | base
    erros = [m for n, m in validar_linhas([linha], C, hoje=HOJE, data_ref=REF)[0] if n == "erro"]
    assert erros and "menor que 10% do pacote" in erros[0]


def test_gravacao_separa_telas_drenagem_e_cobranca_parcial(tmp_path):
    l, conn, _ = importar(tmp_path)
    ats = {r["nome"]: r for r in conn.execute("SELECT * FROM atendimento")}
    assert ats["PACIENTE UMBILICAL"]["valor_cobrado"] == 4330.00
    assert ats["PACIENTE BILATERAL"]["valor_cobrado"] == 6975.00
    assert ats["PACIENTE BILATERAL ACIMA"]["valor_cobrado"] == 7029.00          # 6.975 + 54 acima de 2 × 125
    assert ats["PACIENTE DRENAGEM"]["valor_cobrado"] == 6975.00
    assert ats["PACIENTE NAO OPERADO"]["valor_cobrado"] == 230.00
    extras = sorted((r["nome"], r["tipo"], r["sigtap"], r["qtd"], r["valor_cobrado"]) for r in conn.execute(
        "SELECT a.nome, e.* FROM item_extra e JOIN atendimento a ON a.id = e.atendimento_id"))
    assert extras == [("PACIENTE BILATERAL", "opme", None, 2, 204.00),
                      ("PACIENTE BILATERAL ACIMA", "opme", None, 2, 250.00),
                      ("PACIENTE DRENAGEM", "complicacao", "04.07.04.003-0", 1, 437.83),
                      ("PACIENTE DRENAGEM", "opme", None, 2, 204.00),
                      ("PACIENTE UMBILICAL", "opme", None, 1, 102.00)]
    cob = {r["sigtap"]: r["qtd_cobrada"] for r in conn.execute(
        "SELECT sigtap, qtd_cobrada FROM item_cobrado WHERE atendimento_id = ?", (ats["PACIENTE NAO OPERADO"]["id"],))}
    assert cob == {"03.01.01.007-2": 1, "09.02.01.001-8": 1}
    total = conn.execute("SELECT SUM(valor_cobrado) FROM atendimento").fetchone()[0] + conn.execute(
        "SELECT SUM(valor_cobrado) FROM item_extra").fetchone()[0]
    assert round(total, 2) == pytest.approx(l.total_declarado)


def _conferido_tudo_presente(conn, at_id):
    c = servico.carregar_caso(conn, at_id, C)
    for d in C.documentos_do_pacote(c.pacote.id):
        c.docs[d.id] = {"status": "nao_se_aplica" if d.id == "declaracao_obito" else "presente",
                        "data_documento": None}
    c.at.update(status="conferido", risco_cardiologista=1)
    for e in c.extras:
        e["tem_justificativa"] = 1
    return c


def test_com_tudo_comprovado_so_glosa_o_que_passa_das_duas_telas(tmp_path):
    _, conn, _ = importar(tmp_path)
    glosas = {}
    for r in conn.execute("SELECT id, nome FROM atendimento"):
        c = _conferido_tudo_presente(conn, r["id"])
        aps = aplicar_regras(c, Contexto(C, HOJE, []))
        glosas[r["nome"]] = consolidar(c, decisoes_propostas([a.__dict__ | {"chave": a.chave} for a in aps])).glosa
    assert glosas.pop("PACIENTE BILATERAL ACIMA") == pytest.approx(54.00)          # R08
    assert set(glosas.values()) == {0}


def test_nao_operado_conta_no_imr_3_so_pelos_itens_cobrados(tmp_path):
    _, conn, _ = importar(tmp_path)
    ats = {r["nome"]: r["id"] for r in conn.execute("SELECT id, nome FROM atendimento")}
    nao_op = _conferido_tudo_presente(conn, ats["PACIENTE NAO OPERADO"])
    cole = _conferido_tudo_presente(conn, ats["PACIENTE COLECISTECTOMIA"])
    assert (itens_previstos(nao_op), itens_realizados(nao_op)) == (2, 2)
    assert (itens_previstos(cole), itens_realizados(cole)) == (7, 7)
    # sem a consulta pré: 1 de 2
    nao_op.docs["anamnese_pre"]["status"] = "ausente"
    assert (itens_previstos(nao_op), itens_realizados(nao_op)) == (2, 1)
    r = imr.calcular([nao_op, cole], 8000.0, 0, C)
    i1, i3 = r.indicadores[0], r.indicadores[2]
    assert i1.denominador == 1                     # IMR 1: sem cirurgia, fora da média
    assert (i3.numerador, i3.denominador) == (8, 9)


def test_paciente_operado_com_item_nao_cobrado_continua_contando_o_pacote_inteiro():
    """Só o paciente sem a cirurgia cobrada muda de conta; quem foi operado e não teve um item cobrado segue o pacote
    inteiro no IMR 3, como sempre."""
    d = {doc.id: {"status": "presente"} for doc in C.documentos_do_pacote(1)}
    d["declaracao_obito"] = {"status": "nao_se_aplica"}
    at = {"id": 1, "nome": "X", "valor_cobrado": 7883.12, "status": "conferido", "correcoes": {}}
    cob = {"09.02.01.001-8": 1, "03.01.01.007-2": 4, "04.07.03.003-4": 1}        # sem o AP
    c = montar_caso(at, COLE, d, cob, [], REF)
    assert itens_previstos(c) == 7
