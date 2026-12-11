"""Contrato 055157/2025 — Hospital São Mateus, Cirurgia Geral (docs/plano_contrato_cirurgia_geral_saomateus.md).

Primeiro contrato de cirurgia geral: colecistectomia (4 consultas, a última depois do histopatológico) e 3
hernioplastias (3 consultas), com a tela (OPME) paga à parte pela tabela SIGTAP e comprovada pelo lacre. Casos tirados
da análise de Julho/26 (dados fictícios).
"""
from datetime import date

import openpyxl
import pytest

from nucleo import banco, observacao
from nucleo.calculo import consolidar, montar_caso
from nucleo.importar import (datas_da_consulta_pos, excedente_extra, gravar, ler_planilha, qtd_do_extra,
                             validar_linhas)
from nucleo.parametros import carregar, contratos_disponiveis
from nucleo.regras import Contexto, aplicar_regras
from nucleo.servico import decisoes_propostas

C = carregar("055157-2025")
COLE, UMB, BIL, UNI = (C.pacotes[i] for i in (1, 2, 3, 4))
HOJE = date(2026, 11, 26)
REF = date(2026, 7, 1)
CONSULTA, OCI = "03.01.01.007-2", "09.02.01.001-8"


def caso(pac=COLE, docs=None, extras=None, **campos):
    d = {doc.id: {"status": "presente"} for doc in C.documentos_do_pacote(pac.id)}
    d["declaracao_obito"] = {"status": "nao_se_aplica"}
    datas = {"anamnese_pre": "2026-07-07", "descricao_cirurgica": "2026-07-19", "consulta_pos_1": "2026-07-27",
             "anatomopatologico": "2026-07-30", "consulta_pos_2": "2026-08-10"}
    for k, v in datas.items():
        if k in d:
            d[k]["data_documento"] = v
    for k, v in (docs or {}).items():
        d[k] = {**d.get(k, {}), **v}
    at = {"id": 1, "nome": "PACIENTE FICTICIO", "chave_sisreg": "123", "aih_planilha": "999",
          "valor_cobrado": pac.valor_total, "data_autorizacao": "2026-07-01", "data_consulta_pre": "2026-07-07",
          "data_admissao": "2026-07-19", "data_alta": "2026-07-20", "data_consulta_pos_1": "2026-07-27",
          "data_nascimento": date(1980, 1, 1), "risco_cardiologista": 1, "status": "conferido", "correcoes": {}}
    at.update(campos)
    return montar_caso(at, pac, d, {i.sigtap: i.qtd_prevista for i in pac.itens}, extras or [], REF)


def regras(c):
    return aplicar_regras(c, Contexto(C, HOJE, []))


def proposta(c):
    return consolidar(c, decisoes_propostas([a.__dict__ | {"chave": a.chave} for a in regras(c)]))


TELA = {"id": 1, "tipo": "opme", "qtd": 1, "valor_cobrado": 125.00}


# ------------------------------------------------------------------ parâmetros (cl. 3.1, 4.3.5 a 4.3.8 e 5.1)
def test_contrato_cadastrado_com_nome_proprio():
    assert "055157-2025" in contratos_disponiveis()
    assert C.contrato["numero"] == "055157/2025" and C.contrato["hospital"] == "HOSPITAL SÃO MATEUS"
    assert C.contrato["hospital_curto"] == "São Mateus - Cirurgia Geral"
    assert C.contrato["prefixo_arquivos"] == "SaoMateus-CirurgiaGeral"
    assert "Edital de Credenciamento nº 08/2025" in C.contrato["linha_edital"]


def test_quatro_pacotes_com_os_valores_do_contrato():
    esperado = {1: ("04.07.03.003-4", 7923.90, 500, 7), 2: ("04.07.04.012-9", 4330.00, 300, 5),
                3: ("04.07.04.009-9", 6975.00, 220, 5), 4: ("04.07.04.010-2", 5630.00, 120, 5)}
    for pid, (sig, valor, ano, itens) in esperado.items():
        pac = C.pacotes[pid]
        assert (pac.sigtap_principal, pac.valor_total, pac.qtd_anual, pac.qtd_itens) == (sig, valor, ano, itens)
        assert round(sum(i.qtd_prevista * i.valor(REF) for i in pac.itens), 2) == valor
    assert {p.inicio for pac in C.pacotes.values() for it in pac.itens for p in it.precos} == {date(2025, 8, 25)}


def test_valor_total_da_clausula_5_1():
    """4 lotes R$ 7.471.050,00 + contingência de 10% R$ 747.105,00 = R$ 8.218.155,00."""
    lotes = round(sum(p.valor_total * p.qtd_anual for p in C.pacotes.values()), 2)
    assert lotes == 7471050.00
    assert round(lotes * 1.10, 2) == C.contrato["valor_total_cl_5_1"] == 8218155.00


def test_banco_proprio():
    outros = {banco.caminho_contrato(c) for c in ("054990-2025", "055041-2025", "055047-2025", "055050-2025",
                                                  "055052-2025", "055363-2025", "058167-2026")}
    assert banco.caminho_contrato("055157-2025") not in outros


# ------------------------------------------------------------------ casos de Julho/26
def test_casos_limpos_sem_apontamento():
    for pac in (COLE, UMB, UNI):
        assert regras(caso(pac)) == [], pac.nome


def test_oci_ausente_glosa_130():
    assert proposta(caso(docs={"risco_cirurgico": {"status": "ausente"}})).glosa == pytest.approx(130.00)


def test_oci_feita_fora_irregular_glosa_130():
    """M.N.D.C.L.: "Apresentou consulta cardiológica realizada em estabelecimento privado. Gera glosa de R$ 130,00"."""
    c = caso(docs={"risco_cirurgico": {"status": "irregular", "motivo_irregularidade": "consulta feita fora"}})
    assert proposta(c).glosa == pytest.approx(130.00)


def test_consultas_pos_ausentes_glosa_100_cada():
    assert proposta(caso(docs={"consulta_pos_1": {"status": "ausente"}})).glosa == pytest.approx(100.00)
    c = caso(docs={"consulta_pos_1": {"status": "ausente"}, "consulta_pos_2": {"status": "ausente"}})
    assert proposta(c).glosa == pytest.approx(200.00)
    assert proposta(caso(UMB, docs={"consulta_pos_1": {"status": "ausente"}})).glosa == pytest.approx(100.00)


def test_prazos_das_consultas_pos_so_alerta():
    """cl. 4.3.5.1.4: pós até 10 dias e pós do histopatológico até 30 dias após a cirurgia — só alerta."""
    c = caso(data_consulta_pos_1="2026-08-05", docs={"consulta_pos_1": {"data_documento": "2026-08-05"},
                                                     "consulta_pos_2": {"data_documento": "2026-08-25"}})
    r13 = [a for a in regras(c) if a.regra == "R13"]
    assert sorted(a.detalhe for a in r13) == ["consulta_pos_1", "consulta_pos_2"]
    assert {a.efeito for a in r13} == {"alerta"} and proposta(c).glosa == 0
    assert not [a for a in regras(caso(UMB, data_consulta_pos_1="2026-09-30")) if a.regra == "R13"]  # hérnia: sem prazo


def test_bilateral_feita_unilateral_glosa_1345():
    """C.M.D.O.P.: "serão pagos R$ 5.200,00 ... equivalente ao valor de Hernioplastia Inguinal Unilateral"."""
    c = caso(BIL, correcoes={"lateralidade": "direita"})
    assert [a.regra for a in regras(c) if a.efeito == "glosa_item"] == ["R26"]
    assert proposta(c).glosa == pytest.approx(1345.00)


def test_tela_com_lacre_paga_sem_lacre_glosa_125():
    """M.D.C.R.R.: "o respectivo lacre não foi apresentado. Gera glosa de R$ 125,00"."""
    r = proposta(caso(UNI, extras=[TELA | {"tem_justificativa": 1}]))
    assert (r.total_cobrado, r.glosa) == (pytest.approx(5755.00), 0)
    c = caso(UNI, extras=[TELA | {"tem_justificativa": 0}])
    r18 = [a for a in regras(c) if a.regra == "R18"]
    assert [a.mensagem for a in r18] == ["OPME (tela) cobrado sem o lacre."]
    assert proposta(c).glosa == pytest.approx(125.00)
    linhas = observacao.gerar(c, regras(c), {}, C).splitlines()
    assert "OPME (tela) cobrado sem o lacre, gerando glosa do valor (R$ 125,00)." in linhas


def test_extra_de_outros_contratos_continua_sem_justificativa():
    from nucleo.parametros import carregar as carregar_p
    v = carregar_p("055052-2025")
    assert not (v.regras.get("extras_sem_comprovante") or {})


def test_pediatrico_fora_do_objeto():
    """cl. 4.3.15.3: não fazem parte do objeto pacientes pediátricos → glosa total (R03)."""
    r = proposta(caso(data_nascimento=date(2012, 1, 1)))
    assert r.glosa_total


def test_prontuario_ausente_glosa_total():
    c = caso(docs={d.id: {"status": "ausente"} for d in C.documentos_do_pacote(1)})
    assert proposta(c).glosa_total


# ------------------------------------------------------------------ importação: tela e datas
def test_tela_separada_pela_sobra():
    cfg = UMB.excedente_como_extra
    assert excedente_extra({"valor": 4455.00}, UMB, REF) == pytest.approx(125.00)        # sem texto na OBSERVAÇÃO
    assert excedente_extra({"valor": 4330.00}, UMB, REF) is None
    assert excedente_extra({"valor": 8048.90}, COLE, REF) is None                        # colecistectomia: sem tela
    assert qtd_do_extra(125.00, cfg) == (1, True) and qtd_do_extra(250.00, BIL.excedente_como_extra) == (2, True)
    assert qtd_do_extra(180.00, cfg) == (1, False)


def test_previa_avisa_telas_acima_do_contrato_e_valor_que_nao_fecha():
    base = {"nome": "PACIENTE", "chave_sisreg": "1", "aih": "2", "data_consulta_pre": date(2026, 7, 7),
            "data_admissao": date(2026, 7, 19), "data_alta": date(2026, 7, 19), "data_consulta_pos_1": None,
            "observacao": None}
    linhas = [base | {"sigtap": "04.07.04.012-9", "procedimento": "HERNIA UMBILICAL", "valor": 4580.00},
              base | {"sigtap": "04.07.04.009-9", "procedimento": "HERNIA INGUINAL BILATERAL", "valor": 7225.00},
              base | {"sigtap": "04.07.04.010-2", "procedimento": "HERNIA INGUINAL/CRURAL UNILATERAL", "valor": 5810.00}]
    msgs_umb = [m for n, m in validar_linhas(linhas, C, hoje=HOJE, data_ref=REF)[0]]
    assert any("R$ 125,00 acima do pacote separados como OPME (tela) (qtd 1)" in m for m in msgs_umb)
    assert any("R$ 125,00 da sobra de R$ 250,00 acima do previsto no contrato (cl. 4.3.6.5): fica no valor do pacote"
               in m for m in msgs_umb)
    msgs_bil = [m for n, m in validar_linhas(linhas, C, hoje=HOJE, data_ref=REF)[1]]
    assert any("(qtd 2)" in m for m in msgs_bil) and not any("fica no valor do pacote" in m for m in msgs_bil)
    msgs_uni = [m for n, m in validar_linhas(linhas, C, hoje=HOJE, data_ref=REF)[2]]
    assert any("R$ 55,00 da sobra de R$ 180,00 acima do previsto no contrato (cl. 4.3.8.4)" in m for m in msgs_uni)


def test_duas_datas_sem_ano_na_consulta_pos():
    assert datas_da_consulta_pos("17/08;24/08", 2026) == (date(2026, 8, 17), date(2026, 8, 24))
    assert datas_da_consulta_pos("17/08;11/9/2026", 2026) == (date(2026, 8, 17), date(2026, 9, 11))
    assert datas_da_consulta_pos("17/08;24/08") is None       # sem ano em lugar nenhum: continua texto


def test_gravar_separa_a_tela_com_a_quantidade(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["RESUMO FATURAS CIRURGIAS HOSPITAL SÃO MATEUS CONTRATO Nº 055157/2025 -SES-DF / COMPETÊNCIA :07/2026"])
    ws.append(["Nº", "NOTA FISCAL", "NOME DO PACIENTE", "CODIGO SIGTAP", "Nº CHAVE", "Nº DA AIH",
               "DATA CONSULTA \nMEDICA PRÉ-CIRURGICA", "DATA DE \nADMISSÃO", "DATA DA  ALTA",
               "DATA CONSULTA PÓS \nOPERATÓRIA", "PROCEDIMENTO", "VALOR SIGTAP", "VALOR TOTAL", "OBSERVAÇÃO"])
    ws.append([1, None, "PACIENTE BILATERAL", 407040099, 11, "1", date(2026, 7, 7), date(2026, 7, 19),
               date(2026, 7, 19), "27/07;10/08", "HERNIA INGUINAL BILATERAL", "R$ 610,06", "R$ 7.225,00", None])
    ws.append([2, None, "PACIENTE COLECISTECTOMIA", 407030034, 22, "2", date(2026, 7, 7), date(2026, 7, 19),
               date(2026, 7, 19), "NÃO COMPARECEU", "COLECISTECTOMIA POR VIDEOLAPAROSCOPIA", "R$ 992,45",
               "R$ 7.923,90", None])
    arq = tmp_path / "entrada.xlsx"
    wb.save(arq)
    l = ler_planilha(str(arq))
    assert (l.cabecalho.contrato, l.cabecalho.rotulo) == ("055157/2025", "07/2026")
    assert l.linhas[0]["data_consulta_pos_1"] == date(2026, 7, 27)
    conn = banco.conectar(tmp_path / "x.db", "055157-2025")
    banco.sincronizar_parametros(conn, C)
    gravar(conn, l.cabecalho, l.linhas, C, "x.xlsx", None, None, None, 0)
    ats = {r["nome"]: r for r in conn.execute("SELECT * FROM atendimento")}
    assert ats["PACIENTE BILATERAL"]["valor_cobrado"] == 6975.00
    assert ats["PACIENTE COLECISTECTOMIA"]["valor_cobrado"] == 7923.90
    extras = [tuple(r) for r in conn.execute("SELECT tipo, qtd, valor_cobrado, tem_justificativa FROM item_extra")]
    assert extras == [("opme", 2, 250.00, 0)]


# ------------------------------------------------------------------ R30: extra acima do previsto (revisão v6, N.1)
def test_r30_tres_telas_na_bilateral_glosa_uma_mesmo_com_lacre():
    """Máximo 2 telas (cl. 4.3.7.4): 3 telas de R$ 125 com o lacre → glosa de 1 tela."""
    c = caso(BIL, extras=[{"id": 1, "tipo": "opme", "qtd": 3, "valor_cobrado": 375.00, "tem_justificativa": 1}])
    r30 = [a for a in regras(c) if a.regra == "R30"]
    assert [(a.efeito, a.valor_em_risco, a.qtd, a.item_sigtap) for a in r30] == [("glosa_item", 125.00, 1, "EXTRA-opme")]
    assert r30[0].mensagem == ("OPME (tela) cobrado R$ 375,00 (qtd 3), acima do previsto no contrato "
                               "(até 2 × R$ 125,00).")
    assert proposta(c).glosa == pytest.approx(125.00)
    linhas = observacao.gerar(c, regras(c), {}, C).splitlines()
    assert any(l.endswith("gerando glosa do valor (R$ 125,00).") and "R$ 375,00" in l for l in linhas)


def test_r30_sem_lacre_glosa_tudo_sem_contar_duas_vezes():
    """R18 glosa o que o contrato aceitaria (2 telas) e a R30 a tela a mais: total = o extra inteiro."""
    c = caso(BIL, extras=[{"id": 1, "tipo": "opme", "qtd": 3, "valor_cobrado": 375.00, "tem_justificativa": 0}])
    glosas = sorted((a.regra, a.valor_em_risco, a.qtd) for a in regras(c) if a.efeito == "glosa_item")
    assert glosas == [("R18", 250.00, 2), ("R30", 125.00, 1)]
    assert proposta(c).glosa == pytest.approx(375.00)


def test_r30_valor_que_nao_fecha_em_telas_glosa_a_diferenca():
    c = caso(UNI, extras=[{"id": 1, "tipo": "opme", "qtd": 1, "valor_cobrado": 200.00, "tem_justificativa": 1}])
    assert [(a.regra, a.valor_em_risco) for a in regras(c) if a.efeito == "glosa_item"] == [("R30", 75.00)]


def test_r30_dentro_do_teto_nao_aponta():
    for extra in (TELA | {"tem_justificativa": 1}, {"id": 1, "tipo": "opme", "qtd": 2, "valor_cobrado": 250.00,
                                                     "tem_justificativa": 1}):
        c = caso(BIL, extras=[extra])
        assert not [a for a in regras(c) if a.regra == "R30"]
        assert proposta(c).glosa == 0


def test_r30_importacao_deixa_no_pacote_o_que_passa_do_teto(tmp_path):
    """Umbilical (máximo 1 tela) cobrada com 3 telas: 1 tela vira extra, R$ 250,00 ficam no pacote e a R08 glosa."""
    from nucleo.calculo import separar_excedente, teto_do_extra
    assert separar_excedente(375.00, UMB.excedente_como_extra) == (125.00, 1)
    assert separar_excedente(300.00, BIL.excedente_como_extra) == (250.00, 2)
    # telas contadas pelo valor (Pedro, 11/12/2026): R$ 200 na bilateral = 2 telas mais baratas, sem glosa
    assert separar_excedente(200.00, BIL.excedente_como_extra) == (200.00, 2)
    assert separar_excedente(200.00, UMB.excedente_como_extra) == (125.00, 1)   # umbilical: no máximo 1
    assert teto_do_extra(BIL.excedente_como_extra, 2, 200.00) == (200.00, 2)   # 2 telas mais baratas: sem glosa
    assert teto_do_extra(None, 1, 999.00) is None
