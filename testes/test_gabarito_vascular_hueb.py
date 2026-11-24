"""Gabarito do HUEB Vascular (contrato 055047/2025): Junho/26 auditado à mão (docs/plano_contrato_vascular_hueb.md).

Refaz a competência do zero, como o auditor faria no sistema:
1. importa a planilha de ENTRADA real do hospital (junho/2026, 27 pacientes) num banco temporário;
2. confere cada paciente pela aba Junho2026 da análise dos auditores, cruzando pela chave SISREG:
   - coluna "ITENS NÃO ENTREGUES" (Doppler, consulta pós, OCI): documento ausente; os auditores anotaram
     "porém, não a cobrou" em todos, então os itens cobrados são o pacote menos os não entregues (o teste confere que
     essa conta fecha com o valor cobrado de cada paciente). É a correção que o auditor faz na tela de itens quando a
     OBSERVAÇÃO do hospital está incompleta (paciente 27: cobrou os Doppler sem citar na OBSERVAÇÃO);
   - o resto presente; data da descrição cirúrgica = admissão;
3. valida, decide cada apontamento pelo efeito proposto e compara com a planilha, centavo a centavo.

IMR 3 (Pedro, 24/11/2026: como no HC Ceilândia, abaixo de 85% → 2%): 151 ÷ 189 = 79,89% → 2%.

As planilhas têm dados de saúde e ficam fora do repositório e do OneDrive. A variável
FISCALIZACAO_GABARITO_VASCULAR_HUEB aponta a pasta com entrada_06-2026.xlsx e analise_auditores_055047.xlsx.
Sem ela, o teste é pulado.
"""
from __future__ import annotations

import os
import sys
from datetime import date, datetime
from pathlib import Path

import openpyxl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import banco, servico  # noqa: E402
from nucleo.importar import gravar, ler_planilha  # noqa: E402
from nucleo.parametros import carregar  # noqa: E402
from nucleo.regras import DECISAO_PROPOSTA  # noqa: E402

CONTRATO = "055047-2025"
ABA = "Junho2026"
HOJE = date(2026, 11, 24)
SIG_CONSULTA, SIG_OCI, SIG_PROC, SIG_DOPPLER = "03.01.01.007-2", "09.02.01.001-8", "04.06.02.056-6", "02.05.01.004-0"


def _pasta() -> Path | None:
    v = os.environ.get("FISCALIZACAO_GABARITO_VASCULAR_HUEB")
    return Path(v) if v else None


def _data(v):
    return v.date() if isinstance(v, datetime) else (v if isinstance(v, date) else None)


def ler_analise(arq: Path) -> dict[str, dict]:
    """Chave SISREG -> linha da aba Junho2026 (só os campos que o teste usa)."""
    rows = list(openpyxl.load_workbook(arq, read_only=True, data_only=True)[ABA].iter_rows(values_only=True))
    cab = [str(x or "").strip().replace("\n", " ") for x in rows[1]]
    c = {n: i for i, n in enumerate(cab)}
    out = {}
    for r in rows[2:]:
        if not (r and isinstance(r[0], (int, float)) and r[c["NÚMERO CHAVE SISREG"]]):
            continue
        out[str(int(r[c["NÚMERO CHAVE SISREG"]]))] = {
            "ordem": int(r[0]), "data_sisreg": _data(r[c["DATA SISREG"]]),
            "pre": _data(r[c["DATA DA CONSULTA PRÉ-OPERATÓRIA"]]), "admissao": _data(r[c["DATA DA ADMISSÃO"]]),
            "pos": _data(r[c["DATA DA CONSULTA PÓS-OPERATÓRIA"]]),
            "empresa": float(r[c["VALOR  EMPRESA"]]), "glosado": float(r[c["VALOR GLOSADO"]] or 0),
            "aprovado": float(r[c["VALOR TÉCNICO APROVADO"]]), "observacao": str(r[c["OBSERVAÇÕES"]] or ""),
            "realizados": int(r[c["ITENS REALIZADOS  DO PACOTE"]]), "previstos": int(r[c["ITENS PREVISTOS DO PACOTE"]]),
            "nao_entregues": str(r[c["ITENS NÃO ENTREGUES"]] or "").lower(),
        }
    return out


def conferencia_pelos_auditores(l: dict, p) -> tuple[dict[str, dict], dict[str, int], dict[str, list[str]]]:
    """(checklist, itens cobrados, documentos cobrados) do paciente pelo que os auditores anotaram."""
    ne = l["nao_entregues"]
    sem_doppler, sem_pos, sem_oci = "doppler" in ne, "pós" in ne, "oci" in ne
    docs = {d.id: {"status": "presente"} for d in p.documentos_do_pacote(1)}
    docs["declaracao_obito"] = {"status": "nao_se_aplica"}
    docs["anamnese_pre"]["data_documento"] = l["pre"].isoformat() if l["pre"] else None
    docs["descricao_cirurgica"]["data_documento"] = l["admissao"].isoformat()
    if sem_pos:
        docs["consulta_pos_1"] = {"status": "ausente"}
    elif l["pos"]:
        docs["consulta_pos_1"]["data_documento"] = l["pos"].isoformat()
    if sem_doppler:
        docs["doppler_direita"] = docs["doppler_esquerda"] = {"status": "ausente"}
    if sem_oci:
        docs["risco_cirurgico"] = {"status": "ausente"}
        docs["apac_risco"] = {"status": "ausente"}
    consultas = ["anamnese_pre", "pre_anestesica"] + ([] if sem_pos else ["consulta_pos_1"])
    cobrados = {SIG_CONSULTA: len(consultas), SIG_PROC: 1, SIG_OCI: 0 if sem_oci else 1,
                SIG_DOPPLER: 0 if sem_doppler else 2}
    documentos = {SIG_CONSULTA: consultas, SIG_PROC: ["descricao_cirurgica"],
                  SIG_OCI: [] if sem_oci else ["risco_cirurgico"],
                  SIG_DOPPLER: [] if sem_doppler else ["doppler_direita", "doppler_esquerda"]}
    return docs, cobrados, documentos


@pytest.fixture(scope="module")
def resultado(tmp_path_factory):
    pasta = _pasta()
    if pasta is None:
        pytest.skip("FISCALIZACAO_GABARITO_VASCULAR_HUEB não definida (entrada e análise de junho do HUEB Vascular)")
    p = carregar(CONTRATO)
    analise = ler_analise(pasta / "analise_auditores_055047.xlsx")
    leitura = ler_planilha(str(pasta / "entrada_06-2026.xlsx"))
    tmp = tmp_path_factory.mktemp("vascular_hueb")
    conn = banco.conectar(tmp / "hueb_vascular.db", CONTRATO)
    banco.sincronizar_parametros(conn, p)
    cid = gravar(conn, leitura.cabecalho, leitura.linhas, p, leitura.arquivo, leitura.total_declarado, None, None, 0)
    pac = p.pacotes[1]
    ref = servico.data_ref(servico.competencia(conn, cid))
    valores = {i.sigtap: i.valor(ref) for i in pac.itens}
    soma_cobrados = {}
    for at in servico.atendimentos(conn, cid):
        l = analise[str(at["chave_sisreg"]).strip()]
        docs, cobrados, documentos = conferencia_pelos_auditores(l, p)
        servico.salvar_documentos(conn, at["id"], docs)
        servico.salvar_cobrados(conn, at["id"], cobrados, valores, documentos)
        soma_cobrados[l["ordem"]] = (round(sum(q * valores[s] for s, q in cobrados.items()), 2), l["empresa"])
        servico.salvar_atendimento(conn, at["id"], {
            "status": "conferido", "risco_cardiologista": 1,
            "data_autorizacao": l["data_sisreg"].isoformat() if l["data_sisreg"] else None})
    servico.validar_competencia(conn, cid, p, HOJE)
    for at in servico.atendimentos(conn, cid):
        for ap in servico.apontamentos(conn, at["id"]):
            if ap["efeito"] != "bloqueio":
                servico.decidir(conn, at["id"], ap, DECISAO_PROPOSTA[ap["efeito"]], p=p)
    linhas = servico.analise(conn, cid, p)
    por_ordem = {l["ordem"]: l for l in analise.values()}
    chave_ordem = {str(k): v["ordem"] for k, v in analise.items()}
    return {"p": p, "conn": conn, "cid": cid, "linhas": linhas, "analise": por_ordem, "leitura": leitura,
            "ordem": lambda l: chave_ordem[str(l.at["chave_sisreg"]).strip()], "soma_cobrados": soma_cobrados}


def test_entrada_real_importada(resultado):
    cab = resultado["leitura"].cabecalho
    assert (cab.contrato, cab.rotulo) == ("055047/2025", "06/2026")
    assert len(resultado["linhas"]) == len(resultado["analise"]) == 27
    assert resultado["leitura"].total_declarado == pytest.approx(88626.35)


def test_itens_cobrados_fecham_com_o_valor_cobrado(resultado):
    """O pacote menos os itens não entregues dá exatamente o valor cobrado de cada paciente."""
    difs = {o: v for o, v in resultado["soma_cobrados"].items() if abs(v[0] - v[1]) > 0.005}
    assert not difs, difs


def test_sem_bloqueio_nem_pendencia(resultado):
    for l in resultado["linhas"]:
        assert (l.bloqueios, l.pendentes) == (0, 0), resultado["ordem"](l)


def test_glosa_de_cada_paciente_igual_a_planilha(resultado):
    difs = []
    for l in resultado["linhas"]:
        esperado = resultado["analise"][resultado["ordem"](l)]
        if abs(l.resultado.glosa - esperado["glosado"]) > 0.005 or abs(l.resultado.aprovado - esperado["aprovado"]) > 0.005:
            difs.append(f"{resultado['ordem'](l)}: sistema glosa {l.resultado.glosa:.2f} / aprovado "
                        f"{l.resultado.aprovado:.2f} × planilha {esperado['glosado']:.2f} / {esperado['aprovado']:.2f}")
    assert not difs, "\n".join(difs)


def test_totais_do_mes(resultado):
    t = servico.totais(resultado["linhas"])
    assert (t.n, t.cobrado, t.glosado, t.aprovado) == (27, pytest.approx(88626.35), pytest.approx(0.0),
                                                       pytest.approx(88626.35))


def test_itens_realizados_de_cada_paciente(resultado):
    difs = [(resultado["ordem"](l), l.realizados, resultado["analise"][resultado["ordem"](l)]["realizados"])
            for l in resultado["linhas"]
            if (l.realizados, l.previstos) != (resultado["analise"][resultado["ordem"](l)]["realizados"], 7)]
    assert not difs, difs


def test_imr3_abaixo_de_85_desconta_2(resultado):
    imr = servico.calcular_imr(resultado["conn"], resultado["cid"], resultado["p"], resultado["linhas"])
    i1, _, i3, _ = imr.indicadores
    assert i1.denominador == 27
    assert (i3.numerador, i3.denominador) == (151, 189)
    assert i3.resultado == pytest.approx(79.89)
    assert i3.desconto == pytest.approx(0.02)        # 79,89% está no vão 79–85%: totalmente inconforme


def test_saidas_do_hueb_vascular(resultado):
    """Saída de análise, GACAC e relatório analítico com o cabeçalho do HUEB Vascular, fechando entre si."""
    import io

    from nucleo import relatorio, saida_analise, saida_gacac
    conn, cid, p, linhas = resultado["conn"], resultado["cid"], resultado["p"], resultado["linhas"]
    comp = servico.competencia(conn, cid)
    imr = servico.calcular_imr(conn, cid, p, linhas)
    ws = openpyxl.load_workbook(io.BytesIO(saida_analise.exportar(linhas, comp, imr, p, conn))).active
    assert ws.cell(1, 1).value == "HOSPITAL HUEB LTDA" and "CIRURGIA VASCULAR" in str(ws.cell(2, 1).value)
    assert "055047/2025" in str(ws.cell(3, 1).value)
    blocos = saida_gacac.montar(linhas, p, servico.data_ref(comp))
    assert saida_gacac.total_aprovado(blocos) == pytest.approx(88626.35)
    html = relatorio.gerar_html(relatorio.montar(conn, cid, p))
    assert "055047/2025" in html and "04/2025" in html
