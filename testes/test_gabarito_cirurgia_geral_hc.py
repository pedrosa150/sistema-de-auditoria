"""Gabarito do HC Ceilândia - Cirurgia Geral (contrato 055147/2025): Julho/26 auditado à mão
(docs/plano_contrato_cirurgia_geral_hc.md).

A entrada de Julho/26 do hospital só veio em PDF; o Excel foi transcrito dele (conferido com a imagem da página e com a
análise), com as hérnias em duas linhas (pacote + tela, células mescladas), como no original. Depois:
1. confere cada paciente pelas OBSERVAÇÕES dos auditores, que aqui são frases ("Não apresentou APAC e não encaminhou
   Risco cirurgico realizado por cardiologista, não apresentou laudo do anatomopatologico, ...");
2. decide pela proposta do sistema;
3. compara glosa e aprovado de cada paciente, centavo a centavo, os totais e o IMR (aba "Julho2026": a análise
   original; o recurso de glosa fica fora — Pedro, 27/11/2026).

As planilhas têm dados de saúde e ficam fora do repositório e do OneDrive. A variável
FISCALIZACAO_GABARITO_CIRURGIA_GERAL_HC aponta a pasta com julho-2026\\entrada_07-2026.xlsx e
julho-2026\\analise_auditores_055147.xlsx. Sem ela, o teste é pulado.
"""
from __future__ import annotations

import os
import re
import sys
from datetime import date, datetime
from pathlib import Path

import openpyxl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import banco, servico  # noqa: E402
from nucleo.importar import gravar, ler_planilha, normalizar, validar_linhas  # noqa: E402
from nucleo.parametros import carregar  # noqa: E402
from nucleo.regras import DECISAO_PROPOSTA  # noqa: E402

CONTRATO = "055147-2025"
ABA = "Julho2026"
HOJE = date(2026, 11, 27)

# Diferença conhecida entre a planilha do hospital e o prontuário, anotada pelos auditores (nº 3, E.A.M.D.S.: "a 1ª
# consulta de pós-operatório apresentada está com data de 19/08/2026 ... na planilha enviada pela contratada é
# 01/08/2026"): a análise já traz a data do prontuário, que vai para o checklist.


def _pasta() -> Path | None:
    v = os.environ.get("FISCALIZACAO_GABARITO_CIRURGIA_GERAL_HC")
    return Path(v) if v else None


def _data(v):
    return v.date() if isinstance(v, datetime) else (v if isinstance(v, date) else None)


def ler_analise(arq: Path) -> list[dict]:
    ws = openpyxl.load_workbook(arq, data_only=True)[ABA]
    out = []
    for r in range(5, ws.max_row + 1):
        if not isinstance(ws.cell(r, 1).value, (int, float)):
            continue
        g = lambda c: ws.cell(r, c).value      # noqa: E731
        out.append({"ordem": int(g(1)), "nome": str(g(2)).strip(), "iniciais": g(3),
                    "chave": str(int(g(5))), "sigtap": str(g(6)).split()[0], "pre": g(8), "admissao": g(10),
                    "alta": g(11), "pos": g(12), "aih": str(g(14)).strip(), "empresa": float(g(15)),
                    "opme": g(17), "glosa": float(g(18) or 0), "aprovado": float(g(19) or 0), "obs": str(g(20) or "")})
    return out


def conferencia(a: dict, p, pacote_id: int) -> tuple[dict, dict]:
    """(checklist, campos do atendimento) pelas frases da OBSERVAÇÃO dos auditores."""
    docs = {d.id: {"status": "presente"} for d in p.documentos_do_pacote(pacote_id)}
    docs["declaracao_obito"] = {"status": "nao_se_aplica"}
    t = normalizar(a["obs"])
    campos = {"risco_cardiologista": 1}
    if "NAO APRESENTOU APAC" in t:
        docs["apac_risco"] = {"status": "ausente"}
    # "não encaminhou Risco cirurgico realizado por cardiologista" → R10 glosa a OCI; teleconsulta foi aceita
    if re.search(r"NAO ENCAMINHOU RISCO CIRURGICO", t):
        campos["risco_cardiologista"] = 0
    if "NAO APRESENTOU LAUDO DO ANATOMOPATOLOGICO" in t:
        docs["anatomopatologico"] = {"status": "ausente"}
    tem_pos2 = "consulta_pos_2" in docs
    if re.search(r"NENHUMA DAS +CONSULTAS POS|NAO APRESENTOU AS CONSULTAS POS", t):
        for d in ("consulta_pos_1", "consulta_pos_2"):
            if d in docs:
                docs[d] = {"status": "ausente"}
    elif re.search(r"NAO APRESENTOU (A )?2. CONSULTA POS", t):
        # "2ª consulta" na hérnia (só 1 pós no pacote, cl. 4.3.6.4): é a pós que faltou (glosa R$ 100, nº 5 F.C.R.R.D.S.)
        docs["consulta_pos_2" if tem_pos2 else "consulta_pos_1"] = {"status": "ausente"}
    elif "NAO APRESENTOU A CONSULTA POS" in t:
        docs["consulta_pos_1"] = {"status": "ausente"}
    for doc, data in (("anamnese_pre", a["pre"]), ("descricao_cirurgica", a["admissao"]), ("consulta_pos_1", a["pos"])):
        if doc in docs and docs[doc]["status"] == "presente" and _data(data):
            docs[doc]["data_documento"] = _data(data).isoformat()
    return docs, campos


@pytest.fixture(scope="module")
def resultado(tmp_path_factory):
    pasta = _pasta()
    if pasta is None:
        pytest.skip("FISCALIZACAO_GABARITO_CIRURGIA_GERAL_HC não definida (entrada e análise de Julho/26)")
    p = carregar(CONTRATO)
    analise = ler_analise(pasta / "julho-2026" / "analise_auditores_055147.xlsx")
    leitura = ler_planilha(str(pasta / "julho-2026" / "entrada_07-2026.xlsx"))
    tmp = tmp_path_factory.mktemp("cirurgia_geral_hc")
    conn = banco.conectar(tmp / "hc.db", CONTRATO)
    banco.sincronizar_parametros(conn, p)
    cid = gravar(conn, leitura.cabecalho, leitura.linhas, p, leitura.arquivo, leitura.total_declarado, None, None, 0)
    por_chave = {a["chave"]: a for a in analise}
    for at in servico.atendimentos(conn, cid):
        a = por_chave[at["chave_sisreg"]]
        docs, campos = conferencia(a, p, at["pacote_id"])
        servico.salvar_documentos(conn, at["id"], docs)
        servico.salvar_atendimento(conn, at["id"], {"status": "conferido", **campos})
        extras = [dict(e) for e in conn.execute("SELECT * FROM item_extra WHERE atendimento_id=?", (at["id"],))]
        if extras:   # lacre das telas: a análise paga as duas ("VALOR SIGTAP OPME" R$ 102,00)
            for e in extras:
                e["tem_justificativa"] = 1
            servico.salvar_extras(conn, at["id"], extras)
    servico.validar_competencia(conn, cid, p, HOJE)
    for at in servico.atendimentos(conn, cid):
        for ap in servico.apontamentos(conn, at["id"]):
            if ap["efeito"] != "bloqueio":
                servico.decidir(conn, at["id"], ap, DECISAO_PROPOSTA[ap["efeito"]], p=p)
    linhas = servico.analise(conn, cid, p)
    return {"p": p, "conn": conn, "cid": cid, "linhas": linhas, "leitura": leitura, "analise": analise,
            "da_analise": lambda lin: por_chave[lin.at["chave_sisreg"]]}


def test_entrada_real_importada(resultado):
    l = resultado["leitura"]
    assert (l.cabecalho.contrato, l.cabecalho.rotulo, len(l.linhas)) == ("055147/2025", "07/2026", 20)
    assert l.total_declarado == pytest.approx(146906.40) == round(sum(x["valor"] for x in l.linhas), 2)
    assert [a for a in l.avisos if "somada ao paciente de cima" in a] == [
        "OPME 07.02.05.057-1 (R$ 102,00) da linha 20 somada ao paciente de cima (RAIMUNDO NONATO NUNES DOS SANTOS).",
        "OPME 07.02.05.057-1 (R$ 102,00) da linha 22 somada ao paciente de cima (RONALD IGOR BRAGA DA SILVA)."]
    probs = validar_linhas(l.linhas, resultado["p"], hoje=HOJE, data_ref=date(2026, 7, 1))
    msgs = [m for pr in probs for n, m in pr]
    assert not [m for pr in probs for n, m in pr if n == "erro"]
    assert sum("separados como OPME (tela) (qtd 1)" in m for m in msgs) == 2
    assert sum("Tela 07.02.05.057-1 não está na lista do contrato" in m for m in msgs) == 2
    assert len(msgs) == 4      # nenhum outro alerta na prévia


def test_telas_gravadas_como_opme(resultado):
    conn, cid = resultado["conn"], resultado["cid"]
    ats = {a["nome"]: a for a in servico.atendimentos(conn, cid)}
    for nome in ("RAIMUNDO NONATO NUNES DOS SANTOS", "RONALD IGOR BRAGA DA SILVA"):
        at = ats[nome]
        assert at["valor_cobrado"] == 5630.00
        extras = [tuple(r) for r in conn.execute("SELECT tipo, qtd, valor_cobrado FROM item_extra WHERE atendimento_id=?",
                                                 (at["id"],))]
        assert extras == [("opme", 1, 102.00)]


def test_sem_bloqueio_nem_pendencia(resultado):
    for l in resultado["linhas"]:
        assert (l.bloqueios, l.pendentes) == (0, 0), resultado["da_analise"](l)["iniciais"]


def test_glosa_de_cada_paciente_igual_a_planilha(resultado):
    difs = []
    for l in resultado["linhas"]:
        e = resultado["da_analise"](l)
        if abs(l.resultado.glosa - e["glosa"]) > 0.005 or abs(l.resultado.aprovado - e["aprovado"]) > 0.005:
            difs.append(f"nº {e['ordem']} {e['iniciais']}: sistema glosa {l.resultado.glosa:.2f} / aprovado "
                        f"{l.resultado.aprovado:.2f} × planilha {e['glosa']:.2f} / {e['aprovado']:.2f}")
    assert not difs, f"{len(difs)} diferença(s):\n" + "\n".join(difs)


def test_totais_do_mes(resultado):
    """Planilha: cobrado R$ 146.906,40; glosa R$ 5.132,48; aprovado R$ 141.773,92."""
    t = servico.totais(resultado["linhas"])
    assert (t.n, t.cobrado, t.glosado, t.aprovado) == (20, pytest.approx(146906.40), pytest.approx(5132.48),
                                                       pytest.approx(141773.92))


def test_imr_2_por_cento(resultado):
    """Planilha: DESCONTO IMR 2% = R$ 2.835,48; total a pagar R$ 138.938,44. Tempo médio 489/20 = 24,45 dias (conforme);
    itens do pacote executados abaixo de 79% (totalmente inconforme, 2%)."""
    imr = servico.calcular_imr(resultado["conn"], resultado["cid"], resultado["p"], resultado["linhas"])
    i1, i2, i3, i4 = imr.indicadores
    assert (i1.resultado, i1.desconto) == (pytest.approx(24.45), 0.0)
    assert i3.resultado <= 79 and i3.desconto == 0.02
    assert (i2.desconto, i4.desconto) == (0.0, 0.0)
    assert (imr.percentual, imr.desconto) == (pytest.approx(0.02), pytest.approx(2835.48))
    assert round(141773.92 - imr.desconto, 2) == pytest.approx(138938.44)


def test_saidas_do_hc_cirurgia_geral(resultado):
    import io

    from nucleo import relatorio, saida_analise, saida_gacac
    conn, cid, p, linhas = resultado["conn"], resultado["cid"], resultado["p"], resultado["linhas"]
    comp = servico.competencia(conn, cid)
    imr = servico.calcular_imr(conn, cid, p, linhas)
    ws = openpyxl.load_workbook(io.BytesIO(saida_analise.exportar(linhas, comp, imr, p, conn))).active
    assert ws.cell(1, 1).value == "HOSPITAL DAS CLINICAS E PRONTO SOCORRO DE FRATURAS DE CEILANDIA LTDA"
    assert "CIRURGIA GERAL" in str(ws.cell(2, 1).value)
    blocos = {b.pacote_id: b for b in saida_gacac.montar(linhas, p, servico.data_ref(comp))}
    assert blocos[3].total("valor_apresentado") == 0          # nenhuma bilateral em Julho/26
    assert round(sum(b.total("valor_apresentado") for b in blocos.values()), 2) == pytest.approx(146906.40)
    assert round(sum(b.total("valor_glosado") for b in blocos.values()), 2) == pytest.approx(5132.48)
    telas = [l for l in blocos[4].linhas if l.sigtap == "EXTRA-opme"]
    assert [(l.qtd_apresentada, l.valor_apresentado, l.valor_glosado) for l in telas] == [(2, 204.00, 0.0)]
    html = relatorio.gerar_html(relatorio.montar(conn, cid, p))
    assert "055147/2025" in html and "08/2025" in html and "055157/2025" not in html
