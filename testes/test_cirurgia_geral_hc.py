"""Contrato 055147/2025 — HC Ceilândia, Cirurgia Geral (docs/plano_contrato_cirurgia_geral_hc.md).

Mesmo edital (08/2025), texto, pacotes e numeração de cláusulas do São Mateus - Cirurgia Geral (055157/2025), com
outras quantidades anuais. A planilha do HC traz a tela (OPME) numa linha própria, abaixo do pacote, com o SIGTAP dela;
o importador junta a linha ao paciente de cima. Dados fictícios.
"""
from datetime import date

import openpyxl
import pytest

from nucleo import banco, observacao
from nucleo.calculo import consolidar, montar_caso
from nucleo.importar import gravar, ler_planilha, sigtap_opme, validar_linhas
from nucleo.parametros import carregar, contratos_disponiveis
from nucleo.regras import Contexto, aplicar_regras
from nucleo.servico import decisoes_propostas

C = carregar("055147-2025")
SM = carregar("055157-2025")
COLE, UMB, BIL, UNI = (C.pacotes[i] for i in (1, 2, 3, 4))
HOJE = date(2026, 11, 27)
REF = date(2026, 7, 1)
TELA = {"id": 1, "tipo": "opme", "qtd": 1, "valor_cobrado": 102.00}
TITULOS = ["Nº", "NOME PACIENTE", "CÓDIGO SIGTAP", "Nº da Chave SISREG", "Nº da AIH",
           "Data Consulta Médica pré-cirúrgica", "Data de Admissão", "Data da Alta", "Data da Consulta Pós Operatória",
           "Procedimento", "Valor do Procedimento", "Observação"]
PROCEDIMENTOS = {"04.07.03.003-4": "COLECISTECTOMIA VIDEOLAPAROSCÓPICA", "04.07.04.012-9": "HERNIOPLASTIA UMBILICAL",
                 "04.07.04.009-9": "HERNIOPLASTIA INGUINAL BILATERAL",
                 "04.07.04.010-2": "HERNIOPLASTIA INGUINAL/CRURAL (UNILATERAL)"}


def caso(pac=COLE, docs=None, extras=None, **campos):
    d = {doc.id: {"status": "presente"} for doc in C.documentos_do_pacote(pac.id)}
    d["declaracao_obito"] = {"status": "nao_se_aplica"}
    datas = {"anamnese_pre": "2026-06-26", "descricao_cirurgica": "2026-07-22", "consulta_pos_1": "2026-08-01",
             "anatomopatologico": "2026-07-28", "consulta_pos_2": "2026-08-10"}
    for k, v in datas.items():
        if k in d:
            d[k]["data_documento"] = v
    for k, v in (docs or {}).items():
        d[k] = {**d.get(k, {}), **v}
    at = {"id": 1, "nome": "PACIENTE FICTICIO", "chave_sisreg": "123", "aih_planilha": "999",
          "valor_cobrado": pac.valor_total, "data_autorizacao": None, "data_consulta_pre": "2026-06-26",
          "data_admissao": "2026-07-22", "data_alta": "2026-07-23", "data_consulta_pos_1": "2026-08-01",
          "data_nascimento": date(1980, 1, 1), "risco_cardiologista": 1, "status": "conferido", "correcoes": {}}
    at.update(campos)
    return montar_caso(at, pac, d, {i.sigtap: i.qtd_prevista for i in pac.itens}, extras or [], REF)


def regras(c):
    return aplicar_regras(c, Contexto(C, HOJE, []))


def proposta(c):
    return consolidar(c, decisoes_propostas([a.__dict__ | {"chave": a.chave} for a in regras(c)]))


def planilha(tmp_path, linhas_pacientes, mesclar=True):
    """Planilha no formato do HC: 3 linhas de cabeçalho, títulos e pacientes; a tela na linha de baixo."""
    wb = openpyxl.Workbook()
    ws = wb.active
    for t in ("PLANILHA DE FATURAMENTO", "HOSPITAL DAS CLÍNICAS E PRONTO SOCORRO DE FRATURAS",
              "CIRURGIA GERAL CONTRATO Nº 0551472025 - JULHO 2026"):
        ws.append([t])
    ws.append(TITULOS)
    total = 0.0
    for n, (nome, sigtap, valor, telas) in enumerate(linhas_pacientes, start=1):
        r = ws.max_row + 1
        ws.append([n, nome, sigtap, 1000 + n, f"53265001{n:04d}-0", date(2026, 6, 26), date(2026, 7, 1),
                   date(2026, 7, 2), date(2026, 7, 10), PROCEDIMENTOS[sigtap], valor, None])
        total += valor
        for sig_tela, valor_tela in telas:
            ws.append([None, None if mesclar else nome, sig_tela, None, None, None, None, None, None,
                       "01 - TELA INORGANICA DE POLIPROPILENO", valor_tela, None])
            total += valor_tela
        if telas and mesclar:
            for c in "ABDEFGHIL":
                ws.merge_cells(f"{c}{r}:{c}{r + len(telas)}")
    ws.append([None] * 9 + ["TOTAL GERAL:", round(total, 2), None])
    arq = tmp_path / "entrada.xlsx"
    wb.save(arq)
    return arq


# ------------------------------------------------------------------ parâmetros (cl. 3.1, 4.3.5 a 4.3.8 e 5.1)
def test_contrato_cadastrado_com_nome_proprio():
    assert "055147-2025" in contratos_disponiveis()
    assert C.contrato["numero"] == "055147/2025"
    assert C.contrato["hospital"] == "HOSPITAL DAS CLINICAS E PRONTO SOCORRO DE FRATURAS DE CEILANDIA LTDA"
    assert C.contrato["hospital_curto"] == "HC Ceilândia - Cirurgia Geral"
    assert C.contrato["prefixo_arquivos"] == "HCCeilandia-CirurgiaGeral"
    assert C.contrato["linha_edital"] == "Edital de Credenciamento nº 08/2025 - Contrato Nº 055147/2025"


def test_quatro_pacotes_com_valores_e_quantidades_do_contrato():
    esperado = {1: ("04.07.03.003-4", 7923.90, 184, 7), 2: ("04.07.04.012-9", 4330.00, 60, 5),
                3: ("04.07.04.009-9", 6975.00, 37, 5), 4: ("04.07.04.010-2", 5630.00, 26, 5)}
    for pid, (sig, valor, ano, itens) in esperado.items():
        pac = C.pacotes[pid]
        assert (pac.sigtap_principal, pac.valor_total, pac.qtd_anual, pac.qtd_itens) == (sig, valor, ano, itens)
        assert round(sum(i.qtd_prevista * i.valor(REF) for i in pac.itens), 2) == valor
    assert {p.inicio for pac in C.pacotes.values() for it in pac.itens for p in it.precos} == {date(2025, 8, 21)}


def test_valor_total_da_clausula_5_1():
    """4 lotes R$ 2.122.252,60 + contingência de 10% R$ 212.225,26 = R$ 2.334.477,86."""
    lotes = round(sum(p.valor_total * p.qtd_anual for p in C.pacotes.values()), 2)
    assert lotes == 2122252.60
    assert round(lotes * 1.10, 2) == C.contrato["valor_total_cl_5_1"] == 2334477.86


def test_mesmo_texto_do_sao_mateus():
    """Mesmo edital: pacotes, prazos, IMR, documentos, frases e cláusulas iguais aos do São Mateus - Cirurgia Geral."""
    for pid, pac in C.pacotes.items():
        sm = SM.pacotes[pid]
        assert [(i.sigtap, i.qtd_prevista, i.precos[0].valor, i.documentos, i.base) for i in pac.itens] == \
               [(i.sigtap, i.qtd_prevista, i.precos[0].valor, i.documentos, i.base) for i in sm.itens]
        for campo in ("valor_total", "tem_oci", "consulta_apos_resultado", "prazo_consulta_pos", "variante_unilateral",
                      "palavras_itens", "itens_no_procedimento"):
            assert getattr(pac, campo) == getattr(sm, campo), (pid, campo)
        sem_lista = {k: v for k, v in (pac.excedente_como_extra or {}).items() if k != "sigtaps"}
        assert sem_lista == (sm.excedente_como_extra or {}), pid
    assert C.prazos == SM.prazos and C.imr == SM.imr and C.regras == SM.regras
    assert [(d.id, d.escopo, d.efeito, d.clausula, d.pacotes) for d in C.documentos.values()] == \
           [(d.id, d.escopo, d.efeito, d.clausula, d.pacotes) for d in SM.documentos.values()]
    assert C.frases == SM.frases


def test_lista_das_telas_do_contrato():
    """cl. 4.3.6.5, 4.3.7.4 e 4.3.8.4: duplo, grande e média. A pequena (057-1) não está, mas é aceita com aviso."""
    for pac in (UMB, BIL, UNI):
        assert pac.excedente_como_extra["sigtaps"] == ["07.02.05.054-7", "07.02.05.055-5", "07.02.05.056-3"]
    assert (UMB.excedente_como_extra["max_qtd"], BIL.excedente_como_extra["max_qtd"],
            UNI.excedente_como_extra["max_qtd"]) == (1, 2, 1)


def test_banco_proprio_diferente_do_vascular_do_mesmo_hospital():
    outros = {banco.caminho_contrato(c) for c in contratos_disponiveis() if c != "055147-2025"}
    assert len(outros) == len(contratos_disponiveis()) - 1 and banco.caminho_contrato("055147-2025") not in outros
    assert carregar("055052-2025").contrato["hospital"] == C.contrato["hospital"]


# ------------------------------------------------------------------ tela em linha própria (importação)
def test_sigtap_de_opme():
    assert sigtap_opme("07.02.05.057-1") == "07.02.05.057-1"
    assert sigtap_opme(702050571) == "07.02.05.057-1"
    assert sigtap_opme("04.07.04.010-2") is None and sigtap_opme(None) is None and sigtap_opme("TOTAL") is None


def test_tela_na_linha_de_baixo_vira_opme(tmp_path):
    """Julho/26: "04.07.04.010-2 ... 5.630,00" e, na linha de baixo (células mescladas), "07.02.05.057-1 TELA ...
    PEQUENA 102,00"."""
    arq = planilha(tmp_path, [("PACIENTE UNILATERAL", "04.07.04.010-2", 5630.00, [("07.02.05.057-1", 102.00)]),
                              ("PACIENTE COLECISTECTOMIA", "04.07.03.003-4", 7923.90, [])])
    l = ler_planilha(str(arq))
    assert (l.cabecalho.contrato, l.cabecalho.rotulo, len(l.linhas)) == ("055147/2025", "07/2026", 2)
    uni = l.linhas[0]
    assert uni["valor"] == 5732.00 and "07.02.05.057-1 01 - TELA" in uni["procedimento"]
    assert l.total_declarado == pytest.approx(13655.90) == round(sum(x["valor"] for x in l.linhas), 2)
    assert l.avisos == ["OPME 07.02.05.057-1 (R$ 102,00) da linha 6 somada ao paciente de cima (PACIENTE UNILATERAL)."]
    probs = validar_linhas(l.linhas, C, hoje=HOJE, data_ref=REF)
    assert not [m for pr in probs for n, m in pr if n == "erro"]
    assert [m for n, m in probs[0]] == [
        "R$ 102,00 acima do pacote separados como OPME (tela) (qtd 1), previsto até 1 × R$ 125,00: confira o lacre (R18)",
        "Tela 07.02.05.057-1 não está na lista do contrato (cl. 4.3.8.4: 07.02.05.054-7, 07.02.05.055-5, "
        "07.02.05.056-3): confira"]
    conn = banco.conectar(tmp_path / "x.db", "055147-2025")
    banco.sincronizar_parametros(conn, C)
    gravar(conn, l.cabecalho, l.linhas, C, "x.xlsx", l.total_declarado, None, None, 0)
    ats = {r["nome"]: r for r in conn.execute("SELECT * FROM atendimento")}
    assert ats["PACIENTE UNILATERAL"]["valor_cobrado"] == 5630.00
    assert ats["PACIENTE COLECISTECTOMIA"]["valor_cobrado"] == 7923.90
    extras = [tuple(r) for r in conn.execute("SELECT atendimento_id, tipo, qtd, valor_cobrado, tem_justificativa"
                                             " FROM item_extra")]
    assert extras == [(ats["PACIENTE UNILATERAL"]["id"], "opme", 1, 102.00, 0)]


def test_tela_da_lista_nao_avisa_e_nome_repetido_tambem_junta(tmp_path):
    """Sem mesclar (o nome repetido na linha da tela) dá o mesmo; tela média (056-3) não tem aviso de lista."""
    arq = planilha(tmp_path, [("PACIENTE BILATERAL", "04.07.04.009-9", 6975.00,
                               [("07.02.05.056-3", 125.00), ("07.02.05.056-3", 125.00)])], mesclar=False)
    l = ler_planilha(str(arq))
    assert len(l.linhas) == 1 and l.linhas[0]["valor"] == 7225.00 and len(l.avisos) == 2
    msgs = [m for n, m in validar_linhas(l.linhas, C, hoje=HOJE, data_ref=REF)[0]]
    assert msgs == ["R$ 250,00 acima do pacote separados como OPME (tela) (qtd 2), previsto até 2 × R$ 125,00: "
                    "confira o lacre (R18)"]


def test_tela_na_colecistectomia_avisa(tmp_path):
    arq = planilha(tmp_path, [("PACIENTE COLECISTECTOMIA", "04.07.03.003-4", 7923.90, [("07.02.05.057-1", 102.00)])])
    l = ler_planilha(str(arq))
    msgs = [m for n, m in validar_linhas(l.linhas, C, hoje=HOJE, data_ref=REF)[0]]
    assert "OPME 07.02.05.057-1 cobrada num pacote sem OPME prevista no contrato (R08)" in msgs
    assert any("Valor diferente do pacote" in m for m in msgs)


def test_linha_sem_nome_e_sem_opme_continua_sendo_o_total(tmp_path):
    """Só SIGTAP do grupo 07 junta: sem SIGTAP (o TOTAL) ou com SIGTAP de outro grupo, como antes."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["CIRURGIA GERAL CONTRATO Nº 0551472025 - JULHO 2026"])
    ws.append(TITULOS)
    ws.append([1, "PACIENTE", "04.07.03.003-4", 1, "2", date(2026, 6, 26), date(2026, 7, 1), date(2026, 7, 2), None,
               "COLECISTECTOMIA", 7923.90, None])
    ws.append([None, None, "02.03.02.003-0", None, None, None, None, None, None, "ANATOMOPATOLOGICO", 40.78, None])
    ws.append([None] * 9 + ["TOTAL GERAL:", 7923.90, None])
    arq = tmp_path / "e.xlsx"
    wb.save(arq)
    l = ler_planilha(str(arq))
    assert len(l.linhas) == 1 and l.linhas[0]["valor"] == 7923.90 and l.total_declarado == 7923.90 and not l.avisos


# ------------------------------------------------------------------ cálculo (casos de Julho/26)
def test_casos_limpos_sem_apontamento():
    for pac in (COLE, UMB, UNI):
        assert regras(caso(pac)) == [], pac.nome


def test_risco_sem_cardiologista_glosa_130():
    """"não encaminhou Risco cirurgico realizado por cardiologista" (R10); teleconsulta com cardiologista é aceita."""
    c = caso(risco_cardiologista=0)
    assert [a.regra for a in regras(c) if a.efeito == "glosa_item"] == ["R10"]
    assert proposta(c).glosa == pytest.approx(130.00)
    assert "O Risco Cirúrgico não foi realizado por médico com especialidade em cardiologia" in \
        observacao.gerar(c, regras(c), {}, C)


def test_colecistectomia_270_78_e_370_78():
    """Julho/26: sem cardiologista + sem AP + sem a 2ª pós = R$ 270,78; sem nenhuma pós = R$ 370,78."""
    c = caso(risco_cardiologista=0, docs={"anatomopatologico": {"status": "ausente"},
                                          "consulta_pos_2": {"status": "ausente"}})
    assert proposta(c).glosa == pytest.approx(270.78)
    c = caso(risco_cardiologista=0, docs={"anatomopatologico": {"status": "ausente"},
                                          "consulta_pos_1": {"status": "ausente"},
                                          "consulta_pos_2": {"status": "ausente"}})
    assert proposta(c).glosa == pytest.approx(370.78)


def test_hernia_sem_pos_glosa_100_e_tela_com_lacre_paga():
    """Julho/26 R.N.N.D.S.: unilateral R$ 5.630 + tela R$ 102 (com lacre), sem a pós: glosa R$ 100, aprovado R$ 5.632."""
    r = proposta(caso(UNI, docs={"consulta_pos_1": {"status": "ausente"}}, extras=[TELA | {"tem_justificativa": 1}]))
    assert (r.total_cobrado, r.glosa, r.aprovado) == (pytest.approx(5732.00), pytest.approx(100.00),
                                                      pytest.approx(5632.00))


def test_tela_sem_lacre_glosa_102():
    c = caso(UNI, extras=[TELA | {"tem_justificativa": 0}])
    assert [(a.regra, a.valor_em_risco) for a in regras(c) if a.efeito == "glosa_item"] == [("R18", 102.00)]
    assert proposta(c).glosa == pytest.approx(102.00)


def test_prazo_da_pos_so_alerta():
    """Julho/26: "A primeira consulta pós-operatória ultrapassou o prazo de 10 dias" — sem glosa."""
    c = caso(data_consulta_pos_1="2026-08-15", docs={"consulta_pos_1": {"data_documento": "2026-08-15"}})
    r13 = [a for a in regras(c) if a.regra == "R13"]
    assert [a.efeito for a in r13] == ["alerta"] and proposta(c).glosa == 0


def test_pediatrico_fora_do_objeto():
    """cl. 4.3.15.3 → glosa total (R03)."""
    assert proposta(caso(data_nascimento=date(2012, 1, 1))).glosa_total
