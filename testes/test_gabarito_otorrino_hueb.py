"""Gabarito do HUEB Otorrinolaringologia (contrato 057933/2026): Outubro/26 auditado à mão
(docs/plano_contrato_otorrino_hueb.md).

Refaz a competência do zero, como a auditora faria no sistema:
1. importa a ENTRADA de Outubro/26 (39 pacientes; o hospital mandou só o PDF, o Excel foi transcrito dele e conferido
   linha a linha) num banco temporário;
2. aplica a conferência das auditoras (conferencia_auditoras_10-2026.json, gerado das anotações da aba Outubro2026 da
   análise): status e data de cada documento, laudo dos extras (videoendoscopia, OCI), chave e datas corrigidas pelo
   prontuário, complicações e a intercorrência não comunicada;
3. valida, decide cada apontamento pelo efeito proposto e compara com a análise, paciente a paciente.

Diferença aceita (Pedro, 14/12/2026): nº 17 (2ª consulta pós cobrada e não apresentada) glosa R$ 100,00 pelo
sistema; as auditoras não glosaram. Glosa do mês: R$ 47.447,14 delas + R$ 100,00 = R$ 47.547,14.

IMR (cl. 7.1.3; Pedro, 14/12/2026): glosa total não tira o paciente; só os 22 operados entram; a complicação do não
operado (nº 15, intubação falha) conta no numerador do IMR 4. IMR 3 = 32/44 (2%), IMR 4 = 3/22 (5%): 7%.

As planilhas têm dados de saúde e ficam fora do repositório e do OneDrive. A variável
FISCALIZACAO_GABARITO_OTORRINO_HUEB aponta a pasta com outubro-2026\\entrada_10-2026.xlsx,
analise_auditores_057933.xlsx e conferencia_auditoras_10-2026.json. Sem ela, o teste é pulado.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date
from pathlib import Path

import openpyxl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import banco, servico  # noqa: E402
from nucleo.importar import gravar, ler_planilha, validar_linhas  # noqa: E402
from nucleo.observacao import CHAVE_INTERCORRENCIA  # noqa: E402
from nucleo.parametros import carregar  # noqa: E402
from nucleo.regras import DECISAO_PROPOSTA  # noqa: E402

CONTRATO = "057933-2026"
HOJE = date(2026, 12, 14)
ABA = "Outubro2026"


def _pasta() -> Path | None:
    v = os.environ.get("FISCALIZACAO_GABARITO_OTORRINO_HUEB")
    return Path(v) / "outubro-2026" if v else None


def _iso(ddmm: str | None) -> str | None:
    """'07/10' -> '2026-10-07' (todas as datas da conferência são de 2026)."""
    if not ddmm:
        return None
    d, m = ddmm.split("/")[:2]
    return f"2026-{int(m):02d}-{int(d):02d}"


def ler_analise(arq: Path) -> dict[int, dict]:
    """Nº -> glosa, aprovado e valor da empresa na aba Outubro2026."""
    rows = list(openpyxl.load_workbook(arq, read_only=True, data_only=True)[ABA].iter_rows(values_only=True))
    cab = [str(x or "").strip().replace("\n", " ") for x in rows[1]]
    c = {n: i for i, n in enumerate(cab)}
    out = {}
    for r in rows[2:]:
        if r and isinstance(r[0], (int, float)):
            out[int(r[0])] = {"iniciais": r[c["INICIAIS"]], "empresa": float(r[c["VALOR  EMPRESA"]]),
                              "glosa": float(r[c["VALOR DE GLOSA"]] or 0),
                              "aprovado": float(r[c["VALOR TÉCNICO APROVADO"]] or 0)}
    return out


def aplicar_conferencia(conn, at: dict, m: dict) -> None:
    docs = {d: {"status": v[0], "data_documento": _iso(v[1]) if len(v) > 1 else None} for d, v in m["docs"].items()}
    servico.salvar_documentos(conn, at["id"], docs)
    extras = [dict(e) for e in servico.linhas(conn, "SELECT * FROM item_extra WHERE atendimento_id=?", (at["id"],))]
    assert sorted(e["tipo"] for e in extras) == sorted(m["extras"]), (at["ordem"], extras)
    for e in extras:
        laudo = m["extras"][e["tipo"]]
        e["tem_justificativa"] = int(laudo is not False)
        e["data_exame"] = _iso(laudo) if isinstance(laudo, str) and laudo != "sem_data" else None
    servico.salvar_extras(conn, at["id"], extras)
    corr = {k: _iso(v) for k, v in (m.get("correcoes") or {}).items()}
    if m.get("chave") and not (at.get("chave_sisreg") or "").strip():
        corr["chave_sisreg"] = m["chave"]
    if m.get("intercorrencia"):
        corr[CHAVE_INTERCORRENCIA] = m["intercorrencia"]
    servico.salvar_atendimento(conn, at["id"], {
        "status": "conferido", "data_autorizacao": _iso(m.get("autorizacao")),
        "houve_complicacao": int(bool(m.get("complicacao"))), "correcoes": json.dumps(corr, ensure_ascii=False)})


@pytest.fixture(scope="module")
def resultado(tmp_path_factory):
    pasta = _pasta()
    if pasta is None:
        pytest.skip("FISCALIZACAO_GABARITO_OTORRINO_HUEB não definida (entrada e análise de Outubro/26 do HUEB Otorrino)")
    p = carregar(CONTRATO)
    analise = ler_analise(pasta / "analise_auditores_057933.xlsx")
    conferencia = {int(k): v for k, v in
                   json.loads((pasta / "conferencia_auditoras_10-2026.json").read_text(encoding="utf-8")).items()}
    leitura = ler_planilha(str(pasta / "entrada_10-2026.xlsx"))
    conn = banco.conectar(tmp_path_factory.mktemp("otorrino_hueb") / "hueb_otorrino.db", CONTRATO)
    banco.sincronizar_parametros(conn, p)
    cid = gravar(conn, leitura.cabecalho, leitura.linhas, p, leitura.arquivo, leitura.total_declarado, None, None, 0)
    for at in servico.atendimentos(conn, cid):
        aplicar_conferencia(conn, at, conferencia[at["ordem"]])
    servico.validar_competencia(conn, cid, p, HOJE)
    for at in servico.atendimentos(conn, cid):
        for ap in servico.apontamentos(conn, at["id"]):
            if ap["efeito"] != "bloqueio":
                servico.decidir(conn, at["id"], ap, DECISAO_PROPOSTA[ap["efeito"]], p=p)
    linhas = servico.analise(conn, cid, p)
    return {"p": p, "conn": conn, "cid": cid, "linhas": linhas, "analise": analise, "leitura": leitura,
            "conferencia": conferencia}


def _ordem(l) -> int:
    return int(l.at["ordem"])


def test_entrada_transcrita_do_pdf(resultado):
    l, p = resultado["leitura"], resultado["p"]
    assert (l.cabecalho.contrato, l.cabecalho.rotulo, len(l.linhas)) == ("057933/2026", "10/2026", 39)
    assert l.total_declarado == pytest.approx(167438.36) == round(sum(x["valor"] for x in l.linhas), 2)
    probs = validar_linhas(l.linhas, p, hoje=HOJE, data_ref=date(2026, 10, 1))
    assert not [m for pr in probs for n, m in pr if n == "erro"]
    linhas_com = lambda texto: [i + 1 for i, pr in enumerate(probs) if any(texto in m for n, m in pr)]  # noqa: E731
    assert linhas_com("Cobrança parcial") == [1, 4, 5, 10, 12, 14, 15, 16, 19, 20, 26, 27, 28, 32, 33, 34, 35]
    assert linhas_com("sem item correspondente") == [16]
    assert linhas_com("Mais de duas datas na consulta pós") == [36]


def test_importacao_separa_pacote_e_extras(resultado):
    """Cada paciente: itens do pacote + extras = valor cobrado; vídeo R$ 45,50, OCI R$ 130,00 e a sobra de R$ 10,00."""
    conn = resultado["conn"]
    for at in servico.atendimentos(conn, resultado["cid"]):
        itens = sum(r["valor_cobrado"] for r in servico.linhas(
            conn, "SELECT valor_cobrado FROM item_cobrado WHERE atendimento_id=?", (at["id"],)))
        extras = {r["tipo"]: r["valor_cobrado"] for r in servico.linhas(
            conn, "SELECT tipo, valor_cobrado FROM item_extra WHERE atendimento_id=?", (at["id"],))}
        assert round(itens + sum(extras.values()), 2) == resultado["analise"][at["ordem"]]["empresa"], at["ordem"]
        assert extras.get("videoendoscopia", 45.50) == 45.50 and extras.get("oci", 130.0) == 130.0
    o16 = servico.atendimentos(conn, resultado["cid"])[15]
    assert {r["tipo"]: r["valor_cobrado"] for r in servico.linhas(
        conn, "SELECT tipo, valor_cobrado FROM item_extra WHERE atendimento_id=?", (o16["id"],))} == \
        {"oci": 130.0, "exame": 10.0}


def test_sem_bloqueio_nem_pendencia(resultado):
    pend = [(_ordem(l), l.bloqueios, l.pendentes) for l in resultado["linhas"] if (l.bloqueios, l.pendentes) != (0, 0)]
    assert not pend, pend


def test_glosa_de_cada_paciente_igual_a_analise(resultado):
    difs = []
    for l in resultado["linhas"]:
        o = _ordem(l)
        e = resultado["analise"][o]
        glosa = resultado["conferencia"][o].get("glosa_esperada_sistema", e["glosa"])
        aprovado = round(e["empresa"] - glosa, 2)
        if abs(l.resultado.glosa - glosa) > 0.005 or abs(l.resultado.aprovado - aprovado) > 0.005:
            difs.append(f"nº {o} {e['iniciais']}: sistema glosa {l.resultado.glosa:.2f} / aprovado "
                        f"{l.resultado.aprovado:.2f} × esperado {glosa:.2f} / {aprovado:.2f}")
    assert not difs, f"{len(difs)} diferença(s):\n" + "\n".join(difs)


def test_unica_diferenca_com_as_auditoras_e_o_17(resultado):
    """2ª consulta pós cobrada e não apresentada: o sistema glosa (Pedro, 14/12/2026)."""
    difs = {_ordem(l): round(l.resultado.glosa - resultado["analise"][_ordem(l)]["glosa"], 2)
            for l in resultado["linhas"]
            if abs(l.resultado.glosa - resultado["analise"][_ordem(l)]["glosa"]) > 0.005}
    assert difs == {17: 100.0}


def test_totais_do_mes(resultado):
    t = servico.totais(resultado["linhas"])
    assert (t.n, t.cobrado, t.glosado, t.aprovado) == (39, pytest.approx(167438.36), pytest.approx(47547.14),
                                                       pytest.approx(119891.22))


def test_imr_do_otorrino(resultado):
    imr = servico.calcular_imr(resultado["conn"], resultado["cid"], resultado["p"], resultado["linhas"])
    i1, i2, i3, i4 = imr.indicadores
    # IMR 1: consulta pré -> cirurgia dos 22 operados. A planilha das auditoras soma 385 dias (17,50); a memória de
    # cálculo delas diz 368/22 = 16,72. As duas dentro da meta (≤ 30 dias), sem desconto.
    assert (i1.numerador, i1.denominador, i1.desconto) == (385, 22, 0)
    assert i2.desconto == 0
    assert (i3.numerador, i3.denominador, i3.resultado, i3.desconto) == (32, 44, pytest.approx(72.73), 0.02)
    assert (i4.numerador, i4.denominador, i4.resultado, i4.desconto) == (3, 22, pytest.approx(13.64), 0.05)
    assert imr.percentual == pytest.approx(0.07)
    assert imr.desconto == pytest.approx(8392.39, abs=0.005)
    assert imr.a_pagar == pytest.approx(111498.83, abs=0.005)


def test_saidas_do_otorrino(resultado):
    """Saída de análise, GACAC e relatório analítico com o cabeçalho do Otorrino, fechando entre si."""
    import io

    from nucleo import relatorio, saida_analise, saida_gacac
    conn, cid, p, linhas = resultado["conn"], resultado["cid"], resultado["p"], resultado["linhas"]
    comp = servico.competencia(conn, cid)
    imr = servico.calcular_imr(conn, cid, p, linhas)
    ws = openpyxl.load_workbook(io.BytesIO(saida_analise.exportar(linhas, comp, imr, p, conn))).active
    assert ws.cell(1, 1).value == "HOSPITAL HUEB LTDA" and "OTORRINOLARINGOLOGIA" in str(ws.cell(2, 1).value)
    assert "057933/2026" in str(ws.cell(3, 1).value)
    blocos = saida_gacac.montar(linhas, p, servico.data_ref(comp))
    assert saida_gacac.total_aprovado(blocos) == pytest.approx(119891.22)
    html = relatorio.gerar_html(relatorio.montar(conn, cid, p))
    assert "057933/2026" in html and "Pontos para esclarecimento" not in html
    assert "11.18.26" in html            # intercorrência não comunicada (nº 15)
