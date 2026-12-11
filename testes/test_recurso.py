"""Recurso de glosa (Pedro, 11/12/2026): migração 11, importação dos dois formatos, análise pelos documentos, IMR do
recurso, ressarcimento, travas, planilha e relatório do SEI.

Referência: Lago Sul - Cirurgia Geral (055569/2026), julho/26 — planilha dos auditores e SEI 221673229:
recursado R$ 8.346,24; glosa mantida R$ 381,56; aprovado R$ 7.964,68; IMR 1% = R$ 79,65; a pagar R$ 7.885,03.
"""
import io
import json
import os
import re
import sqlite3
from pathlib import Path

import openpyxl
import pytest

from nucleo import banco, recurso, relatorio, saida_recurso, servico
from testes.recurso_lagosul import ARQUIVO_RECURSO, HOJE, P, PACIENTES, montar

JUSTIF = "Segue as documentações conforme solicitadas, Consulta pós ok com carimbo e assinatura do medico."


# ------------------------------------------------------------------ planilhas sintéticas do hospital
def planilha_lagosul(linhas: list[tuple], rodape: bool = True) -> io.BytesIO:
    """Formato Lago Sul jul/26: título em 2 linhas, títulos na 3ª, VALOR GLOSADO, JUSTIFICATIVAS e rodapé
    "Valor do recurso" (que é o glosado total, não o recursado)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["HOSPITAL LAGO SUL S/A"])
    ws.append(["CIRURGIA GERAL- CONTRATO Nº 055569/2026 -JULHO 2026"])
    ws.append(["Nº", "INICIAIS", "NÚMERO AIH", "CHAVE SISREG", "PROCEDIMENTO", "DATA DA ADMISSÃO", "DATA ALTA",
               "VALOR EMPRESA", "VALOR GLOSADO", "VALOR TÉCNICO APROVADO", "JUSTIFICATIVAS "])
    for n, (ini, glosado, justif) in enumerate(linhas, start=1):
        _, chave, aih, adm, _ = PACIENTES[ini]
        ws.append([n, ini, aih, chave, "COLECISTECTOMIA VIDEOLAPAROSCÓPICA", adm, adm, 7864.68, glosado,
                   7864.68 - glosado, justif])
    if rodape:
        ws.append([None, None, None, None, "Valor do recurso", None, None, None, 10031.70])
        ws.append(["Transcrito do PDF (nota sem chave nem AIH: fica fora)"])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def planilha_saomateus(linhas: list[tuple]) -> io.BytesIO:
    """Formato São Mateus - Cirurgia Geral jun/26: título na 1ª linha, títulos na 2ª, "Valor do recurso" em texto
    ("R$ 130,00") e linha TOTAL no fim."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["RESUMO FATURAS CIRURGIAS "])
    ws.append(["Nº", "NOTA FISCAL", "NOME DO PACIENTE", "CODIGO SIGTAP", "Nº CHAVE", "Nº DA AIH",
               "DATA CONSULTA MEDICA PRÉ-OPERATORIA", "DATA DE ADMISSÃO", "DATA DA ALTA",
               "DATA CONSULTA PÓS OPERATÓRIA", "PROCEDIMENTO", "Valor do recurso", "OBSERVAÇÃO"])
    for n, (nome, chave, aih, valor, obs) in enumerate(linhas, start=1):
        ws.append([str(n), None, nome, "407030034", chave, aih, None, None, None, None, "COLECISTECTOMIA-VIDEO",
                   valor, obs])
    ws.append([None] * 13)
    ws.append([None, None, "TOTAL", None, None, None, None, None, None, None, None, "R$ 65.740,87", None])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


LINHAS_LAGOSUL = [("A.S.T.", 140.78, JUSTIF), ("K.F.D.A.", 100, JUSTIF), ("M.D.F.N.", 100, JUSTIF),
                  ("S.F.A.", 140.78, JUSTIF),
                  ("S.F.F.", 7864.68, "Segue as documentações conforme solicitadas,Boletim correto do paciente.")]


def abrir_e_importar(conn, cid, linhas=LINHAS_LAGOSUL, pct_regular=0.01, **kw):
    rid = recurso.abrir(conn, cid, P, numero="1823/2026", imr_percentual_regular=pct_regular, **kw)
    leitura = recurso.ler_planilha(planilha_lagosul(linhas), "recurso.xlsx")
    casados = recurso.casar(conn, cid, P, leitura)
    recurso.importar(conn, rid, P, casados, "recurso.xlsx")
    return rid


def por_iniciais(conn, rid) -> dict[str, dict]:
    out = {}
    for rp in recurso.pacientes(conn, rid):
        ini = next(k for k, v in PACIENTES.items() if v[0] == rp["at_nome"])
        out[ini] = rp
    return out


def analisar_como_os_auditores(conn, rid):
    """O que chegou no recurso (SEI 221673229): A.S.T. a 2ª consulta pós; S.F.F. o boletim correto. Os outros
    reenviaram documentos que não mudam a glosa."""
    rps = por_iniciais(conn, rid)
    recurso.salvar_documentos(conn, rps["A.S.T."]["id"], {"consulta_pos_2": {"status": "presente",
                                                                            "data_documento": "2026-08-06"}})
    recurso.salvar_documentos(conn, rps["S.F.F."]["id"], {"boletim_anestesico": {"status": "presente"}})
    for rp in rps.values():
        recurso.salvar_paciente(conn, rp["id"], {"status": "conferido"})
    return rps


@pytest.fixture
def lagosul():
    conn, cid = montar()
    return conn, cid


@pytest.fixture
def lagosul_analisado(lagosul):
    conn, cid = lagosul
    rid = abrir_e_importar(conn, cid)
    analisar_como_os_auditores(conn, rid)
    return conn, cid, rid


# ------------------------------------------------------------------ migração 11
def _banco_na_10(caminho: Path) -> None:
    c = sqlite3.connect(caminho)
    c.executescript(banco.ESQUEMA)
    for v, _, comandos in banco.MIGRACOES:
        if v <= 10:
            for sql in comandos:
                c.execute(sql)
    c.execute("PRAGMA user_version = 10")
    c.execute("INSERT INTO competencia (mes, ano, rotulo, status, criado_em) VALUES (7, 2026, '07/2026', 'fechada', 'x')")
    c.commit()
    c.close()


def test_migracao_11_so_acrescenta(tmp_path):
    caminho = tmp_path / "v10.db"
    _banco_na_10(caminho)
    antes = sqlite3.connect(caminho).execute("SELECT * FROM competencia").fetchall()
    conn = banco.conectar(caminho)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 11 == banco.VERSAO_ATUAL
    depois = conn.execute("SELECT * FROM competencia").fetchall()
    assert [tuple(r)[:len(antes[0])] for r in depois] == antes                   # nada muda nos dados
    assert dict(depois[0])["imr_percentual_fechamento"] is None                  # colunas novas vazias
    tabelas = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"recurso", "recurso_paciente", "recurso_documento", "recurso_decisao"} <= tabelas


def test_codigo_antigo_abre_o_banco_na_11(tmp_path):
    """O auditor que ainda não atualizou (ou volta uma versão) abre o banco na 11: o esquema da 10 é IF NOT EXISTS
    e as migrações até a 10 já passaram; a versão fica 11 e os dados ficam."""
    caminho = tmp_path / "v11.db"
    conn = banco.conectar(caminho)
    conn.execute("INSERT INTO competencia (mes, ano, rotulo, status, criado_em) VALUES (7, 2026, '07/2026', 'aberta', 'x')")
    conn.commit()
    conn.close()
    c = sqlite3.connect(caminho)
    c.executescript(banco.ESQUEMA)                       # o que o conectar antigo faz quando a versão difere
    versao = c.execute("PRAGMA user_version").fetchone()[0] or 1
    for v, _, comandos in banco.MIGRACOES[:-1]:          # migrações que o código antigo conhece (até a 10)
        assert v <= versao                               # nenhuma roda de novo
    assert c.execute("PRAGMA user_version").fetchone()[0] == 11
    assert c.execute("SELECT COUNT(*) FROM competencia").fetchone()[0] == 1


def test_recurso_some_com_a_competencia_por_cascata():
    conn = banco.conectar(":memory:")
    conn.execute("INSERT INTO competencia (mes, ano, rotulo, status, criado_em) VALUES (7, 2026, '07/2026', 'aberta', 'x')")
    conn.execute("INSERT INTO recurso (competencia_id, situacao, imr_percentual_regular, aprovado_regular, criado_em)"
                 " VALUES (1, 'aberto', 0, 0, 'x')")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE recurso SET situacao='outra'")
    conn.execute("DELETE FROM competencia")
    assert conn.execute("SELECT COUNT(*) FROM recurso").fetchone()[0] == 0


# ------------------------------------------------------------------ fechamento grava o IMR; reabertura travada
def test_fechamento_grava_o_imr_e_o_aprovado(lagosul):
    conn, cid = lagosul
    c = servico.competencia(conn, cid)
    imr = servico.calcular_imr(conn, cid, P)
    assert c["imr_percentual_fechamento"] == imr.percentual
    assert c["aprovado_fechamento"] == pytest.approx(imr.aprovado)
    assert recurso.base_regular(conn, cid, P) == (imr.percentual, pytest.approx(imr.aprovado), True)


def test_competencia_fechada_antes_da_migracao_usa_o_imr_recalculado(lagosul):
    conn, cid = lagosul
    conn.execute("UPDATE competencia SET imr_percentual_fechamento=NULL, aprovado_fechamento=NULL")
    pct, aprov, gravado = recurso.base_regular(conn, cid, P)
    assert not gravado and pct == servico.calcular_imr(conn, cid, P).percentual


def test_so_abre_recurso_em_competencia_fechada_e_uma_vez(lagosul):
    conn, cid = montar(fechar=False)
    with pytest.raises(ValueError, match="fechada"):
        recurso.abrir(conn, cid, P)
    conn, cid = lagosul
    recurso.abrir(conn, cid, P)
    with pytest.raises(ValueError, match="já tem recurso"):
        recurso.abrir(conn, cid, P)


def test_competencia_com_recurso_nao_reabre(lagosul):
    conn, cid = lagosul
    recurso.abrir(conn, cid, P)
    with pytest.raises(ValueError, match="recurso de glosa"):
        servico.reabrir_competencia(conn, cid, "hospital reenviou o laudo")
    assert servico.competencia(conn, cid)["status"] == "fechada"


# ------------------------------------------------------------------ importação
def test_le_o_formato_lago_sul_sem_o_rodape():
    leitura = recurso.ler_planilha(planilha_lagosul(LINHAS_LAGOSUL), "x.xlsx")
    assert leitura.formato == "lista de glosados"
    assert [l.iniciais for l in leitura.linhas] == [l[0] for l in LINHAS_LAGOSUL]   # rodapé e nota ficam fora
    assert leitura.linhas[0].valor_pedido == 140.78 and leitura.linhas[0].chave == "10001"


def test_glosa_aceita_entra_como_nao_recorre(lagosul):
    conn, cid = lagosul
    linhas = [*LINHAS_LAGOSUL[:1], ("K.F.D.A.", 100, "Glosa aceita, paciente não retornou a consulta pôs."),
              *LINHAS_LAGOSUL[2:]]
    rid = abrir_e_importar(conn, cid, linhas)
    rps = por_iniciais(conn, rid)
    assert rps["K.F.D.A."]["recorre"] == 0 and rps["A.S.T."]["recorre"] == 1
    assert rps["A.S.T."]["glosa_regular"] == 140.78
    assert "anatomopatológico" in rps["A.S.T."]["analise_inicial"]
    assert rps["A.S.T."]["justificativa_hospital"] == JUSTIF


def test_casamento_pela_aih_sem_traco_e_alerta_de_glosa_diferente(lagosul):
    conn, cid = lagosul
    leitura = recurso.ler_planilha(planilha_lagosul([("S.F.A.", 100, JUSTIF)]), "x.xlsx")
    leitura.linhas[0].chave = "000"
    leitura.linhas[0].aih = "9000000000044"          # como a de J.B.R. no PDF: AIH sem o traço
    c, = recurso.casar(conn, cid, P, leitura)
    assert c.como == "AIH" and not c.erros
    assert any("informa glosa de R$ 100,00" in a for a in c.alertas)


def test_formato_sao_mateus_valor_em_texto_e_paciente_que_nao_existe(lagosul):
    conn, cid = lagosul
    nome, chave, aih, _, _ = PACIENTES["M.D.F.N."]
    arq = planilha_saomateus([(nome, chave, aih, "R$ 130,00", "Ficha Pré Anestesica."),
                              ("FULANO DE TAL", "55555", "532650000000-1", "R$ 100,00", "OCI")])
    leitura = recurso.ler_planilha(arq, "resumo_faturas_c.geral_hsm_062026_1.xlsx")
    assert leitura.formato == "valor do recurso" and len(leitura.linhas) == 2      # a linha TOTAL fica fora
    assert leitura.linhas[0].valor_recurso == 130.0 and leitura.linhas[0].justificativa == "Ficha Pré Anestesica."
    ok, ruim = recurso.casar(conn, cid, P, leitura)
    assert ok.como == "chave" and any("maior que a glosa" in a for a in ok.alertas)   # pede 130, glosa 100
    assert ruim.erros and "não está na competência" in ruim.erros[0]
    rid = recurso.abrir(conn, cid, P)
    with pytest.raises(ValueError, match="erros"):
        recurso.importar(conn, rid, P, [ok, ruim], "x.xlsx")
    recurso.importar(conn, rid, P, [ok], "x.xlsx")
    rp, = recurso.pacientes(conn, rid)
    assert rp["valor_recursado"] == 130.0 and rp["glosa_regular"] == 100.0
    # o aprovado do recurso nunca passa da glosa original
    recurso.salvar_documentos(conn, rp["id"], {"pre_anestesica": {"status": "presente"}})
    l, = recurso.analise(conn, rid, P, HOJE).linhas
    assert (l.revertido, l.mantida) == (100.0, 30.0)
    assert any("maior que a glosa original" in a for a in l.avisos)


@pytest.mark.skipif(not os.environ.get("FISCALIZACAO_GABARITO_CIRURGIA_GERAL_LAGOSUL"),
                    reason="gabarito do Lago Sul - Cirurgia Geral fora desta máquina")
def test_gabarito_planilha_do_hospital_transcrita_do_pdf(lagosul):
    """A entrada real (21 glosados, 5 recorrem). A competência sintética só tem os 5: os outros 16 dizem "Glosa
    aceita" e ficariam como erro aqui (não estão na competência de teste)."""
    arq = Path(os.environ["FISCALIZACAO_GABARITO_CIRURGIA_GERAL_LAGOSUL"]) / ARQUIVO_RECURSO
    leitura = recurso.ler_planilha(arq)
    assert len(leitura.linhas) == 21 and leitura.formato == "lista de glosados"
    assert round(sum(l.valor_glosado for l in leitura.linhas), 2) == 10031.70
    recorrem = [l for l in leitura.linhas if not l.aceita_glosa]
    assert sorted(l.iniciais for l in recorrem) == sorted(PACIENTES)
    assert round(sum(l.valor_pedido for l in recorrem), 2) == 8346.24
    conn, cid = lagosul
    leitura.linhas = recorrem
    casados = recurso.casar(conn, cid, P, leitura)
    # a competência de teste tem chaves e AIHs fictícias: os pacientes reais casam pelas iniciais, com o aviso
    assert all(c.como == "iniciais" and not c.erros for c in casados)
    assert all(len(c.alertas) == 1 and "achado pelas iniciais" in c.alertas[0] for c in casados)


# ------------------------------------------------------------------ análise: o recurso do Lago Sul, julho/26
def test_lagosul_valores_do_recurso(lagosul_analisado):
    conn, cid, rid = lagosul_analisado
    a = recurso.analise(conn, rid, P, HOJE)
    linhas = {l.iniciais: l for l in a.linhas}
    esperado = {   # (glosado inicial, recursado, mantido, aprovado) — planilha dos auditores
        "A.S.T.": (140.78, 140.78, 40.78, 100.00), "K.F.D.A.": (100.00, 100.00, 100.00, 0.0),
        "M.D.F.N.": (100.00, 100.00, 100.00, 0.0), "S.F.A.": (140.78, 140.78, 140.78, 0.0),
        "S.F.F.": (7864.68, 7864.68, 0.0, 7864.68)}
    for ini, (o, p_, q, r) in esperado.items():
        l = linhas[ini]
        assert (l.glosa_regular, l.valor_recursado, l.mantida, l.revertido) == (o, p_, q, r), ini
    assert (a.recursado, a.glosado_inicial, a.mantida, a.aprovado) == (8346.24, 8346.24, 381.56, 7964.68)
    assert a.percentual == 0.01 and a.desconto == 79.65 and a.a_pagar == 7885.03
    assert a.ressarcimento == 0.0 and a.pendencias == []
    # decisão regular reaproveitada onde o apontamento é o mesmo (anatomopatológico de A.S.T.)
    origens = {d.ap.chave: d.origem for d in linhas["A.S.T."].decisoes}
    assert origens["R05|02.03.02.003-0|"] == "regular"
    assert "R05|03.01.01.007-2|" not in origens                               # consulta chegou: some o apontamento


def test_lagosul_texto_do_recurso_em_tres_partes(lagosul_analisado):
    conn, cid, rid = lagosul_analisado
    linhas = {l.iniciais: l for l in recurso.analise(conn, rid, P, HOJE).linhas}
    ast = linhas["A.S.T."].observacao.split("\n")
    assert ast[0].startswith("Análise Técnica Inicial: ") and ast[1] == f"Recurso de Glosa: {JUSTIF}"
    assert ast[2].startswith("Análise Técnica do Recurso de Glosa: ")
    assert "(06/08/2026): glosa revertida (R$ 100,00)" in ast[2]
    assert "anatomopatológico (histopatológico) (Mantida glosa no valor de R$ 40,78)" in ast[2]
    assert "Não enviada a pré-anestésica (Mantida glosa no valor de R$ 100,00)" in linhas["M.D.F.N."].rascunho
    assert "boletim anestésico" in linhas["S.F.F."].rascunho and "glosa revertida (R$ 7.864,68)" in \
        linhas["S.F.F."].rascunho


def test_glosa_total_revertida_volta_ao_imr(lagosul_analisado):
    conn, cid, rid = lagosul_analisado
    regular = servico.calcular_imr(conn, cid, P)
    assert regular.indicadores[0].denominador == 4 and "1 paciente com glosa total" in regular.indicadores[0].memoria
    a = recurso.analise(conn, rid, P, HOJE)
    assert a.imr.indicadores[0].denominador == 5                                 # S.F.F. voltou
    assert (a.imr.indicadores[2].numerador, a.imr.indicadores[2].denominador) == (30, 35)   # 85,71% → 1%


def test_ressarcimento_de_imr_so_quando_o_percentual_cai(lagosul):
    conn, cid = lagosul
    rid = abrir_e_importar(conn, cid, pct_regular=0.02, aprovado_regular=98166.00)
    analisar_como_os_auditores(conn, rid)
    a = recurso.analise(conn, rid, P, HOJE)
    assert a.percentual == 0.01
    assert a.ressarcimento == 981.66                                             # (2% − 1%) × 98.166,00 (HUEB jul/26)
    assert a.a_pagar == round(7885.03 + 981.66, 2)
    conn.execute("UPDATE recurso SET imr_percentual_regular=0.005")
    assert recurso.analise(conn, rid, P, HOJE).ressarcimento == 0.0               # % subiu: nada a ressarcir


def test_glosa_mantida_nunca_passa_da_original(lagosul):
    conn, cid = lagosul
    rid = abrir_e_importar(conn, cid, [("K.F.D.A.", 100, JUSTIF)])
    rp, = recurso.pacientes(conn, rid)
    # no recurso o auditor vê também o anatomopatológico ausente: daria R$ 140,78, mais que os R$ 100,00 originais
    recurso.salvar_documentos(conn, rp["id"], {"anatomopatologico": {"status": "ausente"}})
    l, = recurso.analise(conn, rid, P, HOJE).linhas
    assert l.resultado.glosa == 140.78 and l.glosa_recalculada == 100.0 and (l.mantida, l.revertido) == (100.0, 0.0)
    assert any("não aumenta glosa" in a for a in l.avisos)


def test_decisao_no_recurso_e_documento_igual_ao_regular_nao_fica_gravado(lagosul):
    conn, cid = lagosul
    rid = abrir_e_importar(conn, cid, [("M.D.F.N.", 100, JUSTIF)])
    rp, = recurso.pacientes(conn, rid)
    l, = recurso.analise(conn, rid, P, HOJE).linhas
    ap = next(d.ap for d in l.decisoes if d.ap.regra == "R05")
    with pytest.raises(ValueError, match="Justificativa"):
        recurso.decidir(conn, rp["id"], ap, "aceitar")
    recurso.decidir(conn, rp["id"], ap, "aceitar", justificativa="pré-anestésica no prontuário do recurso")
    l, = recurso.analise(conn, rid, P, HOJE).linhas
    assert (l.mantida, l.revertido) == (0.0, 100.0)
    assert next(d for d in l.decisoes if d.ap.regra == "R05").origem == "recurso"
    recurso.desfazer_decisao(conn, rp["id"], ap.chave)
    assert recurso.analise(conn, rid, P, HOJE).linhas[0].revertido == 0.0
    # documento marcado igual ao regular sai da tabela do recurso
    reg = banco.linha(conn, "SELECT * FROM verificacao_documento WHERE atendimento_id=? AND documento_id='tcle'",
                      (rp["atendimento_id"],))
    recurso.salvar_documentos(conn, rp["id"], {"tcle": {"status": "irregular", "motivo_irregularidade": "sem nome"}})
    assert recurso.documentos(conn, rp["id"])["tcle"]["status"] == "irregular"
    recurso.salvar_documentos(conn, rp["id"], {"tcle": dict(reg)})
    assert "tcle" not in recurso.documentos(conn, rp["id"])


def test_conta_regular_nao_muda(lagosul_analisado):
    conn, cid, rid = lagosul_analisado
    linhas = servico.analise(conn, cid, P)
    assert servico.totais(linhas).glosado == 8346.24
    assert banco.linha(conn, "SELECT COUNT(*) n FROM verificacao_documento WHERE status='ausente'")["n"] == 7
    assert servico.competencia(conn, cid)["status"] == "fechada"


# ------------------------------------------------------------------ fechar, travas e backup
def test_fechar_exige_analise_concluida_e_trava(tmp_path):
    conn, cid = montar(banco.conectar(tmp_path / "lagosul.db"))
    rid = abrir_e_importar(conn, cid)
    with pytest.raises(ValueError, match="não concluída"):
        recurso.fechar(conn, rid, P, hoje=HOJE)
    rps = analisar_como_os_auditores(conn, rid)
    destino = recurso.fechar(conn, rid, P, hoje=HOJE)
    assert destino.name.endswith("_07-2026_recurso_fechado.db") and destino.exists()
    assert destino.name.endswith(banco.BACKUPS_PERMANENTES)
    assert recurso.recurso(conn, rid)["situacao"] == "fechado"
    with pytest.raises(recurso.RecursoFechado):
        recurso.salvar_documentos(conn, rps["K.F.D.A."]["id"], {"consulta_pos_2": {"status": "presente"}})
    with pytest.raises(recurso.RecursoFechado):
        recurso.excluir(conn, rid)
    recurso.reabrir(conn, rid, "faltou um documento")
    recurso.salvar_paciente(conn, rps["K.F.D.A."]["id"], {"status": "em_conferencia"})


def test_excluir_recurso_aberto_volta_a_permitir_reabrir_a_competencia(lagosul):
    conn, cid = lagosul
    rid = abrir_e_importar(conn, cid)
    recurso.excluir(conn, rid)
    assert recurso.do_competencia(conn, cid) is None
    assert banco.linha(conn, "SELECT COUNT(*) n FROM recurso_paciente")["n"] == 0
    servico.reabrir_competencia(conn, cid, "corrigir a conta regular")


# ------------------------------------------------------------------ saídas
def test_planilha_do_recurso(lagosul_analisado):
    conn, cid, rid = lagosul_analisado
    a = recurso.analise(conn, rid, P, HOJE)
    wb = openpyxl.load_workbook(io.BytesIO(saida_recurso.exportar(a, P)))
    ws = wb["Recurso"]
    assert ws["A1"].value == "HOSPITAL LAGO SUL S/A" and ws["A3"].value == "JULHO – 2026 - RECURSO DE GLOSA"
    titulos = [c.value for c in ws[4]]
    assert titulos[-5:] == ["VALOR RECURSO EMPRESA", "VALOR GLOSADO INICIAL", "VALOR DE GLOSA MANTIDO",
                            "VALOR TÉCNICO APROVADO", "OBSERVAÇÕES"]
    assert ws.cell(5, 3).value == "A.S.T." and ws.cell(5, 14).value == 40.78 and ws.cell(5, 15).value == "=L5-N5"
    assert ws.cell(5, 16).value.startswith("Análise Técnica Inicial:")
    assert ws.cell(10, 15).value == "=SUM(O5:O9)"
    assert ws.cell(11, 14).value == "DESCONTO IMR - 1%" and ws.cell(11, 15).value == "=ROUND(O10*0.01,2)"
    assert ws.cell(12, 14).value == "TOTAL A PAGAR" and ws.cell(12, 15).value == "=ROUND(O10,2)-O11"
    assert wb.sheetnames == ["Recurso", "Memória IMR do recurso"]
    # com ressarcimento, a linha entra antes do total
    conn.execute("UPDATE recurso SET imr_percentual_regular=0.02, aprovado_regular=98166")
    ws = openpyxl.load_workbook(io.BytesIO(saida_recurso.exportar(recurso.analise(conn, rid, P, HOJE), P)))["Recurso"]
    assert ws.cell(12, 14).value.startswith("VALOR RESSARCIDO IMR") and ws.cell(12, 15).value == "=ROUND(98166.0*0.01,2)"
    assert ws.cell(13, 15).value == "=ROUND(O10,2)-O11+O12"


def _texto(html_: str) -> str:
    import html as h
    return h.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html_)))


def test_relatorio_do_recurso_no_modelo_do_sei(lagosul_analisado):
    conn, cid, rid = lagosul_analisado
    recurso.salvar_dados(conn, rid, relatorio={"despacho": "218723251", "processo_sigiloso": "00060-00436416/2026-96",
                                               "sei_planilha_faturamento": "221592610",
                                               "sei_planilha_analise": "221724416",
                                               "paragrafo_inconsistencias": "Cumpre destacar que a planilha..."})
    d = relatorio.montar_recurso(conn, rid, P)
    t = _texto(relatorio.gerar_html_recurso(d))
    assert "Competência JULHO/2026 - Recurso de Glosa - Contrato Nº 055569/2026" in t
    assert "Em atenção ao Despacho 218723251 SES/SEAS/SUCOAS/GATCA/CFCAC" in t
    assert "competência JULHO/2026 - RECURSO DE GLOSA" in t and "00060-00436416/2026-96" in t
    assert "Planilha de Faturamento (221592610)" in t and "Cumpre destacar que a planilha..." in t
    assert "Ordem de Serviço Nº 64" in t                                         # subcomissão vem do modelo regular
    # item 4 automático, só com os pacientes do recurso e pelas iniciais
    assert "4.1 Ausência ou inconsistência da APAC" in t and "Pacientes com APAC ausente: K.F.D.A." in t
    assert "4.2" not in t
    assert "Paciente: A.S.T. -Análise Técnica Inicial:" in t
    assert "-Recurso de Glosa: Segue as documentações" in t
    assert "Valor de glosa revertido: R$ 100,00." in t and "Valor de glosa revertido: não houve." in t
    assert "Em casos de divergências" in t and "DO INSTRUMENTO DE MEDIÇÃO DE RESULTADO" in t
    assert "Desconto total decorrente do IMR: 1,00% – R$ 79,65 (setenta e nove reais e sessenta e cinco centavos)" in t
    assert "COMPETÊNCIA JULHO/2026 - Recurso de Glosa" in t
    for v in ("R$ 8.346,24", "R$ 381,56", "R$ 79,65", "R$ 7.885,03"):
        assert v in t
    assert "nota fiscal no valor de R$ 7.885,03 (sete mil oitocentos e oitenta e cinco reais e três centavos)" in t
    assert "no mês de Julho/2026 - Recurso de Glosa" in t
    assert "Valor ressarcido IMR" not in t and "[" not in t.split("Prezados")[1].split("DO CONTRATO")[0]
    assert relatorio.campos_faltando_recurso(d) == [r for k, r in relatorio.CAMPOS_CONTRATO.items()
                                                    if not str(d.contrato.get(k) or "").strip()]


def test_relatorio_com_ressarcimento(lagosul_analisado):
    conn, cid, rid = lagosul_analisado
    conn.execute("UPDATE recurso SET imr_percentual_regular=0.02, aprovado_regular=98166")
    t = _texto(relatorio.gerar_html_recurso(relatorio.montar_recurso(conn, rid, P)))
    assert "Valor ressarcido IMR (2,00% − 1,00% sobre R$ 98.166,00) R$ 981,66" in t
    assert "Valor total a pagar R$ 8.866,69" in t


def test_registro_das_acoes_do_recurso(lagosul_analisado):
    conn, cid, rid = lagosul_analisado
    from nucleo import acesso
    for acao in ("abriu_recurso", "importou_recurso", "salvou_recurso", "fechou_recurso"):
        assert acao in acesso.ACOES
    assert json.loads(recurso.recurso(conn, rid)["dados_relatorio"] or "{}") == {}
