"""Gabarito do São Mateus Vascular (contrato 055176/2025): Julho/26 e Agosto/26 auditados à mão
(docs/plano_contrato_vascular_saomateus.md).

A planilha dos auditores não tem setembro (o mês da entrada real que o hospital mandou). Como no HC Ceilândia e no
São Mateus - Cirurgia Geral, a ENTRADA é montada a partir da análise (nome, chave, AIH, SIGTAP, datas e VALOR EMPRESA),
no formato do São Mateus, e a competência é refeita do zero, como o auditor faria no sistema:
1. importa a entrada montada num banco temporário;
2. confere cada paciente pelo que os auditores escreveram:
   - Julho/26: a coluna CONFERÊNCIA é um checklist ("Consulta Pré Anestesica: NÃO ENVIADA", "USG Doppler (bilateral):
     NÃO ENVIADO", "Documento de identificação: ILEGÍVEL", "Cirurgia: ... UNILATERAL - À Direita", "OCI: ... não foi
     emitido o laudo do risco cirúrgico");
   - Agosto/26: a OBSERVAÇÃO em texto ("não encaminhou o laudo do Doppler");
3. valida, decide cada apontamento pelo efeito proposto e compara glosa e aprovado de cada paciente, centavo a centavo.

O IMR não é comparado com a planilha (como no HC Ceilândia e no Lago Sul): o teste confere a conta do sistema pelas
regras do contrato. Em Agosto/26 a planilha aplicou 4% (parece 1 − 108/112 arredondado); a cláusula dá 1% para 85–99%.

As planilhas têm dados de saúde e ficam fora do repositório e do OneDrive. A variável
FISCALIZACAO_GABARITO_VASCULAR_SAOMATEUS aponta a pasta com analise_auditores_055176.xlsx. Sem ela, o teste é pulado.
"""
from __future__ import annotations

import json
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

CONTRATO = "055176-2025"
ARQUIVO = "analise_auditores_055176.xlsx"
HOJE = date(2026, 12, 7)
SIGTAP_BILATERAL = "04.06.02.056-6"

# Erros de digitação da ANÁLISE (não do hospital), corrigidos ao montar a entrada:
#   Julho nº 33: alta 24/04/2026, antes da admissão de 24/07/2026 → alta = admissão.
#   Agosto nº 13 (P.D.D.O.): SIGTAP 04.06.02.057-4 (UNILATERAL) na análise, mas VALOR EMPRESA e aprovado de R$ 3.442,81
#   e a OBSERVAÇÃO não fala de unilateral → vale a OBSERVAÇÃO (bilateral, glosa 0), como no Lago Sul (Pedro, 25/11/2026).
SIGTAP_CORRIGIDO = {("Agosto2026", 13)}


def _pasta() -> Path | None:
    v = os.environ.get("FISCALIZACAO_GABARITO_VASCULAR_SAOMATEUS")
    return Path(v) if v else None


def _data(v) -> date | None:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if isinstance(v, str) and re.fullmatch(r"\s*\d{2}/\d{2}/\d{4}\s*", v):
        return datetime.strptime(v.strip(), "%d/%m/%Y").date()
    return None


def _num(v) -> float:
    """3442.81, "$3,442.81" e "R$ 0.00" (a linha 41 de julho veio como texto, no formato americano)."""
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v or "0").replace("R$", "").replace("$", "").strip()
    if "," in s and "." in s and s.rfind(".") > s.rfind(","):
        s = s.replace(",", "")
    elif "," in s:
        s = s.replace(".", "").replace(",", ".")
    return float(s or 0)


def _chave(v) -> str:
    return str(v or "").split(".")[0].strip()


def ler_analise(arq: Path, aba: str) -> list[dict]:
    rows = list(openpyxl.load_workbook(arq, read_only=True, data_only=True)[aba].iter_rows(values_only=True))
    i_cab = next(i for i, r in enumerate(rows) if r and str(r[0] or "").strip() == "Nº")
    cab = [normalizar(str(x or "").replace("\n", " ")) for x in rows[i_cab]]

    def col(*nomes):
        for n in nomes:
            if normalizar(n) in cab:
                return cab.index(normalizar(n))
        raise KeyError(nomes)

    c = {"nome": col("NOME"), "iniciais": col("INICIAIS"), "chave": col("CHAVE SISREG"), "sigtap": col("CÓDIGO SIGTAP"),
         "aih": col("AIH"), "pre": col("DATA DA CONSULTA PRÉ-OPERATÓRIA"), "admissao": col("DATA DA ADMISSÃO"),
         "alta": col("DATA ALTA"), "pos": col("DATA DA CONSULTA PÓS-OPERATÓRIA"), "empresa": col("VALOR EMPRESA"),
         "glosado": col("VALOR GLOSADO", "VALOR DE GLOSA"), "aprovado": col("VALOR TÉCNICO APROVADO"),
         "obs": col("OBSERVAÇÕES")}
    c_aut = cab.index(normalizar("DATA APROVAÇÃO DA CHAVE SISREG")) if normalizar(
        "DATA APROVAÇÃO DA CHAVE SISREG") in cab else None
    c_conf = cab.index("CONFERENCIA") if "CONFERENCIA" in cab else None
    out = []
    for r in rows[i_cab + 1:]:
        if not (r and isinstance(r[0], (int, float)) and r[c["nome"]]):
            continue
        a = {"aba": aba, "ordem": int(r[0]), "nome": str(r[c["nome"]]).strip(), "iniciais": r[c["iniciais"]],
             "chave": _chave(r[c["chave"]]), "sigtap": str(r[c["sigtap"]]).strip(), "aih": _chave(r[c["aih"]]),
             "pre": _data(r[c["pre"]]), "admissao": _data(r[c["admissao"]]), "alta": _data(r[c["alta"]]),
             "pos": _data(r[c["pos"]]), "empresa": _num(r[c["empresa"]]), "glosado": _num(r[c["glosado"]]),
             "aprovado": _num(r[c["aprovado"]]), "obs": str(r[c["obs"]] or ""),
             "conferencia": str(r[c_conf] or "") if c_conf is not None else "",
             "autorizacao": _data(r[c_aut]) if c_aut is not None else None}
        if a["alta"] and a["admissao"] and a["alta"] < a["admissao"]:     # julho nº 33: alta digitada em abril
            a["alta_da_analise"], a["alta"] = a["alta"], a["admissao"]
        if (aba, a["ordem"]) in SIGTAP_CORRIGIDO:
            a["sigtap_da_analise"], a["sigtap"] = a["sigtap"], SIGTAP_BILATERAL
        out.append(a)
    return out


def montar_entrada(analise: list[dict], destino: Path, mes: int) -> Path:
    """Planilha de entrada no formato do São Mateus (Table 1 / Table 2), com os dados da análise."""
    wb = openpyxl.Workbook()
    t1 = wb.active
    t1.title = "Table 1"
    t1.append([f"RESUMO FATURAS CIRURGIAS HOSPITAL SÃO MATEUS CONTRATO Nº 055176/2025\nCOMPETÊNCIA :{mes:02d}/2026"])
    t2 = wb.create_sheet("Table 2")
    t2.append(["Nº", "NOTA FISCAL", "NOME DO PACIENTE", "CODIGO SIGTAP", "Nº CHAVE", "AIHS",
               "DATA\nCONSULTA MEDICA PRÉ-CIRURGICA", "DATA DE ADMISSÃO", "DATA DA  ALTA",
               "DATA CONSULTA PÓS OPERATÓRIA", "PROCEDIMENTO", "VALOR TOTAL", None, "OBSERVAÇÃO"])
    t2.merge_cells("L1:M1")
    for a in analise:
        t2.append([a["ordem"], None, a["nome"], a["sigtap"].replace(".", ""), int(a["chave"]), a["aih"], a["pre"],
                   a["admissao"], a["alta"], a["pos"], "VARIZES BILATERAL", "R$", a["empresa"], None])
    t2.append([None] * 11 + [f"R$ {sum(a['empresa'] for a in analise):,.2f}".replace(",", "X").replace(".", ",")
                             .replace("X", "."), None, None])
    arq = destino / f"entrada_{mes:02d}-2026_montada.xlsx"
    wb.save(arq)
    return arq


# Rótulos do checklist da coluna CONFERÊNCIA (julho) → documento do sistema
DOCUMENTO_DO_ROTULO = {
    "SISREG": "sisreg", "AIH": "aih", "APAC": "apac_risco", "TCLE": "tcle", "DOCUMENTO DE IDENTIFICACAO": "doc_foto",
    "BOLETIM ANESTESICO": "boletim_anestesico", "RESUMO DE ALTA": "evolucao_alta", "PESQUISA DE SATISFACAO": None,
    "OCI": "risco_cirurgico", "CONSULTA PRE OP": "anamnese_pre", "CONSULTA PRE ANESTESICA": "pre_anestesica",
    "CIRURGIA": "descricao_cirurgica", "CONSULTA POS OP": "consulta_pos_1", "USG DOPPLER (BILATERAL)": "doppler",
}


def lado_unilateral(texto: str) -> str | None:
    t = normalizar(texto)
    if "UNILATERAL" not in t:
        return None
    m = re.search(r"\b(MID|MIE)\b\s*\(\s*UNILATERAL", t) or re.search(r"UNILATERAL[^/]*?(DIREITA|ESQUERDA)", t)
    assert m, f"unilateral sem lado: {texto[:120]!r}"
    return "direita" if m.group(1) in ("MID", "DIREITA") else "esquerda"


def conferencia(a: dict, p) -> tuple[dict, dict]:
    """(checklist, correções) pelo que os auditores escreveram."""
    docs = {d.id: {"status": "presente"} for d in p.documentos_do_pacote(1)}
    docs["declaracao_obito"] = {"status": "nao_se_aplica"}
    correcoes: dict = {}
    if a["conferencia"]:                       # julho: checklist estruturado
        for linha in a["conferencia"].splitlines():
            m = re.match(r"\s*([^:]+):\s*(.*)", linha)
            if not m:
                continue
            rotulo, valor = normalizar(m.group(1)), normalizar(m.group(2))
            if rotulo.startswith("OBS"):        # "OBS.: Enviado no prontuário um exame ... de outro paciente"
                continue
            assert rotulo in DOCUMENTO_DO_ROTULO, f"rótulo sem documento: {linha!r}"
            doc = DOCUMENTO_DO_ROTULO[rotulo]
            if doc is None:
                continue
            if doc == "doppler":
                if valor.startswith("NAO ENVIAD"):
                    docs["doppler_direita"] = docs["doppler_esquerda"] = {"status": "ausente"}
            elif doc == "risco_cirurgico":
                if "NAO FOI EMITIDO" in valor or "NAO HA REGISTRO DE AVALIACAO OU EMISSAO" in valor:
                    docs[doc] = {"status": "ausente"}
            elif doc == "descricao_cirurgica":
                lado = lado_unilateral(m.group(2) + " " + a["obs"])
                if lado:
                    correcoes["lateralidade"] = lado
            elif valor.startswith("NAO ENVIAD"):
                docs[doc] = {"status": "ausente"}
            elif not valor.startswith("OK") and not re.match(r"\d{2}/\d{2}/\d{4}", valor):
                # "ILEGÍVEL", "SEM CARIMBO...", "Assinado por outra pessoa..."; a data sozinha é o documento recebido
                # (nº 34: "Consulta pós op: 10/08/2026 - Registrado ... Trombose Venosa Profunda", sem glosa)
                docs[doc] = {"status": "irregular", "motivo_irregularidade": m.group(2).strip()[:80]}
    else:                                      # agosto: texto livre
        obs = normalizar(a["obs"])
        if "NAO ENCAMINHOU O LAUDO DO DOPPLER" in obs:
            docs["doppler_direita"] = docs["doppler_esquerda"] = {"status": "ausente"}
        if "TCLE ASSINADO POR OUTRA PESSOA" in obs:
            docs["tcle"] = {"status": "irregular", "motivo_irregularidade": "assinado por outra pessoa"}
    for doc, data in (("anamnese_pre", a["pre"]), ("descricao_cirurgica", a["admissao"]),
                      ("consulta_pos_1", a["pos"])):
        if docs[doc]["status"] == "presente" and data:
            docs[doc]["data_documento"] = data.isoformat()
    return docs, correcoes


def itens_feitos(docs: dict) -> int:
    """Conta à mão do IMR 3: 7 itens (3 consultas, risco, cirurgia, 2 Doppler) menos os sem comprovante."""
    return 7 - sum(docs[d]["status"] == "ausente" for d in ("anamnese_pre", "pre_anestesica", "consulta_pos_1",
                                                             "risco_cirurgico", "descricao_cirurgica",
                                                             "doppler_direita", "doppler_esquerda"))


def processar(analise: list[dict], tmp: Path, mes: int) -> dict:
    p = carregar(CONTRATO)
    leitura = ler_planilha(str(montar_entrada(analise, tmp, mes)))
    conn = banco.conectar(tmp / f"saomateus_vascular_{mes:02d}.db", CONTRATO)
    banco.sincronizar_parametros(conn, p)
    cid = gravar(conn, leitura.cabecalho, leitura.linhas, p, leitura.arquivo, leitura.total_declarado, None, None, 0)
    por_chave = {a["chave"]: a for a in analise}
    assert len(por_chave) == len(analise)
    itens = {}
    for at in servico.atendimentos(conn, cid):
        a = por_chave[_chave(at["chave_sisreg"])]
        docs, correcoes = conferencia(a, p)
        servico.salvar_documentos(conn, at["id"], docs)
        campos = {"status": "conferido", "risco_cardiologista": 1}
        if a["autorizacao"]:
            campos["data_autorizacao"] = a["autorizacao"].isoformat()
        if correcoes:
            campos["correcoes"] = json.dumps(correcoes)
        servico.salvar_atendimento(conn, at["id"], campos)
        itens[a["ordem"]] = itens_feitos(docs)
    servico.validar_competencia(conn, cid, p, HOJE)
    for at in servico.atendimentos(conn, cid):
        for ap in servico.apontamentos(conn, at["id"]):
            if ap["efeito"] != "bloqueio":
                servico.decidir(conn, at["id"], ap, DECISAO_PROPOSTA[ap["efeito"]], p=p)
    linhas = servico.analise(conn, cid, p)
    return {"p": p, "conn": conn, "cid": cid, "linhas": linhas, "leitura": leitura, "analise": analise, "itens": itens,
            "da_analise": lambda lin: por_chave[_chave(lin.at["chave_sisreg"])]}


@pytest.fixture(scope="module", params=[("Julho2026", 7), ("Agosto2026", 8)], ids=["julho", "agosto"])
def resultado(request, tmp_path_factory):
    pasta = _pasta()
    if pasta is None:
        pytest.skip("FISCALIZACAO_GABARITO_VASCULAR_SAOMATEUS não definida (análise de julho e agosto do São Mateus)")
    aba, mes = request.param
    analise = ler_analise(pasta / ARQUIVO, aba)
    return {"aba": aba, "mes": mes, **processar(analise, tmp_path_factory.mktemp(f"sm_vascular_{mes}"), mes)}


# (pacientes, cobrado, glosa, aprovado) da planilha dos auditores; a soma das linhas confere com o total
TOTAIS = {"Julho2026": (41, 141155.21, 22881.64, 118273.57), "Agosto2026": (16, 55084.96, 462.44, 54622.52)}


def test_entrada_montada_importada_sem_erro(resultado):
    l = resultado["leitura"]
    assert (l.cabecalho.contrato, l.cabecalho.rotulo) == ("055176/2025", f"{resultado['mes']:02d}/2026")
    assert len(resultado["linhas"]) == len(resultado["analise"]) == TOTAIS[resultado["aba"]][0]
    probs = validar_linhas(l.linhas, resultado["p"], hoje=HOJE, data_ref=date(2026, resultado["mes"], 1))
    assert not [m for pr in probs for n, m in pr if n == "erro"]


def test_sem_bloqueio_nem_pendencia(resultado):
    for l in resultado["linhas"]:
        assert (l.bloqueios, l.pendentes) == (0, 0), resultado["da_analise"](l)["ordem"]


def test_glosa_de_cada_paciente_igual_a_planilha(resultado):
    difs = []
    for l in resultado["linhas"]:
        e = resultado["da_analise"](l)
        if abs(l.resultado.glosa - e["glosado"]) > 0.005 or abs(l.resultado.aprovado - e["aprovado"]) > 0.005:
            difs.append(f"{resultado['aba']} nº {e['ordem']}: sistema glosa {l.resultado.glosa:.2f} / aprovado "
                        f"{l.resultado.aprovado:.2f} × planilha {e['glosado']:.2f} / {e['aprovado']:.2f}")
    assert not difs, "\n".join(difs)


def test_totais_do_mes(resultado):
    n, cobrado, glosado, aprovado = TOTAIS[resultado["aba"]]
    assert round(sum(a["glosado"] for a in resultado["analise"]), 2) == pytest.approx(glosado)
    t = servico.totais(resultado["linhas"])
    assert (t.n, t.cobrado, t.glosado, t.aprovado) == (n, pytest.approx(cobrado), pytest.approx(glosado),
                                                       pytest.approx(aprovado))


def test_imr_pelas_regras_do_contrato(resultado):
    """Os pacientes com glosa total saem dos 4 indicadores (Pedro, 08/12/2026). IMR 1: média (cirurgia − consulta
    pré) ≤ 30 dias. IMR 3: itens feitos ÷ 7 por paciente; de 85% a 99% → 1%.
    Julho: sem os 4 de glosa total (documento ilegível), a média vai a 30,19 dias → 4% no IMR 1; total 5% (a planilha
    deu 1%, com todos os pacientes; Pedro confirmou os 5%). Agosto: sem glosa total, 23,75 dias e 108/112 → 1%."""
    imr = servico.calcular_imr(resultado["conn"], resultado["cid"], resultado["p"], resultado["linhas"])
    i1, _, i3, _ = imr.indicadores
    fica = [resultado["da_analise"](l) for l in resultado["linhas"] if not l.resultado.glosa_total]
    n = len(fica)
    dias = [(a["admissao"] - a["pre"]).days for a in fica]
    assert i1.denominador == n and i1.resultado == pytest.approx(round(sum(dias) / n, 2))
    feitos = sum(resultado["itens"][a["ordem"]] for a in fica)
    assert (i3.numerador, i3.denominador) == (feitos, 7 * n)
    assert 0.85 <= feitos / (7 * n) < 1 and i3.desconto == pytest.approx(0.01)
    if resultado["aba"] == "Julho2026":
        assert (n, i1.resultado, i1.desconto) == (37, pytest.approx(30.19), 0.04)
        assert (feitos, 7 * n) == (234, 259)
        assert (imr.percentual, imr.desconto) == (pytest.approx(0.05), pytest.approx(5913.68))
    else:
        assert (n, i1.resultado, i1.desconto) == (16, pytest.approx(23.75), 0.0)
        assert (feitos, 7 * n) == (108, 112)


def test_erros_da_analise_corrigidos(resultado):
    corrigidos = sorted((a["ordem"], k) for a in resultado["analise"]
                        for k in ("alta_da_analise", "sigtap_da_analise") if k in a)
    assert corrigidos == {"Julho2026": [(33, "alta_da_analise")],
                          "Agosto2026": [(13, "sigtap_da_analise")]}[resultado["aba"]]


def test_saidas_do_sao_mateus_vascular(resultado):
    import io

    from nucleo import relatorio, saida_analise, saida_gacac
    conn, cid, p, linhas = resultado["conn"], resultado["cid"], resultado["p"], resultado["linhas"]
    comp = servico.competencia(conn, cid)
    imr = servico.calcular_imr(conn, cid, p, linhas)
    ws = openpyxl.load_workbook(io.BytesIO(saida_analise.exportar(linhas, comp, imr, p, conn))).active
    assert ws.cell(1, 1).value == "HOSPITAL SÃO MATEUS" and "CIRURGIA VASCULAR" in str(ws.cell(2, 1).value)
    assert str(ws.cell(3, 1).value) == "Edital de Credenciamento nº 04/2025 - Contrato Nº 055176/2025 - 1º Termo Aditivo"
    blocos = saida_gacac.montar(linhas, p, servico.data_ref(comp))
    assert saida_gacac.total_aprovado(blocos) == pytest.approx(TOTAIS[resultado["aba"]][3])
    html = relatorio.gerar_html(relatorio.montar(conn, cid, p))
    assert "055176/2025" in html and "04/2025" in html
