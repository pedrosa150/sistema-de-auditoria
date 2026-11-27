"""Lago Sul - Cirurgia Geral (contrato 055569/2026): conferência sem análise própria
(docs/plano_contrato_cirurgia_geral_lagosul.md).

O Daher ainda não foi auditado neste contrato. Como ele vem do mesmo edital do São Mateus - Cirurgia Geral, com o mesmo
pacote da colecistectomia (Pedro, 27/11/2026), as colecistectomias de Julho/26 do São Mateus, auditadas à mão, rodam com
os parâmetros do Daher: cada paciente tem de dar a mesma glosa e o mesmo aprovado da planilha dos auditores. A entrada
é montada como em test_gabarito_cirurgia_geral_saomateus.py, com o número do Daher no cabeçalho.

A entrada real de Agosto/26 do Daher só veio em PDF; o Excel foi transcrito do PDF (25 pacientes) e testa a leitura.

As planilhas têm dados de saúde e ficam fora do repositório e do OneDrive. Variáveis:
- FISCALIZACAO_GABARITO_CIRURGIA_GERAL_SAOMATEUS: a pasta com julho-2026\\analise_auditores_055157.xlsx;
- FISCALIZACAO_GABARITO_CIRURGIA_GERAL_LAGOSUL: a pasta com agosto-2026\\entrada_08-2026.xlsx.
Sem elas, os testes são pulados.
"""
from __future__ import annotations

import os
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import servico  # noqa: E402
from nucleo.importar import itens_declarados_texto, inferir_cobrados, ler_planilha, normalizar, validar_linhas  # noqa: E402
from nucleo.parametros import carregar  # noqa: E402
from testes.test_gabarito_cirurgia_geral_saomateus import ler_analise, processar  # noqa: E402

CONTRATO = "055569-2026"
HOJE = date(2026, 11, 27)


def _pasta(variavel: str) -> Path | None:
    v = os.environ.get(variavel)
    return Path(v) if v else None


@pytest.fixture(scope="module")
def resultado(tmp_path_factory):
    pasta = _pasta("FISCALIZACAO_GABARITO_CIRURGIA_GERAL_SAOMATEUS")
    if pasta is None:
        pytest.skip("FISCALIZACAO_GABARITO_CIRURGIA_GERAL_SAOMATEUS não definida (análise de Julho/26 do São Mateus)")
    analise = [a for a in ler_analise(pasta / "julho-2026" / "analise_auditores_055157.xlsx")
               if "COLECISTECTOMIA" in normalizar(a["procedimento"])]
    return processar(analise, tmp_path_factory.mktemp("cirurgia_geral_lagosul"), CONTRATO, "055569/2026")


# ------------------------------------------------------------------ equivalência com o São Mateus (Julho/26)
def test_colecistectomias_do_sao_mateus_importadas_no_daher(resultado):
    l = resultado["leitura"]
    assert l.cabecalho.contrato == "055569/2026" and len(l.linhas) == 78
    assert resultado["p"].contrato["numero"] == "055569/2026"
    probs = validar_linhas(l.linhas, resultado["p"], hoje=HOJE, data_ref=date(2026, 7, 1))
    assert not [m for pr in probs for n, m in pr if n == "erro"]


def test_sem_bloqueio_nem_pendencia(resultado):
    for l in resultado["linhas"]:
        assert (l.bloqueios, l.pendentes) == (0, 0), resultado["da_analise"](l)["iniciais"]


def test_glosa_de_cada_paciente_igual_a_do_sao_mateus(resultado):
    difs = []
    for l in resultado["linhas"]:
        e = resultado["da_analise"](l)
        if abs(l.resultado.glosa - e["glosa"]) > 0.005 or abs(l.resultado.aprovado - e["aprovado"]) > 0.005:
            difs.append(f"nº {e['ordem']} {e['iniciais']}: sistema glosa {l.resultado.glosa:.2f} / aprovado "
                        f"{l.resultado.aprovado:.2f} × planilha {e['glosa']:.2f} / {e['aprovado']:.2f}")
    assert not difs, f"{len(difs)} diferença(s):\n" + "\n".join(difs)


def test_totais_iguais_aos_das_colecistectomias_da_planilha(resultado):
    t = servico.totais(resultado["linhas"])
    analise = resultado["analise"]
    assert t.n == len(analise) == 78
    assert t.cobrado == pytest.approx(round(sum(a["empresa"] for a in analise), 2))
    assert t.glosado == pytest.approx(round(sum(a["glosa"] for a in analise), 2))
    assert t.aprovado == pytest.approx(round(sum(a["aprovado"] for a in analise), 2))


def test_saidas_com_o_cabecalho_do_daher(resultado):
    import io

    import openpyxl

    from nucleo import relatorio, saida_analise, saida_gacac
    conn, cid, p, linhas = resultado["conn"], resultado["cid"], resultado["p"], resultado["linhas"]
    comp = servico.competencia(conn, cid)
    imr = servico.calcular_imr(conn, cid, p, linhas)
    ws = openpyxl.load_workbook(io.BytesIO(saida_analise.exportar(linhas, comp, imr, p, conn))).active
    assert ws.cell(1, 1).value == "HOSPITAL LAGO SUL S/A" and "CIRURGIA GERAL" in str(ws.cell(2, 1).value)
    assert {b.pacote_id for b in saida_gacac.montar(linhas, p, servico.data_ref(comp))} == {1}
    html = relatorio.gerar_html(relatorio.montar(conn, cid, p))
    assert "055569/2026" in html and "08/2025" in html and "055157/2025" not in html


# ------------------------------------------------------------------ entrada real de Agosto/26 (só leitura)
def test_entrada_real_de_agosto_so_leitura():
    """Transcrita do PDF do hospital. Cabeçalho com "055569/2025" (erro de ano): aceito com aviso."""
    pasta = _pasta("FISCALIZACAO_GABARITO_CIRURGIA_GERAL_LAGOSUL")
    if pasta is None:
        pytest.skip("FISCALIZACAO_GABARITO_CIRURGIA_GERAL_LAGOSUL não definida (entrada de Agosto/26)")
    p = carregar(CONTRATO)
    l = ler_planilha(str(pasta / "agosto-2026" / "entrada_08-2026.xlsx"))
    assert (l.cabecalho.contrato, l.cabecalho.rotulo, len(l.linhas)) == ("055569/2025", "08/2026", 25)
    assert not l.avisos and p.situacao_contrato_planilha(l.cabecalho.contrato) == "aceito"
    assert l.total_declarado == pytest.approx(195597.50) == round(sum(x["valor"] for x in l.linhas), 2)
    pac = p.pacotes[1]
    for x in l.linhas:
        cobrados = inferir_cobrados(x["valor"], itens_declarados_texto(x, pac), pac, date(2026, 8, 1))
        assert cobrados == {"03.01.01.007-2": 3, "09.02.01.001-8": 1, "02.03.02.003-0": 1, "04.07.03.003-4": 1}
        assert round(sum(q * pac.item(s).valor(date(2026, 8, 1)) for s, q in cobrados.items()), 2) == x["valor"]
    probs = validar_linhas(l.linhas, p, hoje=HOJE, data_ref=date(2026, 8, 1))
    assert not [m for pr in probs for n, m in pr if n == "erro"]
    linhas_com = lambda texto: [i + 1 for i, pr in enumerate(probs) if any(texto in m for n, m in pr)]  # noqa: E731
    assert linhas_com("Chave SISREG repetida") == [16] and linhas_com("AIH repetida") == [16]
    assert linhas_com("anterior à consulta pré") == [2, 8, 11, 17, 22, 23]
