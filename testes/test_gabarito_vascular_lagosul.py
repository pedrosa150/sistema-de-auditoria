"""Gabarito do Lago Sul Vascular (contrato 055050/2025): Agosto/26 auditado à mão
(docs/plano_contrato_vascular_lagosul.md).

Refaz a competência do zero, como o auditor faria no sistema:
1. importa a planilha de ENTRADA real do hospital (agosto/2026, 48 pacientes) num banco temporário;
2. casa cada paciente com a aba "Regular agosto2026" da análise pela CHAVE SISREG (as duas planilhas estão em ordens
   diferentes). As linhas 28 e 29 da entrada vieram com a mesma chave e a mesma AIH (erro do hospital): a que não é a
   dona da chave (pelo nome) casa com a linha da análise cuja chave não está na entrada, e recebe a chave e a AIH
   corrigidas pelo auditor (correção na tela; some a duplicidade R04);
3. confere cada paciente pelas OBSERVAÇÕES dos auditores ("Não foi encaminhado ... Doppler", "... nem a consulta
   pós-operatória", APAC, alta) e informa no checklist as datas do prontuário que os auditores usaram (a entrada traz
   datas diferentes em 17 pacientes; data vazia ou absurda na análise, como 2060, fica a da entrada);
4. valida, decide cada apontamento pelo efeito proposto e compara glosa e aprovado de cada paciente, centavo a
   centavo. A contagem de itens da análise tem erros (3 pacientes sem contagem; 2 com contagem que não bate com a
   OBSERVAÇÃO) e não é comparada: o IMR 3 é conferido com a conta feita pelas OBSERVAÇÕES.

As planilhas têm dados de saúde e ficam fora do repositório e do OneDrive. A variável
FISCALIZACAO_GABARITO_VASCULAR_LAGOSUL aponta a pasta com entrada_08-2026.xlsx e analise_auditores_055050.xlsx.
Sem ela, o teste é pulado.
"""
from __future__ import annotations

import difflib
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path

import openpyxl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import banco, servico  # noqa: E402
from nucleo.calculo import para_data  # noqa: E402
from nucleo.importar import gravar, ler_planilha, normalizar  # noqa: E402
from nucleo.parametros import carregar  # noqa: E402
from nucleo.regras import DECISAO_PROPOSTA  # noqa: E402

CONTRATO = "055050-2025"
ABA = "Regular agosto2026"
HOJE = date(2026, 11, 25)

# Pacientes em que a própria planilha se contradiz: a OBSERVAÇÃO dos auditores diz uma coisa e a coluna VALOR DE
# GLOSA outra. O sistema segue a OBSERVAÇÃO (o que foi conferido); o valor abaixo é o que ela descreve. Pedro,
# 25/11/2026: erro de preenchimento da tabela do auditor; vale a OBSERVAÇÃO.
#   nº 43: "Não foi encaminhada ... Doppler ..., nem a consulta pós-operatória ... Glosa total: R$ 331,22";
#          coluna: R$ 231,22.
#   nº 44: "encaminhou ... pós-cirúrgica e o comprovante ... Doppler" (tudo recebido); coluna: R$ 231,22.
DIVERGENCIAS_DA_PLANILHA = {43: 331.22, 44: 0.0}


def _pasta() -> Path | None:
    v = os.environ.get("FISCALIZACAO_GABARITO_VASCULAR_LAGOSUL")
    return Path(v) if v else None


def _data(v):
    d = v.date() if isinstance(v, datetime) else (v if isinstance(v, date) else None)
    return d if d and 2025 <= d.year <= 2027 else None     # vazia ou absurda (ex.: 2060) = sem data


def _chave(v) -> str:
    return str(v or "").split(".")[0].strip()


def ler_analise(arq: Path) -> list[dict]:
    rows = list(openpyxl.load_workbook(arq, read_only=True, data_only=True)[ABA].iter_rows(values_only=True))
    cab = [str(x or "").strip().replace("\n", " ") for x in rows[3]]
    c = {n: i for i, n in enumerate(cab)}
    out = []
    for r in rows[4:]:
        if not (r and isinstance(r[0], (int, float))):
            continue
        out.append({
            "ordem": int(r[0]), "nome": normalizar(r[c["NOME"]]), "chave": _chave(r[c["Nº Chave SISREG"]]),
            "aih": _chave(r[c["Número da AIH"]]), "pre": _data(r[c["DATA CONSULTA PRÉ CIRÚRGICA"]]),
            "admissao": _data(r[c["ADMISSÃO"]]), "pos": _data(r[c["DATA CONSULTA PÓS OPERATORIA"]]),
            "empresa": float(r[c["VALOR EMPRESA"]]), "glosado": float(r[c["VALOR DE GLOSA"]] or 0),
            "aprovado": float(r[c["VALOR TÉCNICO APROVADO"]]), "observacao": str(r[c["OBSERVAÇÕES"]] or ""),
        })
    return out


def casar(atendimentos: list[dict], analise: list[dict]) -> dict[int, dict]:
    """atendimento id -> linha da análise, pela chave SISREG; chave repetida na entrada resolvida pelo nome."""
    por_chave: dict[str, list[dict]] = {}
    for a in analise:
        por_chave.setdefault(a["chave"], []).append(a)
    sobra = [a for a in analise if a["chave"] not in {_chave(at["chave_sisreg"]) for at in atendimentos}]
    out, repetidos = {}, {}
    for at in atendimentos:
        repetidos.setdefault(_chave(at["chave_sisreg"]), []).append(at)
    parecido = lambda at, a: difflib.SequenceMatcher(None, normalizar(at["nome"]), a["nome"]).ratio()
    for chave, ats in repetidos.items():
        dono = por_chave[chave][0]
        if len(ats) == 1:
            out[ats[0]["id"]] = dono
            continue
        ats = sorted(ats, key=lambda at: parecido(at, dono), reverse=True)
        out[ats[0]["id"]] = dono
        for at in ats[1:]:
            out[at["id"]] = sobra.pop(0)
    return out


def conferencia_pelos_auditores(l: dict, at: dict, p) -> dict[str, dict]:
    obs = l["observacao"].lower()
    # só a frase do "não foi encaminhado" (a seguinte pode ser "Foi encaminhada uma segunda consulta pós-operatória")
    nao = obs.split("não foi encaminhad", 1)[1].split(". ")[0] if "não foi encaminhad" in obs else ""
    docs = {d.id: {"status": "presente"} for d in p.documentos_do_pacote(1)}
    docs["declaracao_obito"] = {"status": "nao_se_aplica"}
    pre = l["pre"] or para_data(at["data_consulta_pre"])
    adm = l["admissao"] or para_data(at["data_admissao"])
    pos = l["pos"] or para_data(at["data_consulta_pos_1"])
    docs["anamnese_pre"]["data_documento"] = pre.isoformat() if pre else None
    docs["descricao_cirurgica"]["data_documento"] = adm.isoformat()
    if "doppler" in nao:
        docs["doppler_direita"] = docs["doppler_esquerda"] = {"status": "ausente"}
    if "consulta pós" in nao:
        docs["consulta_pos_1"] = {"status": "ausente"}
    else:
        docs["consulta_pos_1"]["data_documento"] = pos.isoformat() if pos else None
    if "alta" in nao:
        docs["evolucao_alta"] = {"status": "ausente"}
    if "apac" in obs and "com a apac" not in obs:
        docs["apac_risco"] = {"status": "ausente"}
    return docs


@pytest.fixture(scope="module")
def resultado(tmp_path_factory):
    pasta = _pasta()
    if pasta is None:
        pytest.skip("FISCALIZACAO_GABARITO_VASCULAR_LAGOSUL não definida (entrada e análise de agosto do Lago Sul)")
    p = carregar(CONTRATO)
    analise = ler_analise(pasta / "analise_auditores_055050.xlsx")
    # O hospital escreveu "Sem consulta pos" no lugar da data (1 paciente): a prévia só avisa e a data é gravada vazia.
    leitura = ler_planilha(str(pasta / "entrada_08-2026.xlsx"))
    tmp = tmp_path_factory.mktemp("vascular_lagosul")
    conn = banco.conectar(tmp / "lagosul_vascular.db", CONTRATO)
    banco.sincronizar_parametros(conn, p)
    cid = gravar(conn, leitura.cabecalho, leitura.linhas, p, leitura.arquivo, leitura.total_declarado, None, None, 0)
    ats = servico.atendimentos(conn, cid)
    pares = casar(ats, analise)
    corrigidos, itens = [], {}
    for at in ats:
        l = pares[at["id"]]
        docs = conferencia_pelos_auditores(l, at, p)
        servico.salvar_documentos(conn, at["id"], docs)
        campos = {"status": "conferido", "risco_cardiologista": 1}
        if l["chave"] != _chave(at["chave_sisreg"]):     # chave/AIH repetidas: o auditor corrige na tela
            campos["correcoes"] = json.dumps({"chave_sisreg": l["chave"], "aih_planilha": l["aih"]})
            corrigidos.append(l["ordem"])
        servico.salvar_atendimento(conn, at["id"], campos)
        itens[l["ordem"]] = 7 - 2 * (docs["doppler_direita"]["status"] == "ausente") \
            - (docs["consulta_pos_1"]["status"] == "ausente")
    servico.validar_competencia(conn, cid, p, HOJE)
    for at in servico.atendimentos(conn, cid):
        for ap in servico.apontamentos(conn, at["id"]):
            if ap["efeito"] != "bloqueio":
                servico.decidir(conn, at["id"], ap, DECISAO_PROPOSTA[ap["efeito"]], p=p)
    linhas = servico.analise(conn, cid, p)
    por_id = {at_id: l for at_id, l in pares.items()}
    return {"p": p, "conn": conn, "cid": cid, "linhas": linhas, "analise": analise, "leitura": leitura,
            "linha_da_analise": lambda lin: por_id[lin.at["id"]], "corrigidos": corrigidos, "itens": itens}


def test_entrada_real_importada(resultado):
    cab = resultado["leitura"].cabecalho
    assert (cab.contrato, cab.rotulo) == ("055050/2025", "08/2026")
    assert len(resultado["linhas"]) == len(resultado["analise"]) == 48
    assert resultado["leitura"].total_declarado == pytest.approx(165254.88)


def test_previa_da_importacao_sem_erro_e_com_os_avisos(resultado):
    """A planilha real entra sem travar: só alertas (chave/AIH repetidas, consulta pré depois da admissão e o
    texto "Sem consulta pos" no lugar da data)."""
    from nucleo.importar import validar_linhas
    probs = validar_linhas(resultado["leitura"].linhas, resultado["p"], hoje=HOJE, data_ref=date(2026, 8, 1))
    msgs = [m for pr in probs for n, m in pr]
    assert not [m for pr in probs for n, m in pr if n == "erro"]
    assert any("texto no lugar da data: 'Sem consulta pos'" in m for m in msgs)
    assert any("Chave SISREG repetida" in m for m in msgs) and any("AIH repetida" in m for m in msgs)


def test_cada_paciente_casou_com_uma_linha_da_analise(resultado):
    ordens = [resultado["linha_da_analise"](l)["ordem"] for l in resultado["linhas"]]
    assert sorted(ordens) == sorted(a["ordem"] for a in resultado["analise"])
    assert len(resultado["corrigidos"]) == 1          # a linha com chave e AIH repetidas


def test_sem_bloqueio_nem_pendencia(resultado):
    for l in resultado["linhas"]:
        assert (l.bloqueios, l.pendentes) == (0, 0), resultado["linha_da_analise"](l)["ordem"]


def test_sem_duplicidade_depois_da_correcao(resultado):
    for l in resultado["linhas"]:
        assert not [a for a in servico.apontamentos(resultado["conn"], l.at["id"]) if a["regra"] == "R04"]


def _esperado(e: dict) -> tuple[float, float]:
    """(glosa, aprovado) esperados: os da planilha; nos 2 pacientes contraditórios, os da OBSERVAÇÃO."""
    if e["ordem"] in DIVERGENCIAS_DA_PLANILHA:
        g = DIVERGENCIAS_DA_PLANILHA[e["ordem"]]
        return g, round(e["empresa"] - g, 2)
    return e["glosado"], e["aprovado"]


def test_glosa_de_cada_paciente_igual_a_planilha(resultado):
    difs = []
    for l in resultado["linhas"]:
        e = resultado["linha_da_analise"](l)
        g, a = _esperado(e)
        if abs(l.resultado.glosa - g) > 0.005 or abs(l.resultado.aprovado - a) > 0.005:
            difs.append(f"análise nº {e['ordem']}: sistema glosa {l.resultado.glosa:.2f} / aprovado "
                        f"{l.resultado.aprovado:.2f} × esperado {g:.2f} / {a:.2f}")
    assert not difs, "\n".join(difs)


def test_totais_do_mes(resultado):
    """Planilha: glosa R$ 5.418,06 / aprovado R$ 159.836,82. Com os 2 pacientes pela OBSERVAÇÃO (+100,00 no nº 43,
    −231,22 no nº 44): glosa R$ 5.286,84 / aprovado R$ 159.968,04."""
    t = servico.totais(resultado["linhas"])
    assert (t.n, t.cobrado, t.glosado, t.aprovado) == (48, pytest.approx(165254.88), pytest.approx(5286.84),
                                                       pytest.approx(159968.04))


def test_imr3_pelas_observacoes(resultado):
    imr = servico.calcular_imr(resultado["conn"], resultado["cid"], resultado["p"], resultado["linhas"])
    i1, _, i3, _ = imr.indicadores
    assert i1.denominador == 48
    feitos = sum(resultado["itens"].values())
    assert (i3.numerador, i3.denominador) == (feitos, 336)
    assert i3.desconto == pytest.approx(0.02 if feitos / 336 < 0.85 else (0.01 if feitos < 336 else 0.0))


def test_saidas_do_lago_sul(resultado):
    import io

    from nucleo import relatorio, saida_analise, saida_gacac
    conn, cid, p, linhas = resultado["conn"], resultado["cid"], resultado["p"], resultado["linhas"]
    comp = servico.competencia(conn, cid)
    imr = servico.calcular_imr(conn, cid, p, linhas)
    ws = openpyxl.load_workbook(io.BytesIO(saida_analise.exportar(linhas, comp, imr, p, conn))).active
    assert ws.cell(1, 1).value == "HOSPITAL LAGO SUL S/A" and "CIRURGIA VASCULAR" in str(ws.cell(2, 1).value)
    assert "055050/2025" in str(ws.cell(3, 1).value)
    blocos = saida_gacac.montar(linhas, p, servico.data_ref(comp))
    assert saida_gacac.total_aprovado(blocos) == pytest.approx(159968.04)
    html = relatorio.gerar_html(relatorio.montar(conn, cid, p))
    assert "055050/2025" in html and "04/2025" in html
