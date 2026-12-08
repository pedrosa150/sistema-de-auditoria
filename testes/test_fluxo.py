"""Fluxo completo: importar, conferir, validar, decidir, IMR e as duas saídas."""
import io
from datetime import date

import openpyxl
import pytest

from nucleo import banco, saida_analise, saida_gacac, servico
from nucleo.importar import gravar, ler_planilha
from nucleo.parametros import carregar
from testes.test_importar import EXEMPLO, leitura  # noqa: F401

P = carregar()
HOJE = date(2026, 11, 6)


@pytest.fixture
def comp(leitura):  # noqa: F811
    conn = banco.conectar(":memory:")
    banco.sincronizar_parametros(conn, P)
    cid = gravar(conn, leitura.cabecalho, leitura.linhas, P, "x.xlsx", leitura.total_declarado, reclamacoes=0)
    return conn, cid


def conferir_tudo(conn, cid, faltando=None):
    """Marca tudo presente; nas vasectomias deixa o espermograma ausente."""
    for a in servico.atendimentos(conn, cid):
        docs = {d.id: {"status": "nao_se_aplica" if d.padrao else "presente"} for d in P.documentos_do_pacote(a["pacote_id"])}
        if a["pacote_id"] == 3 and faltando:
            docs[faltando] = {"status": "ausente"}
        docs["descricao_cirurgica"]["data_documento"] = a["data_admissao"]   # sem data é bloqueio (v3, 1.4)
        servico.salvar_documentos(conn, a["id"], docs)
        servico.salvar_atendimento(conn, a["id"], {"status": "conferido", "justificativa_alta_precoce": "evolução boa"})


def test_sem_conferencia_tudo_bloqueado(comp):
    conn, cid = comp
    servico.validar_competencia(conn, cid, P, HOJE)
    t = servico.totais(servico.analise(conn, cid, P))
    assert t.bloqueios == 83


def test_fluxo_completo(comp):
    conn, cid = comp
    conferir_tudo(conn, cid, faltando="espermograma")
    servico.validar_competencia(conn, cid, P, HOJE)
    # decide tudo com o efeito proposto (ação em lote)
    for a in servico.atendimentos(conn, cid):
        for ap in servico.apontamentos(conn, a["id"]):
            if ap["efeito"] == "bloqueio":
                continue
            dec = {"glosa_total": "glosar", "glosa_item": "glosar"}.get(ap["efeito"], "aceitar")
            servico.decidir(conn, a["id"], ap, dec, p=P)
    linhas = servico.analise(conn, cid, P)
    t = servico.totais(linhas)
    assert t.pendentes == 0 and t.bloqueios == 0
    # 39 espermogramas glosados (4,80) + 1 consulta (R14 consulta pré depois da cirurgia)
    assert t.glosado == pytest.approx(39 * 4.80 + 100.00)
    assert t.aprovado == pytest.approx(393761.51 - t.glosado)

    # conferência cruzada saída 1 × saída 2
    blocos = saida_gacac.montar(linhas, P, date(2026, 8, 1))
    assert saida_gacac.total_aprovado(blocos) == pytest.approx(t.aprovado)

    imr = servico.calcular_imr(conn, cid, P, linhas)
    xlsx1 = saida_analise.exportar(linhas, servico.competencia(conn, cid), imr, P, conn)
    xlsx2 = saida_gacac.exportar(blocos, "teste")
    wb = openpyxl.load_workbook(io.BytesIO(xlsx1))
    ws = wb["Análise"]
    assert ws["A2"].value == "UROLOGIA - Competência: AGOSTO/2026"
    assert ws["B4"].value == "NOME" and ws["V4"].value == "OBSERVAÇÕES"     # sem a coluna VALOR AIH (dúvida 10)
    assert "VALOR AIH" not in [c.value for c in ws[4]]
    assert ws.cell(5 + 83, 21).value == "=SUM(U5:U87)"                       # aprovado
    assert ws.cell(5 + 83, 9).value == "=IFERROR(AVERAGE(I5:I87),0)"          # média como no IMR 1
    assert set(wb.sheetnames) == {"Análise", "Memória IMR", "Apontamentos"}
    obs = [ws.cell(r, 22).value for r in range(5, 88)]
    assert any("pesquisa de espermatozoide" in (o or "") and "R$ 4,80" in o for o in obs)
    openpyxl.load_workbook(io.BytesIO(xlsx2))


def test_imr_sem_os_pacientes_de_glosa_total(comp):
    """Paciente com glosa total decidida sai dos 4 indicadores do IMR (Pedro, 08/12/2026); a saída 1 não muda."""
    import dataclasses
    conn, cid = comp
    conferir_tudo(conn, cid, faltando="espermograma")
    servico.validar_competencia(conn, cid, P, HOJE)
    linhas = servico.analise(conn, cid, P)
    antes = servico.calcular_imr(conn, cid, P, linhas)
    assert antes.indicadores[0].denominador == 83 and "glosa total" not in antes.indicadores[0].memoria
    # glosa total só proposta (sem decisão) não tira ninguém: Resultado.glosa_total vem só das decisões
    assert not any(l.resultado.glosa_total for l in linhas)

    tira = linhas[:2]
    linhas2 = [dataclasses.replace(l, resultado=dataclasses.replace(l.resultado, glosa_total=True))
               if l in tira else l for l in linhas]
    depois = servico.calcular_imr(conn, cid, P, linhas2)
    assert [i.denominador for i in depois.indicadores[1:2] + depois.indicadores[3:]] == [81, 81]
    i1, _, i3, _ = depois.indicadores
    from nucleo import imr as imr_mod
    sem = imr_mod.calcular([l.caso for l in linhas[2:]], depois.aprovado, 0, P)
    assert (i1.numerador, i1.denominador, i3.numerador, i3.denominador) == (
        sem.indicadores[0].numerador, sem.indicadores[0].denominador,
        sem.indicadores[2].numerador, sem.indicadores[2].denominador)
    assert all("(2 pacientes com glosa total fora da conta)" in i.memoria for i in depois.indicadores)

    # saída 1: as linhas e o rodapé continuam com todos os pacientes
    ws = openpyxl.load_workbook(io.BytesIO(saida_analise.exportar(linhas2, servico.competencia(conn, cid), depois, P,
                                                                  conn)))["Análise"]
    assert ws.cell(5 + 83, 9).value == "=IFERROR(AVERAGE(I5:I87),0)"
    from nucleo.imr import dias_consulta_cirurgia
    assert (ws.cell(5, 9).value, ws.cell(5, 14).value) == (dias_consulta_cirurgia(linhas[0].caso), linhas[0].previstos)


def test_decisao_contraria_exige_justificativa(comp):
    conn, cid = comp
    conferir_tudo(conn, cid, faltando="espermograma")
    servico.validar_competencia(conn, cid, P, HOJE)
    a = next(x for x in servico.atendimentos(conn, cid) if x["pacote_id"] == 3)
    ap = next(x for x in servico.apontamentos(conn, a["id"]) if x["regra"] == "R05")
    with pytest.raises(ValueError):
        servico.decidir(conn, a["id"], ap, "aceitar")
    servico.decidir(conn, a["id"], ap, "aceitar", justificativa="laudo chegou por e-mail")


def test_decisao_orfa_nao_some(comp):
    conn, cid = comp
    conferir_tudo(conn, cid, faltando="espermograma")
    servico.validar_competencia(conn, cid, P, HOJE)
    a = next(x for x in servico.atendimentos(conn, cid) if x["pacote_id"] == 3)
    ap = next(x for x in servico.apontamentos(conn, a["id"]) if x["regra"] == "R05")
    servico.decidir(conn, a["id"], ap, "glosar")
    # auditor corrige: o espermograma estava presente
    servico.salvar_documentos(conn, a["id"], {"espermograma": {"status": "presente"}})
    servico.validar_atendimento(conn, a["id"], P, hoje=HOJE)
    d = servico.decisoes(conn, a["id"])[ap["chave"]]
    assert d["orfa"] == 1
    assert servico.analise(conn, cid, P)[0] is not None
