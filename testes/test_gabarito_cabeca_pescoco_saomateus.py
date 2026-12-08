"""Gabarito do São Mateus - Cabeça e Pescoço (contrato 055363/2025): Agosto/26 auditado à mão
(docs/plano_contrato_cabeca_pescoco_saomateus.md).

Refaz a competência do zero, como o auditor faria no sistema:
1. importa a planilha de ENTRADA real do hospital (agosto/2026, 6 pacientes: 1 tireoidectomia parcial e 5 totais;
   títulos na 2ª aba, SIGTAP só com números, "VALOR SIGTAP" antes do "VALOR TOTAL", duas datas na consulta pós e
   TSH/T4 cobrados junto com o pacote) num banco temporário;
2. casa cada paciente com a aba "Agosto26 " da análise pela CHAVE SISREG;
3. confere cada paciente pela coluna CONFERÊNCIA dos auditores ("CONSULTA PRÉ ANESTÉSICA: ENVIADO 14/08/2026",
   "2ª CONSULTA MÉDICA PÓS OPERATÓRIA: NÃO ENVIADO", "*TSH E T4L: ENVIADO" = laudo do exame extra), com a data de
   aprovação do SISREG da análise;
4. valida e decide como o auditor: tudo pela proposta, menos a R29 de D.G.D.S. (consulta pré em 26/01/2026, autorização
   em 16/07/2026), que o auditor glosou no total (Ap. I 5: paciente atendido antes da regulação);
5. compara glosa e aprovado de cada paciente com a planilha, centavo a centavo, e os totais e o IMR.

IMR: os pacientes com glosa total saem dos 4 indicadores (Pedro, 08/12/2026; antes, decisão de 13/11/2026, todos
entravam). IMR 3 = 27/28, como na planilha dos auditores.

As planilhas têm dados de saúde e ficam fora do repositório e do OneDrive. A variável
FISCALIZACAO_GABARITO_CABECA_PESCOCO_SAOMATEUS aponta a pasta com entrada_08-2026.xlsx e analise_auditores_055363.xlsx.
Sem ela, o teste é pulado.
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
from nucleo.importar import gravar, ler_planilha, normalizar  # noqa: E402
from nucleo.parametros import carregar  # noqa: E402
from nucleo.regras import DECISAO_PROPOSTA  # noqa: E402

CONTRATO = "055363-2025"
ABA = "Agosto26 "
HOJE = date(2026, 11, 26)
TSH_T4 = "*TSH E T4L"

# Linha da coluna CONFERÊNCIA (normalizada) -> documento do checklist (documentos.yaml)
DOCUMENTO_DA_LINHA = {
    "AIH": "aih", "SISREG": "sisreg", "DOCUMENTO DE IDENTIFICACAO": "doc_foto", "TCLE": "tcle", "APAC": "apac_risco",
    "BOLETIM ANESTESICO": "boletim_anestesico", "RESUMO DE ALTA": "resumo_alta",
    "PESQUISA DE SATISFACAO": "pesquisa_satisfacao", "CONSULTA MEDICA PRE OPERATORIA": "anamnese_pre",
    "CONSULTA PRE ANESTESICA": "pre_anestesica", "OCI": "risco_cirurgico", "DESCRICAO CIRURGICA": "descricao_cirurgica",
    "1A CONSULTA MEDICA POS OPERATORIA": "consulta_pos_1", "2A CONSULTA MEDICA POS OPERATORIA": "consulta_pos_2",
    "ANATOMOPATOLOGICO": "anatomopatologico",
}


def _pasta() -> Path | None:
    v = os.environ.get("FISCALIZACAO_GABARITO_CABECA_PESCOCO_SAOMATEUS")
    return Path(v) if v else None


def _data(v):
    return v.date() if isinstance(v, datetime) else (v if isinstance(v, date) else None)


def _chave(v) -> str:
    return str(v or "").split(".")[0].strip()


def ler_analise(arq: Path) -> dict[str, dict]:
    rows = list(openpyxl.load_workbook(arq, read_only=True, data_only=True)[ABA].iter_rows(values_only=True))
    c = {normalizar(x): i for i, x in enumerate(rows[3]) if x}
    out = {}
    for r in rows[4:]:
        if not (r and isinstance(r[0], (int, float))):
            continue
        a = {"ordem": int(r[0]), "iniciais": r[c["INICIAIS"]], "chave": _chave(r[c["CHAVE SISREG"]]),
             "data_sisreg": _data(r[c["DATA DE APROVACAO SISREG"]]),
             "empresa": float(r[c["VALOR EMPRESA (TOTAL)"]]), "glosa": float(r[c["VALOR DE GLOSA"]] or 0),
             "aprovado": float(r[c["VALOR TECNICO APROVADO"]] or 0), "conferencia": str(r[c["CONFERENCIA"]] or "")}
        out[a["chave"]] = a
    return out


def conferencia(texto: str) -> tuple[dict[str, dict], bool | None]:
    """(checklist, laudo de TSH/T4 recebido?) pela coluna CONFERÊNCIA. Documento que a coluna não cita (resumo
    clínico) fica presente; sem a linha de TSH/T4, None."""
    docs: dict[str, dict] = {"resumo_clinico": {"status": "presente"}, "declaracao_obito": {"status": "nao_se_aplica"}}
    laudo = None
    for linha in texto.splitlines():
        m = re.match(r"\s*([^:]+?)\s*:\s*(.*)", linha)
        if not m:
            continue
        rotulo, situacao = normalizar(m.group(1)), normalizar(m.group(2))
        if rotulo == normalizar(TSH_T4):
            laudo = situacao.startswith("ENVIAD")
            continue
        doc = DOCUMENTO_DA_LINHA.get(rotulo)
        assert doc, f"linha da conferência sem documento: {linha!r}"
        if situacao.startswith("NAO ENVIAD"):
            docs[doc] = {"status": "ausente"}
            continue
        assert situacao.startswith("ENVIAD"), linha
        d = re.match(r"ENVIAD[OA]\s+(\d{2}/\d{2}/\d{4})", situacao)
        docs[doc] = {"status": "presente",
                     "data_documento": datetime.strptime(d.group(1), "%d/%m/%Y").date().isoformat() if d else None}
    return docs, laudo


@pytest.fixture(scope="module")
def resultado(tmp_path_factory):
    pasta = _pasta()
    if pasta is None:
        pytest.skip("FISCALIZACAO_GABARITO_CABECA_PESCOCO_SAOMATEUS não definida (entrada e análise de agosto)")
    p = carregar(CONTRATO)
    analise = ler_analise(pasta / "analise_auditores_055363.xlsx")
    leitura = ler_planilha(str(pasta / "entrada_08-2026.xlsx"))
    conn = banco.conectar(tmp_path_factory.mktemp("sao_mateus") / "sao_mateus.db", CONTRATO)
    banco.sincronizar_parametros(conn, p)
    cid = gravar(conn, leitura.cabecalho, leitura.linhas, p, leitura.arquivo, leitura.total_declarado, None, None, 0)
    for at in servico.atendimentos(conn, cid):
        a = analise[_chave(at["chave_sisreg"])]
        docs, laudo = conferencia(a["conferencia"])
        servico.salvar_documentos(conn, at["id"], docs)
        servico.salvar_atendimento(conn, at["id"], {"status": "conferido", "risco_cardiologista": 1,
                                                    "data_autorizacao": a["data_sisreg"].isoformat()})
        extras = [dict(e) for e in conn.execute("SELECT * FROM item_extra WHERE atendimento_id=?", (at["id"],))]
        if extras:
            for e in extras:
                e["tem_justificativa"] = int(bool(laudo))     # o laudo do TSH/T4 é o comprovante do exame
            servico.salvar_extras(conn, at["id"], extras)
    servico.validar_competencia(conn, cid, p, HOJE)
    for at in servico.atendimentos(conn, cid):
        for ap in servico.apontamentos(conn, at["id"]):
            if ap["efeito"] == "bloqueio":
                continue
            if ap["regra"] == "R29":   # o auditor glosou o total: paciente atendido antes da regulação
                servico.decidir(conn, at["id"], ap, "glosar", valor_final=servico.total_cobrado_atendimento(conn, at["id"]),
                                justificativa="Consulta pré anterior à autorização do SISREG (Ap. I 5).", p=p)
            else:
                servico.decidir(conn, at["id"], ap, DECISAO_PROPOSTA[ap["efeito"]], p=p)
    linhas = servico.analise(conn, cid, p)
    return {"p": p, "conn": conn, "cid": cid, "linhas": linhas, "leitura": leitura, "analise": analise,
            "da_analise": lambda lin: analise[_chave(lin.at["chave_sisreg"])]}


def test_entrada_real_importada(resultado):
    l = resultado["leitura"]
    assert (l.cabecalho.contrato, l.cabecalho.rotulo) == ("055363/2025", "08/2026") and not l.avisos
    assert l.total_declarado == pytest.approx(42279.17) and len(l.linhas) == 6
    assert sorted(x["sigtap"] for x in l.linhas) == ["04.02.01.003-5"] + ["04.02.01.004-3"] * 5
    assert sorted(x["valor"] for x in l.linhas) == [5343.03, 7370.78] + [7391.34] * 4


def test_previa_sem_erro_e_com_os_avisos(resultado):
    from nucleo.importar import validar_linhas
    probs = validar_linhas(resultado["leitura"].linhas, resultado["p"], hoje=HOJE, data_ref=date(2026, 8, 1))
    msgs = [m for pr in probs for n, m in pr]
    assert not [m for pr in probs for n, m in pr if n == "erro"]
    assert sum("R$ 20,56 acima do pacote separados como Exame complementar (SIGTAP) (qtd 1), previsto até 1 × R$ 20,56: "
               "confira o laudo (R18)" in m for m in msgs) == 5
    assert not any("fica no valor do pacote" in m for m in msgs)   # nenhuma sobra acima do teto (R30)
    assert sum("2ª data informada na consulta pós" in m for m in msgs) == 3


def test_tsh_t4_separados_como_exame_extra(resultado):
    conn = resultado["conn"]
    for lin in resultado["linhas"]:
        e = resultado["da_analise"](lin)
        extras = conn.execute("SELECT tipo, valor_cobrado FROM item_extra WHERE atendimento_id=?", (lin.at["id"],)).fetchall()
        assert lin.resultado.total_cobrado == pytest.approx(e["empresa"]), e["iniciais"]
        assert [tuple(x) for x in extras] == ([("exame", 20.56)] if e["empresa"] in (5343.03, 7391.34) else [])


def test_sem_bloqueio_nem_pendencia(resultado):
    for l in resultado["linhas"]:
        assert (l.bloqueios, l.pendentes) == (0, 0), resultado["da_analise"](l)["iniciais"]


def test_r29_so_no_paciente_atendido_antes_da_regulacao(resultado):
    com_r29 = [resultado["da_analise"](l)["iniciais"] for l in resultado["linhas"]
               if any(a["regra"] == "R29" for a in servico.apontamentos(resultado["conn"], l.at["id"]))]
    assert com_r29 == ["D.G.D.S."]


def test_glosa_de_cada_paciente_igual_a_planilha(resultado):
    difs = []
    for l in resultado["linhas"]:
        e = resultado["da_analise"](l)
        if abs(l.resultado.glosa - e["glosa"]) > 0.005 or abs(l.resultado.aprovado - e["aprovado"]) > 0.005:
            difs.append(f"{e['iniciais']}: sistema glosa {l.resultado.glosa:.2f} / aprovado {l.resultado.aprovado:.2f}"
                        f" × planilha {e['glosa']:.2f} / {e['aprovado']:.2f}")
    assert not difs, "\n".join(difs)


def test_totais_do_mes(resultado):
    t = servico.totais(resultado["linhas"])
    assert (t.n, t.cobrado, t.glosado, t.aprovado) == (6, pytest.approx(42279.17), pytest.approx(12854.93),
                                                       pytest.approx(29424.24))


def test_imr(resultado):
    """Planilha: IMR 5% (tempo médio 58,67 dias → 4%; itens 27/28 → 1%), desconto R$ 1.471,21, a pagar R$ 27.953,03.
    Sistema: os 2 pacientes com glosa total saem dos 4 indicadores (Pedro, 08/12/2026). Tempo médio 134/4 = 33,50
    dias (a planilha manteve os 6 no tempo médio), mesmo desconto de 4%; itens 27/28, como na planilha."""
    imr = servico.calcular_imr(resultado["conn"], resultado["cid"], resultado["p"], resultado["linhas"])
    i1, i2, i3, i4 = imr.indicadores
    assert (i1.numerador, i1.denominador, i1.resultado, i1.desconto) == (134, 4, pytest.approx(33.5), 0.04)
    assert (i3.numerador, i3.denominador, i3.desconto) == (27, 28, 0.01)
    assert i2.desconto == i4.desconto == 0.0
    assert (imr.percentual, imr.desconto, imr.a_pagar) == (pytest.approx(0.05), pytest.approx(1471.21),
                                                           pytest.approx(27953.03))


def test_saidas_do_sao_mateus(resultado):
    import io

    from nucleo import relatorio, saida_analise, saida_gacac
    conn, cid, p, linhas = resultado["conn"], resultado["cid"], resultado["p"], resultado["linhas"]
    comp = servico.competencia(conn, cid)
    imr = servico.calcular_imr(conn, cid, p, linhas)
    ws = openpyxl.load_workbook(io.BytesIO(saida_analise.exportar(linhas, comp, imr, p, conn))).active
    assert ws.cell(1, 1).value == "HOSPITAL SÃO MATEUS" and "CABEÇA E PESCOÇO" in str(ws.cell(2, 1).value)
    assert "055363/2025" in str(ws.cell(3, 1).value)
    blocos = saida_gacac.montar(linhas, p, servico.data_ref(comp))
    assert {b.pacote_id for b in blocos} == {1, 2}
    assert saida_gacac.total_aprovado(blocos) == pytest.approx(29424.24)
    html = relatorio.gerar_html(relatorio.montar(conn, cid, p))
    assert "055363/2025" in html and "06/2025" in html
