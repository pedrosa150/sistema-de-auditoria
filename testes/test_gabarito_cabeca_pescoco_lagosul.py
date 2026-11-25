"""Gabarito do Lago Sul - Cabeça e Pescoço (contrato 054990/2025): Agosto/26 auditado à mão
(docs/plano_contrato_cabeca_pescoco_lagosul.md).

Refaz a competência do zero, como o auditor faria no sistema:
1. importa a planilha de ENTRADA real do hospital (agosto/2026, 2 pacientes; o valor vem na 2ª aba e os itens
   cobrados no texto do PROCEDIMENTO, "+3 Consultas + OCI + Exame Anatomo Patologico") num banco temporário;
2. casa cada paciente com a aba "Agosto2026" da análise pela CHAVE SISREG;
3. confere cada paciente pela coluna CONFERÊNCIA dos auditores ("- Consulta pré-anestésica: ENVIADA 05/08/2026",
   "- Resultado do AP: NÃO ENVIADO"), com a data do SISREG da análise (a entrada não traz);
4. valida, decide cada apontamento pelo efeito proposto e compara com o esperado, centavo a centavo.

Esperado, com as decisões do Pedro de 25/11/2026 (item a item; consultas cobradas sem dizer quais = ordem do
checklist), e por que difere das colunas da planilha dos auditores:
- S.F.V.: AP cobrado sem laudo = R$ 40 (coluna "glosa técnica" R$ 40; "descontado" R$ 0, porque o auditor compensou
  com a 4ª consulta, feita e não cobrada — sem compensação no sistema);
- V.D.S.S.X.: pela ordem do checklist, as 3 consultas cobradas são pré, pré-anestésica e pós 1; a pré não foi
  enviada = R$ 100, mais o AP R$ 40 = R$ 140 (planilha R$ 40: o auditor considerou a pré como a não cobrada).
  Com o auditor marcando na tela as consultas cobradas (pré-anestésica e as 2 pós), a glosa volta a R$ 40.

As planilhas têm dados de saúde e ficam fora do repositório e do OneDrive. A variável
FISCALIZACAO_GABARITO_CABECA_PESCOCO_LAGOSUL aponta a pasta com entrada_08-2026.xlsx e analise_auditores_054990.xlsx.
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

CONTRATO = "054990-2025"
ABA = "Agosto2026"
HOJE = date(2026, 11, 25)
CONSULTA = "03.01.01.007-2"

# Linha da coluna CONFERÊNCIA -> documento do checklist (documentos.yaml)
DOCUMENTO_DA_LINHA = {
    "SISREG": "sisreg", "AIH": "aih", "DOC PESSOAL": "doc_foto", "TCLE": "tcle", "APAC": "apac_risco",
    "BOLETIM ANESTESICO": "boletim_anestesico", "RESUMO DE ALTA": "resumo_alta",
    "PESQUISA DE SATISFACAO": "pesquisa_satisfacao", "CONSULTA MEDICA PRE-OPERATORIA": "anamnese_pre",
    "OCI": "risco_cirurgico", "CONSULTA PRE-ANESTESICA": "pre_anestesica",
    "DESCRICAO CIRURGICA": "descricao_cirurgica", "1 CONSULTA POS-OPERATORIA": "consulta_pos_1",
    "2A CONSULTA POS-OPERATORIA": "consulta_pos_2",
    "RESULTADO DO AP": "anatomopatologico",
}


def _pasta() -> Path | None:
    v = os.environ.get("FISCALIZACAO_GABARITO_CABECA_PESCOCO_LAGOSUL")
    return Path(v) if v else None


def _data(v):
    return v.date() if isinstance(v, datetime) else (v if isinstance(v, date) else None)


def _chave(v) -> str:
    return str(v or "").split(".")[0].strip()


def ler_analise(arq: Path) -> list[dict]:
    rows = list(openpyxl.load_workbook(arq, read_only=True, data_only=True)[ABA].iter_rows(values_only=True))
    c = {normalizar(x): i for i, x in enumerate(rows[3]) if x}
    out = []
    for r in rows[4:]:
        if not (r and isinstance(r[0], (int, float))):
            continue
        out.append({
            "ordem": int(r[0]), "iniciais": r[c["INICIAIS"]], "chave": _chave(r[c["CHAVE SISREG"]]),
            "data_sisreg": _data(r[c["DATA SISREG"]]), "empresa": float(r[c["VALOR EMPRESA"]]),
            "glosa_tecnica": float(r[c["VALOR DE GLOSA TECNICA"]] or 0),
            "descontado": float(r[c["VALOR DESCONTADO DO VALOR COBRADO PELA CONTRATADA"]] or 0),
            "conferencia": str(r[c["CONFERENCIA"]] or ""), "itens_enviados": int(r[c["ITENS ENVIADOS"]]),
        })
    return out


def conferencia(texto: str) -> dict[str, dict]:
    """Checklist pela coluna CONFERÊNCIA. Documento que a coluna não cita (resumo clínico) fica presente."""
    docs: dict[str, dict] = {"resumo_clinico": {"status": "presente"}, "declaracao_obito": {"status": "nao_se_aplica"}}
    for linha in texto.splitlines():
        m = re.match(r"\s*-\s*([^:]+):\s*(.*)", linha)
        if not m:
            continue
        doc = DOCUMENTO_DA_LINHA.get(normalizar(m.group(1)))     # "1°" vira "1", "2ª" vira "2A"
        assert doc, f"linha da conferência sem documento: {linha!r}"
        situacao = normalizar(m.group(2))
        if situacao.startswith("NAO ENVIAD"):
            docs[doc] = {"status": "ausente"}
            continue
        assert situacao.startswith("ENVIAD"), linha
        d = re.search(r"(\d{2}/\d{2}/\d{4})", situacao)
        docs[doc] = {"status": "presente",
                     "data_documento": datetime.strptime(d.group(1), "%d/%m/%Y").date().isoformat() if d else None}
    return docs


def rodar(pasta: Path, tmp: Path, consultas_marcadas: dict[str, list[str]] | None = None) -> dict:
    """consultas_marcadas: chave SISREG -> consultas que o auditor marcou na tela como cobradas."""
    p = carregar(CONTRATO)
    analise = {a["chave"]: a for a in ler_analise(pasta / "analise_auditores_054990.xlsx")}
    leitura = ler_planilha(str(pasta / "entrada_08-2026.xlsx"))
    conn = banco.conectar(tmp / "lagosul_cabeca_pescoco.db", CONTRATO)
    banco.sincronizar_parametros(conn, p)
    cid = gravar(conn, leitura.cabecalho, leitura.linhas, p, leitura.arquivo, leitura.total_declarado, None, None, 0)
    ref = servico.data_ref(servico.competencia(conn, cid))
    pac = p.pacotes[1]
    for at in servico.atendimentos(conn, cid):
        a = analise[_chave(at["chave_sisreg"])]
        servico.salvar_documentos(conn, at["id"], conferencia(a["conferencia"]))
        servico.salvar_atendimento(conn, at["id"], {"status": "conferido", "risco_cardiologista": 1,
                                                    "data_autorizacao": a["data_sisreg"].isoformat()})
        if consultas_marcadas and a["chave"] in consultas_marcadas:
            cob = {r["sigtap"]: r["qtd_cobrada"] for r in
                   conn.execute("SELECT * FROM item_cobrado WHERE atendimento_id=?", (at["id"],)).fetchall()}
            servico.salvar_cobrados(conn, at["id"], cob, {i.sigtap: i.valor(ref) for i in pac.itens},
                                    {CONSULTA: consultas_marcadas[a["chave"]]})
    servico.validar_competencia(conn, cid, p, HOJE)
    for at in servico.atendimentos(conn, cid):
        for ap in servico.apontamentos(conn, at["id"]):
            if ap["efeito"] != "bloqueio":
                servico.decidir(conn, at["id"], ap, DECISAO_PROPOSTA[ap["efeito"]], p=p)
    linhas = servico.analise(conn, cid, p)
    return {"p": p, "conn": conn, "cid": cid, "linhas": linhas, "leitura": leitura, "analise": analise,
            "da_analise": lambda lin: analise[_chave(lin.at["chave_sisreg"])]}


@pytest.fixture(scope="module")
def resultado(tmp_path_factory):
    pasta = _pasta()
    if pasta is None:
        pytest.skip("FISCALIZACAO_GABARITO_CABECA_PESCOCO_LAGOSUL não definida (entrada e análise de agosto)")
    return rodar(pasta, tmp_path_factory.mktemp("cabeca_pescoco"))


@pytest.fixture(scope="module")
def com_marcacao(tmp_path_factory):
    pasta = _pasta()
    if pasta is None:
        pytest.skip("FISCALIZACAO_GABARITO_CABECA_PESCOCO_LAGOSUL não definida (entrada e análise de agosto)")
    # V.D.S.S.X. (chave 86962): o auditor marca como cobradas a pré-anestésica e as 2 pós (a pré não foi enviada)
    return rodar(pasta, tmp_path_factory.mktemp("cabeca_pescoco_marcado"),
                 {"86962": ["pre_anestesica", "consulta_pos_1", "consulta_pos_2"]})


def test_entrada_real_importada(resultado):
    l = resultado["leitura"]
    assert (l.cabecalho.contrato, l.cabecalho.rotulo) == ("054990/2025", "08/2026")
    assert l.avisos == ["Valor lido da aba 'Table 2' (mesma linha de cada paciente)."]
    assert l.total_declarado == pytest.approx(14540.00)
    assert [x["valor"] for x in l.linhas] == [7270.00, 7270.00]


def test_previa_da_importacao_sem_erro(resultado):
    from nucleo.importar import validar_linhas
    probs = validar_linhas(resultado["leitura"].linhas, resultado["p"], hoje=HOJE, data_ref=date(2026, 8, 1))
    assert not [m for pr in probs for n, m in pr if n == "erro"]


def test_itens_cobrados_pelo_procedimento(resultado):
    conn = resultado["conn"]
    for lin in resultado["linhas"]:
        cob = {r["sigtap"]: (r["qtd_cobrada"], r["valor_cobrado"]) for r in
               conn.execute("SELECT * FROM item_cobrado WHERE atendimento_id=?", (lin.at["id"],)).fetchall()}
        assert cob == {CONSULTA: (3, 300.0), "09.02.01.001-8": (1, 130.0), "04.02.01.004-3": (1, 6800.0),
                       "02.03.02.003-0": (1, 40.0)}


def test_cada_paciente_casou_com_a_analise(resultado):
    assert sorted(resultado["da_analise"](l)["ordem"] for l in resultado["linhas"]) == [1, 2]


def test_sem_bloqueio_nem_pendencia(resultado):
    for l in resultado["linhas"]:
        assert (l.bloqueios, l.pendentes) == (0, 0), resultado["da_analise"](l)["iniciais"]


ESPERADO = {"41382": 40.00, "86962": 140.00}     # S.F.V. e V.D.S.S.X. (ver docstring)


def test_glosa_de_cada_paciente(resultado):
    for lin in resultado["linhas"]:
        g = ESPERADO[_chave(lin.at["chave_sisreg"])]
        assert (lin.resultado.glosa, lin.resultado.aprovado) == (pytest.approx(g), pytest.approx(7270.00 - g))


def test_glosa_igual_a_glosa_tecnica_dos_auditores_quando_o_auditor_marca_as_consultas(com_marcacao):
    for lin in com_marcacao["linhas"]:
        assert lin.resultado.glosa == pytest.approx(com_marcacao["da_analise"](lin)["glosa_tecnica"])
    t = servico.totais(com_marcacao["linhas"])
    assert (t.glosado, t.aprovado) == (pytest.approx(80.00), pytest.approx(14460.00))


def test_totais_do_mes(resultado):
    """Planilha: cobrado R$ 14.540,00; glosa técnica R$ 80; descontado R$ 40. Sistema (padrão): R$ 180."""
    t = servico.totais(resultado["linhas"])
    assert (t.n, t.cobrado, t.glosado, t.aprovado) == (2, pytest.approx(14540.00), pytest.approx(180.00),
                                                       pytest.approx(14360.00))


def test_imr(resultado):
    """IMR 3: 11 de 14 itens (6 + 5, a coluna ITENS ENVIADOS) = 78,57% → 2%. IMR 1: 13 dias (o auditor dá 11:
    usou só S.F.V.; o sistema usa a data pré da planilha de V.D.S.S.X.); conforme nos dois."""
    imr = servico.calcular_imr(resultado["conn"], resultado["cid"], resultado["p"], resultado["linhas"])
    i1, i2, i3, i4 = imr.indicadores
    assert (i3.numerador, i3.denominador) == (sum(a["itens_enviados"] for a in resultado["analise"].values()), 14)
    assert (i3.resultado, i3.desconto) == (pytest.approx(78.57), 0.02)
    assert (i1.resultado, i1.desconto) == (pytest.approx(13.0), 0.0)
    assert i2.desconto == i4.desconto == 0.0
    assert (imr.desconto, imr.a_pagar) == (pytest.approx(287.20), pytest.approx(14072.80))


def test_saidas_do_lago_sul_cabeca_pescoco(resultado):
    import io

    from nucleo import relatorio, saida_analise, saida_gacac
    conn, cid, p, linhas = resultado["conn"], resultado["cid"], resultado["p"], resultado["linhas"]
    comp = servico.competencia(conn, cid)
    imr = servico.calcular_imr(conn, cid, p, linhas)
    ws = openpyxl.load_workbook(io.BytesIO(saida_analise.exportar(linhas, comp, imr, p, conn))).active
    assert ws.cell(1, 1).value == "HOSPITAL LAGO SUL S/A" and "CABEÇA E PESCOÇO" in str(ws.cell(2, 1).value)
    assert "054990/2025" in str(ws.cell(3, 1).value)
    blocos = saida_gacac.montar(linhas, p, servico.data_ref(comp))
    assert saida_gacac.total_aprovado(blocos) == pytest.approx(14360.00)
    html = relatorio.gerar_html(relatorio.montar(conn, cid, p))
    assert "054990/2025" in html and "06/2025" in html
