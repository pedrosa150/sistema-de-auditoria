"""Planilhas exportadas sem injeção de fórmula (revisão v6, 0.4)."""
import io
from datetime import date

from openpyxl import load_workbook

from nucleo import banco, saida_analise, saida_gacac, servico
from nucleo.importar import Cabecalho, gravar
from nucleo.parametros import carregar
from nucleo.planilha import perigoso

P = carregar("055041-2025")


def test_inicios_perigosos():
    for v in ("=1+1", "+5", "-2", "@SOMA(A1)", "\tx"):
        assert perigoso(v)
    for v in ("JOSE", "R$ 10", 10, None, 3.5):
        assert not perigoso(v)


def _competencia():
    conn = banco.conectar(":memory:")
    banco.sincronizar_parametros(conn, P)
    pac = P.pacotes[3]
    cid = gravar(conn, Cabecalho("055041/2025", "07/2026", 7, 2026, "H"), [dict(
        nome="=1+1", sigtap=pac.sigtap_principal, chave_sisreg="1", aih="2", data_consulta_pre="01/07/2026",
        data_admissao="10/07/2026", data_alta="10/07/2026", data_consulta_pos_1="20/07/2026",
        procedimento="VASECTOMIA", valor=pac.valor_total, observacao=None)], P, "x", None)
    at = servico.atendimentos(conn, cid)[0]["id"]
    docs = {d.id: {"status": "presente"} for d in P.documentos_do_pacote(3)}
    docs["declaracao_obito"] = {"status": "nao_se_aplica"}
    docs["espermograma"] = {"status": "ausente"}
    servico.salvar_documentos(conn, at, docs)
    servico.salvar_atendimento(conn, at, {"status": "conferido", "observacao_final": "@SOMA(A1) texto do auditor"})
    servico.validar_atendimento(conn, at, P, hoje=date(2026, 11, 26))
    ap = next(a for a in servico.apontamentos(conn, at) if a["regra"] == "R05")
    servico.decidir(conn, at, ap, "aceitar", justificativa='=HYPERLINK("http://x","clique")', p=P)
    return conn, cid


def test_saida_1_grava_texto_do_usuario_como_texto():
    conn, cid = _competencia()
    linhas = servico.analise(conn, cid, P)
    comp = servico.competencia(conn, cid)
    wb = load_workbook(io.BytesIO(saida_analise.exportar(linhas, comp, servico.calcular_imr(conn, cid, P, linhas),
                                                         P, conn)))
    ws = wb["Análise"]
    nomes = [c for c in ws["B"] if c.value == "=1+1"]
    assert nomes and all(c.data_type == "s" for c in nomes)
    obs = [c for row in ws.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("@SOMA")]
    assert obs and all(c.data_type == "s" for c in obs)
    aps = wb["Apontamentos"]
    just = [c for row in aps.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("=HYPER")]
    assert just and all(c.data_type == "s" for c in just)
    rodape = [c for row in ws.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("=SUM(")]
    assert rodape and all(c.data_type == "f" for c in rodape)   # fórmulas do próprio sistema continuam fórmulas


def test_gacac_grava_texto_como_texto():
    conn, cid = _competencia()
    linhas = servico.analise(conn, cid, P)
    blocos = saida_gacac.montar(linhas, P, date(2026, 7, 1))
    wb = load_workbook(io.BytesIO(saida_gacac.exportar(blocos, "=TITULO")))
    assert wb.active.cell(1, 1).data_type == "s" and wb.active.cell(1, 1).value == "=TITULO"


def test_planilha_com_linhas_demais_e_recusada():
    import pytest
    from openpyxl import Workbook

    from nucleo.importar import LIMITE_LINHAS, ler_planilha
    wb = Workbook()
    ws = wb.active
    ws.cell(1, 1, "NOME DO PACIENTE")
    ws.cell(LIMITE_LINHAS + 1, 1, "x")
    buf = io.BytesIO()
    wb.save(buf)
    with pytest.raises(ValueError, match="limite"):
        ler_planilha(buf.getvalue(), "grande.xlsx")
