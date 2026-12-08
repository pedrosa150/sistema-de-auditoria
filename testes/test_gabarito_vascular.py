"""Gabarito do vascular: Setembro/26 auditado à mão (docs/plano_contrato_vascular.md, seção 5.8).

Refaz a competência do zero, como o auditor faria no sistema:
1. monta a planilha de entrada do hospital a partir da aba de análise (scripts/montar_entrada_vascular.py);
2. importa num banco temporário com os parâmetros do contrato 055052/2025;
3. confere cada paciente segundo as OBSERVAÇÕES dos auditores ("Não enviou Doppler", "Não enviou OCI",
   "Não enviou APAC", "Envio fora da competência, cirurgia realizada em agosto"); o resto está presente;
4. valida, decide cada apontamento pelo efeito proposto e compara com a planilha, centavo a centavo:
   glosa e aprovado de cada paciente, e os totais do mês.

IMR: a planilha tirou os 9 pacientes com glosa total do cálculo, e o sistema faz o mesmo (Pedro, 08/12/2026; antes,
decisão de 13/11/2026, todos entravam). O teste confere o IMR com a conta dos 17 que ficam.

A planilha tem dados de saúde e fica fora do repositório. Aponte o arquivo de análise com a variável
FISCALIZACAO_GABARITO_VASCULAR. Sem ela, o teste é pulado.
"""
from __future__ import annotations

import os
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import banco, servico  # noqa: E402
from nucleo.importar import gravar, ler_planilha  # noqa: E402
from nucleo.parametros import carregar  # noqa: E402
from nucleo.regras import DECISAO_PROPOSTA  # noqa: E402
from scripts.montar_entrada_vascular import ler_analise, montar_entrada  # noqa: E402

ABA = "Setembro2026"
HOJE = date(2026, 11, 13)


def _arquivo() -> Path | None:
    v = os.environ.get("FISCALIZACAO_GABARITO_VASCULAR")
    return Path(v) if v else None


def conferencia_pelos_auditores(l: dict, p) -> dict[str, dict]:
    """Checklist do paciente a partir do que os auditores anotaram nas OBSERVAÇÕES."""
    obs = l["observacao"].lower()
    nao_enviou = obs.split("gerando")[0] if "não enviou" in obs else ""
    docs = {d.id: {"status": "presente"} for d in p.documentos_do_pacote(1)}
    docs["declaracao_obito"] = {"status": "nao_se_aplica"}
    docs["anamnese_pre"]["data_documento"] = l["pre"].isoformat() if l["pre"] else None
    # a descrição cirúrgica tem a data da cirurgia: a admissão (para os "fora da competência", agosto)
    docs["descricao_cirurgica"]["data_documento"] = l["admissao"].isoformat()
    if l["pos"]:
        docs["consulta_pos_1"]["data_documento"] = l["pos"].isoformat()
    else:
        docs["consulta_pos_1"] = {"status": "ausente"}
    if "apac" in obs:
        docs["apac_risco"] = {"status": "ausente"}
    if "doppler" in nao_enviou:
        docs["doppler_direita"] = docs["doppler_esquerda"] = {"status": "ausente"}
    if "oci" in nao_enviou:
        docs["risco_cirurgico"] = {"status": "ausente"}
    return docs


@pytest.fixture(scope="module")
def resultado(tmp_path_factory):
    arq = _arquivo()
    if arq is None:
        pytest.skip("FISCALIZACAO_GABARITO_VASCULAR não definida (planilha de análise do vascular)")
    p = carregar("055052-2025")
    mes, ano, linhas_analise = ler_analise(arq, ABA)
    tmp = tmp_path_factory.mktemp("vascular")
    entrada = tmp / "entrada.xlsx"
    montar_entrada(mes, ano, linhas_analise).save(entrada)

    leitura = ler_planilha(str(entrada))
    conn = banco.conectar(tmp / "vascular.db")
    banco.sincronizar_parametros(conn, p)
    cid = gravar(conn, leitura.cabecalho, leitura.linhas, p, leitura.arquivo, leitura.total_declarado,
                 None, None, 0)
    por_ordem = {l["ordem"]: l for l in linhas_analise}
    for at in servico.atendimentos(conn, cid):
        l = por_ordem[at["ordem"]]
        servico.salvar_documentos(conn, at["id"], conferencia_pelos_auditores(l, p))
        servico.salvar_atendimento(conn, at["id"], {
            "status": "conferido",
            "data_autorizacao": l["data_sisreg"].isoformat() if l["data_sisreg"] else None})
    servico.validar_competencia(conn, cid, p, HOJE)
    for at in servico.atendimentos(conn, cid):
        for ap in servico.apontamentos(conn, at["id"]):
            if ap["efeito"] == "bloqueio":
                continue
            servico.decidir(conn, at["id"], ap, DECISAO_PROPOSTA[ap["efeito"]], p=p)
    linhas = servico.analise(conn, cid, p)
    return {"p": p, "conn": conn, "cid": cid, "linhas": linhas, "analise": por_ordem, "leitura": leitura}


def test_entrada_montada_e_importada(resultado):
    cab = resultado["leitura"].cabecalho
    assert (cab.contrato, cab.rotulo) == ("055052/2025", "09/2026")
    assert len(resultado["linhas"]) == len(resultado["analise"]) == 26


def test_sem_bloqueio_nem_pendencia(resultado):
    for l in resultado["linhas"]:
        assert (l.bloqueios, l.pendentes) == (0, 0), l.at["ordem"]


def test_glosa_de_cada_paciente_igual_a_planilha(resultado):
    difs = []
    for l in resultado["linhas"]:
        esperado = resultado["analise"][l.at["ordem"]]
        if abs(l.resultado.glosa - esperado["glosado"]) > 0.005 or abs(l.resultado.aprovado - esperado["aprovado"]) > 0.005:
            difs.append(f"{l.at['ordem']}: sistema glosa {l.resultado.glosa:.2f} / aprovado {l.resultado.aprovado:.2f}"
                        f" × planilha {esperado['glosado']:.2f} / {esperado['aprovado']:.2f}")
    assert not difs, "\n".join(difs)


def test_totais_do_mes(resultado):
    t = servico.totais(resultado["linhas"])
    assert (t.n, t.cobrado, t.glosado, t.aprovado) == (26, pytest.approx(89513.06), pytest.approx(32632.61),
                                                       pytest.approx(56880.45))


def test_fora_da_competencia_e_glosa_total(resultado):
    fora = [l for l in resultado["linhas"] if l.resultado.glosa_total]
    assert len(fora) == 9
    assert all("fora da competência" in resultado["analise"][l.at["ordem"]]["observacao"].lower() for l in fora)
    assert all(l.observacao.startswith("- Envio fora da competência") for l in fora)


def test_saidas_do_vascular(resultado):
    """Saída de análise, GACAC e relatório analítico saem com o cabeçalho do vascular e fecham entre si."""
    import io

    import openpyxl

    from nucleo import relatorio, saida_analise, saida_gacac
    conn, cid, p, linhas = resultado["conn"], resultado["cid"], resultado["p"], resultado["linhas"]
    comp = servico.competencia(conn, cid)
    imr = servico.calcular_imr(conn, cid, p, linhas)
    ws = openpyxl.load_workbook(io.BytesIO(saida_analise.exportar(linhas, comp, imr, p, conn))).active
    assert "CEILANDIA" in str(ws.cell(1, 1).value) and "CIRURGIA VASCULAR" in str(ws.cell(2, 1).value)
    blocos = saida_gacac.montar(linhas, p, servico.data_ref(comp))
    assert saida_gacac.total_aprovado(blocos) == pytest.approx(56880.45)
    assert blocos[0].titulo == "PACOTE - TRATAMENTO CIRÚRGICO DE VARIZES BILATERAL"
    assert saida_gacac.exportar(blocos, "Competência 09/2026")
    html = relatorio.gerar_html(relatorio.montar(conn, cid, p))
    assert "055052/2025" in html and "04/2025" in html


def test_imr_sem_os_pacientes_de_glosa_total(resultado):
    """Os 9 pacientes com glosa total saem dos 4 indicadores (Pedro, 08/12/2026), como na planilha: ficam os 17."""
    imr = servico.calcular_imr(resultado["conn"], resultado["cid"], resultado["p"], resultado["linhas"])
    i1, i2, i3, i4 = imr.indicadores
    assert sum(l.resultado.glosa_total for l in resultado["linhas"]) == 9
    assert i1.denominador == i2.denominador == i4.denominador == 17
    assert (i1.numerador, i1.resultado, i1.desconto) == (363, pytest.approx(21.35), 0.0)
    # IMR 3: 7 itens por paciente dos 17
    assert (i3.numerador, i3.denominador, i3.desconto) == (105, 119, pytest.approx(0.01))   # 88,24%: de 85% a 99,99%
    assert "9 pacientes com glosa total fora da conta" in i1.memoria
