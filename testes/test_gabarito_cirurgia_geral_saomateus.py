"""Gabarito do São Mateus - Cirurgia Geral (contrato 055157/2025): Julho/26 auditado à mão
(docs/plano_contrato_cirurgia_geral_saomateus.md).

A entrada de Julho/26 do hospital não veio; ela é MONTADA a partir da própria análise dos auditores (aba JULHO2026:
nome, AIH, chave, SIGTAP, datas e VALOR EMPRESA, já com a tela), no formato da planilha do São Mateus, e passa pelo
importador como uma planilha real (como no HC Ceilândia). Depois:
1. confere cada paciente pelas OBSERVAÇÕES dos auditores ("- OCI: Não apresentada. Gera glosa de R$ 130,00.",
   "- OPME: ... Anexado lacre da tela", "Prontuário não apresentado"), com a data de aprovação da chave SISREG;
2. decide pela proposta, menos o que o auditor decidiu à parte: boletim anestésico ilegível (glosa do total), cirurgia
   bilateral feita de um lado só (lado marcado na conferência → R26);
3. compara glosa e aprovado de cada paciente, centavo a centavo, e os totais.

A entrada real de Agosto/26 (ainda não auditada) só testa a leitura: 129 pacientes, sem erro.

As planilhas têm dados de saúde e ficam fora do repositório e do OneDrive. A variável
FISCALIZACAO_GABARITO_CIRURGIA_GERAL_SAOMATEUS aponta a pasta com julho-2026\\analise_auditores_055157.xlsx e
agosto-2026\\entrada_08-2026.xlsx. Sem ela, o teste é pulado.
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

CONTRATO = "055157-2025"
ABA = "JULHO2026"
HOJE = date(2026, 11, 26)

# Rótulo da OBSERVAÇÃO (normalizado, sem "1A"/"2A") -> documento do checklist
DOCUMENTO_DO_ROTULO = {
    "SISREG": "sisreg", "AIH": "aih", "DOC PESSOAL": "doc_foto", "TCLE": "tcle", "APAC": "apac_risco",
    "CONSULTA PRE-OPERATORIA": "anamnese_pre", "OCI": "risco_cirurgico", "CONSULTA PRE-ANESTESICA": "pre_anestesica",
    "DESCRICAO CIRURGICA": "descricao_cirurgica", "BOLETIM DE ANESTESIA": "boletim_anestesico",
    "RESUMO CLINICO": "resumo_clinico", "RELATORIO DE ALTA": "resumo_alta", "RELATORIO MEDICO DE ALTA": "resumo_alta",
    "PESQUISA DE SATISFACAO": "pesquisa_satisfacao", "LAUDO DO ANATOMOPATOLOGICO": "anatomopatologico",
    "CONSULTA POS-OPERATORIA": "consulta_pos_1", "CONSULTA POS OPERATORIA": "consulta_pos_1",
    "1A CONSULTA POS OPERATORIA EM ATE 10 DIAS": "consulta_pos_1",
    "1A CONSULTA POS-OPERATORIA EM ATE 10 DIAS": "consulta_pos_1",
    "2A CONSULTA POS-RESULTADO DO AP": "consulta_pos_2",
}
# Linha sem texto depois dos dois-pontos ("- Consulta pré-operatória:", "- DOC pessoal:"): recebido — a glosa e os
# itens da análise mostram que o auditor não glosou por isso (J.D.R.N.: a glosa de R$ 100 é da consulta pós).

# Erros de digitação da ANÁLISE (não do hospital), corrigidos ao montar a entrada / na conferência:
#   - 5 colecistectomias com o SIGTAP de hérnia na coluna "CÓDIGO SIGTAP" (procedimento e valor de colecistectomia,
#     R$ 7.923,90): P.G.C., R.B.D.O., S.C.D.M., S.D.D.N., W.P.D.A. → SIGTAP da colecistectomia;
#   - 2 hernioplastias inguinais unilaterais (procedimento e valor de unilateral, R$ 5.755,00 com a tela) com o SIGTAP
#     da umbilical: O.V.D.S. e R.E.A.D.S. → SIGTAP da unilateral (Pedro, 26/11/2026: o hospital cobra mesmo a
#     hérnia inguinal/crural unilateral; o SIGTAP da análise estava errado). Antes da R30 a sobra de R$ 1.425,00 virava "1 tela" e
#     era paga inteira por acaso; com o teto (1 tela de R$ 125,00), a R08 glosaria R$ 1.300,00 (revisão v6, N.1);
#   - J.H.C.P.: alta 19/06/2026 antes da admissão 19/07/2026 → alta corrigida na tela para 19/07/2026 (R22 bloquearia).
SIGTAP_COLECISTECTOMIA = 407030034
SIGTAP_UNILATERAL, SIGTAP_UMBILICAL = 407040102, 407040129
CORRECOES_DA_ANALISE = {"J.H.C.P.": {"data_alta": "2026-07-19"}}


def _pasta() -> Path | None:
    v = os.environ.get("FISCALIZACAO_GABARITO_CIRURGIA_GERAL_SAOMATEUS")
    return Path(v) if v else None


def _data(v):
    return v.date() if isinstance(v, datetime) else (v if isinstance(v, date) else None)


def _chave(v) -> str:
    return str(v or "").split(".")[0].strip()


def ler_analise(arq: Path) -> list[dict]:
    ws = openpyxl.load_workbook(arq, data_only=True)[ABA]
    out = []
    for r in range(5, ws.max_row + 1):
        if not isinstance(ws.cell(r, 1).value, (int, float)):
            continue
        g = lambda c: ws.cell(r, c).value      # noqa: E731
        out.append({"ordem": int(g(1)), "nome": str(g(2)).strip(), "iniciais": g(3), "aih": str(g(4) or "").strip(),
                    "chave": _chave(g(5)), "data_sisreg": _data(g(6)), "sigtap": int(float(g(8))),
                    "procedimento": str(g(9) or "").replace("\n", " "), "pre": g(10), "admissao": g(11),
                    "alta": g(13), "pos": g(14), "pos_ap": g(16), "opme": g(18), "empresa": float(g(19)),
                    "glosa": float(g(21) or 0), "aprovado": float(g(22) or 0), "obs": str(g(23) or ""),
                    "itens": (g(24), g(25))})
    return out


def montar_entrada(analise: list[dict], destino: Path, numero: str = "055157/2025") -> Path:
    """Planilha de entrada no formato do São Mateus, com os dados da análise. O Lago Sul - Cirurgia Geral
    (test_gabarito_cirurgia_geral_lagosul.py) monta a mesma entrada com o número dele no cabeçalho."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append([f"RESUMO FATURAS CIRURGIAS HOSPITAL SÃO MATEUS CONTRATO Nº {numero} -SES-DF\nCOMPETÊNCIA :07/2026"])
    ws.append(["Nº", "NOTA FISCAL", "NOME DO PACIENTE", "CODIGO SIGTAP", "Nº CHAVE", "Nº DA AIH",
               "DATA CONSULTA \nMEDICA PRÉ-CIRURGICA", "DATA DE \nADMISSÃO", "DATA DA  ALTA",
               "DATA CONSULTA PÓS \nOPERATÓRIA", "PROCEDIMENTO", "VALOR SIGTAP", "VALOR TOTAL", "OBSERVAÇÃO"])
    for a in analise:
        if "COLECISTECTOMIA" in normalizar(a["procedimento"]) and a["sigtap"] != SIGTAP_COLECISTECTOMIA:
            a["sigtap_da_analise"], a["sigtap"] = a["sigtap"], SIGTAP_COLECISTECTOMIA
        elif "INGUINAL/CRURAL UNILATERAL" in normalizar(a["procedimento"]) and a["sigtap"] == SIGTAP_UMBILICAL:
            a["sigtap_da_analise"], a["sigtap"] = a["sigtap"], SIGTAP_UNILATERAL
        ws.append([a["ordem"], None, a["nome"], a["sigtap"], int(a["chave"]) if a["chave"].isdigit() else a["chave"],
                   a["aih"], a["pre"], a["admissao"], a["alta"], a["pos"], a["procedimento"], None,
                   f"R$ {a['empresa']:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."), None])
    arq = destino / "entrada_07-2026_montada.xlsx"
    wb.save(arq)
    return arq


def conferencia(a: dict, p, pacote_id: int) -> tuple[dict, dict, bool | None]:
    """(checklist, campos do atendimento, lacre da tela?) pelas OBSERVAÇÕES dos auditores."""
    docs = {d.id: {"status": "presente"} for d in p.documentos_do_pacote(pacote_id)}
    docs["declaracao_obito"] = {"status": "nao_se_aplica"}
    campos: dict = {}
    obs = a["obs"]
    if "PRONTUARIO NAO APRESENTADO" in normalizar(obs):
        return {d: {"status": "ausente"} for d in docs if d != "declaracao_obito"} | {
            "declaracao_obito": {"status": "nao_se_aplica"}}, campos, None
    lacre = None
    for linha in obs.splitlines():
        m = re.match(r"\s*-\s*([^:]+):\s*(.*)", linha)
        if not m:
            continue
        rotulo, valor = normalizar(m.group(1)), normalizar(m.group(2))
        if rotulo == "COMPLICACOES":
            if not valor.startswith("NAO HOUVE") and not valor.startswith("AVALIACAO PREJUDICADA"):
                campos["houve_complicacao"] = 1
            continue
        if rotulo == "OPME":
            # "Anexado lacre da tela" / "apresentado e cobrado apenas 01 tela" = comprovado; "lacre não foi apresentado"
            if "LACRE" in valor or "APRESENTADO E COBRADO" in valor:
                lacre = not re.search(r"LACRE NAO FOI APRESENTADO|SEM LACRE|NAO ANEXAD", valor)
            continue
        doc = DOCUMENTO_DO_ROTULO.get(rotulo)
        assert doc, f"rótulo sem documento: {linha!r}"
        if doc not in docs:
            continue
        if not valor:
            docs[doc] = {"status": "presente"}
        elif valor.startswith("NAO APRESENT") or "PACIENTE NAO COMPARECEU" in valor:
            docs[doc] = {"status": "ausente"}
        elif doc == "risco_cirurgico" and "CONSULTA CARDIOLOGICA REALIZADA EM ESTABELECIMENTO" in valor:
            docs[doc] = {"status": "irregular", "motivo_irregularidade": "consulta cardiológica feita fora do pacote"}
        elif doc == "consulta_pos_1" and "DATA POSTERIOR" in valor:
            docs[doc] = {"status": "irregular", "motivo_irregularidade": "consulta com conduta de pré-operatório"}
        elif doc == "boletim_anestesico" and ("ILEGIVEL" in valor or "ESPELHADA" in valor):
            docs[doc] = {"status": "irregular", "motivo_irregularidade": "cópia ilegível"}
        elif doc == "descricao_cirurgica" and "UNILATERAL" in valor:
            lado = "direita" if "DIREIT" in valor else "esquerda"
            campos["correcoes"] = {"lateralidade": lado}
        elif "GERA GLOSA" in valor and doc in {d.id for d in p.documentos_do_pacote(pacote_id, "item")}:
            # "OK. Sem carimbo e assinatura médica. Gera glosa de R$ 100,00." (C.D.S.S.M., pré-anestésica)
            docs[doc] = {"status": "irregular", "motivo_irregularidade": m.group(2).strip()[:80]}
    if a["iniciais"] in CORRECOES_DA_ANALISE:
        campos["correcoes"] = {**campos.get("correcoes", {}), **CORRECOES_DA_ANALISE[a["iniciais"]]}
    for doc, data in (("anamnese_pre", a["pre"]), ("descricao_cirurgica", a["admissao"]),
                      ("consulta_pos_1", a["pos"]), ("consulta_pos_2", a["pos_ap"])):
        if doc in docs and docs[doc]["status"] == "presente" and _data(data):
            docs[doc]["data_documento"] = _data(data).isoformat()
    return docs, campos, lacre


def processar(analise: list[dict], tmp: Path, contrato: str = CONTRATO, numero: str = "055157/2025") -> dict:
    """Monta a entrada, importa num banco do `contrato`, confere pelas OBSERVAÇÕES e decide como os auditores."""
    import json
    p = carregar(contrato)
    leitura = ler_planilha(str(montar_entrada(analise, tmp, numero)))
    conn = banco.conectar(tmp / "cirurgia_geral.db", contrato)
    banco.sincronizar_parametros(conn, p)
    cid = gravar(conn, leitura.cabecalho, leitura.linhas, p, leitura.arquivo, leitura.total_declarado, None, None, 0)
    por_chave_nome = {(a["chave"], normalizar(a["nome"])): a for a in analise}
    boletim_glosado = set()
    for at in servico.atendimentos(conn, cid):
        a = por_chave_nome[(_chave(at["chave_sisreg"]), normalizar(at["nome"]))]
        docs, campos, lacre = conferencia(a, p, at["pacote_id"])
        servico.salvar_documentos(conn, at["id"], docs)
        if docs.get("boletim_anestesico", {}).get("status") == "irregular":
            boletim_glosado.add(at["id"])
        corr = campos.pop("correcoes", None)
        servico.salvar_atendimento(conn, at["id"], {"status": "conferido", "risco_cardiologista": 1,
                                                    "data_autorizacao": a["data_sisreg"].isoformat()
                                                    if a["data_sisreg"] else None, **campos,
                                                    **({"correcoes": json.dumps(corr)} if corr else {})})
        extras = [dict(e) for e in conn.execute("SELECT * FROM item_extra WHERE atendimento_id=?", (at["id"],))]
        if extras:
            for e in extras:
                e["tem_justificativa"] = int(bool(lacre))
            servico.salvar_extras(conn, at["id"], extras)
    servico.validar_competencia(conn, cid, p, HOJE)
    for at in servico.atendimentos(conn, cid):
        for ap in servico.apontamentos(conn, at["id"]):
            if ap["efeito"] == "bloqueio":
                continue
            if at["id"] in boletim_glosado and ap["regra"] == "R21" and "boletim" in (ap["docs"] or ""):
                servico.decidir(conn, at["id"], ap, "glosar", valor_final=servico.total_cobrado_atendimento(conn, at["id"]),
                                justificativa="Boletim anestésico ilegível: documento integrado ao ato cirúrgico.", p=p)
            else:
                servico.decidir(conn, at["id"], ap, DECISAO_PROPOSTA[ap["efeito"]], p=p)
    linhas = servico.analise(conn, cid, p)
    return {"p": p, "conn": conn, "cid": cid, "linhas": linhas, "leitura": leitura, "analise": analise,
            "da_analise": lambda lin: por_chave_nome[(_chave(lin.at["chave_sisreg"]), normalizar(lin.at["nome"]))]}


@pytest.fixture(scope="module")
def resultado(tmp_path_factory):
    pasta = _pasta()
    if pasta is None:
        pytest.skip("FISCALIZACAO_GABARITO_CIRURGIA_GERAL_SAOMATEUS não definida (análise de julho e entrada de agosto)")
    analise = ler_analise(pasta / "julho-2026" / "analise_auditores_055157.xlsx")
    return processar(analise, tmp_path_factory.mktemp("cirurgia_geral"))


def test_entrada_montada_importada(resultado):
    l = resultado["leitura"]
    assert (l.cabecalho.contrato, l.cabecalho.rotulo) == ("055157/2025", "07/2026") and len(l.linhas) == 126
    assert round(sum(x["valor"] for x in l.linhas), 2) == pytest.approx(849729.20)
    probs = validar_linhas(l.linhas, resultado["p"], hoje=HOJE, data_ref=date(2026, 7, 1))
    assert not [m for pr in probs for n, m in pr if n == "erro"]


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
    """Planilha: cobrado R$ 849.729,20; glosa R$ 52.989,50; aprovado R$ 796.739,70."""
    t = servico.totais(resultado["linhas"])
    assert (t.n, t.cobrado, t.glosado, t.aprovado) == (126, pytest.approx(849729.20), pytest.approx(52989.50),
                                                       pytest.approx(796739.70))


def test_imr(resultado):
    """Planilha: IMR 1% (tempo médio 18,72 dias; itens 650/779 = 83,44% → 1%).
    Sistema: os 5 pacientes com glosa total saem dos 4 indicadores (Pedro, 08/12/2026): tempo médio 2209/121 = 18,26
    dias; itens 645/761 = 84,76% → 1%. A diferença com a planilha vem de os auditores também tirarem da conta o que
    não compareceu à pós."""
    imr = servico.calcular_imr(resultado["conn"], resultado["cid"], resultado["p"], resultado["linhas"])
    i1, i2, i3, i4 = imr.indicadores
    assert (i1.numerador, i1.denominador, i1.resultado, i1.desconto) == (2209, 121, pytest.approx(18.26), 0.0)
    assert (i3.numerador, i3.denominador, i3.resultado, i3.desconto) == (645, 761, pytest.approx(84.76), 0.01)
    assert (i4.numerador, i4.denominador, i2.desconto, i4.desconto) == (1, 121, 0.0, 0.0)   # 1 complicação (PCR na SRPA)
    assert (imr.percentual, imr.desconto) == (pytest.approx(0.01), pytest.approx(7967.40))


def test_erros_da_analise_corrigidos_e_documentados(resultado):
    corrigidos = sorted(a["iniciais"] for a in resultado["analise"] if "sigtap_da_analise" in a)
    assert corrigidos == ["O.V.D.S.", "P.G.C.", "R.B.D.O.", "R.E.A.D.S.", "S.C.D.M.", "S.D.D.N.", "W.P.D.A."]


def test_saidas_do_sao_mateus_cirurgia_geral(resultado):
    import io

    from nucleo import relatorio, saida_analise, saida_gacac
    conn, cid, p, linhas = resultado["conn"], resultado["cid"], resultado["p"], resultado["linhas"]
    comp = servico.competencia(conn, cid)
    imr = servico.calcular_imr(conn, cid, p, linhas)
    ws = openpyxl.load_workbook(io.BytesIO(saida_analise.exportar(linhas, comp, imr, p, conn))).active
    assert ws.cell(1, 1).value == "HOSPITAL SÃO MATEUS" and "CIRURGIA GERAL" in str(ws.cell(2, 1).value)
    blocos = saida_gacac.montar(linhas, p, servico.data_ref(comp))
    assert {b.pacote_id for b in blocos} == {1, 2, 3, 4}
    html = relatorio.gerar_html(relatorio.montar(conn, cid, p))
    assert "055157/2025" in html and "08/2025" in html


# ------------------------------------------------------------------ entrada real de Agosto/26 (só leitura)
def test_entrada_real_de_agosto_so_leitura():
    pasta = _pasta()
    if pasta is None:
        pytest.skip("FISCALIZACAO_GABARITO_CIRURGIA_GERAL_SAOMATEUS não definida")
    p = carregar(CONTRATO)
    l = ler_planilha(str(pasta / "agosto-2026" / "entrada_08-2026.xlsx"))
    assert (l.cabecalho.contrato, l.cabecalho.rotulo, len(l.linhas)) == ("055157/2025", "08/2026", 129) and not l.avisos
    assert l.total_declarado == pytest.approx(878175.50)
    msgs = [(n, m) for pr in validar_linhas(l.linhas, p, hoje=HOJE, data_ref=date(2026, 8, 1)) for n, m in pr]
    assert not [m for n, m in msgs if n == "erro"]
    assert sum("separados como OPME (tela) (qtd 1)" in m for n, m in msgs) == 68
    assert sum("separados como OPME (tela) (qtd 2)" in m for n, m in msgs) == 1
    assert sum("Chave SISREG repetida" in m for n, m in msgs) == 2
    assert sum("texto no lugar da data" in m for n, m in msgs) == 10      # NÃO COMPARECEU / ÓBITO
    assert sum("Valor diferente do pacote (6975.00)" in m for n, m in msgs) == 2   # bilateral cobrada a 5.755
