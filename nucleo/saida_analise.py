"""Saída 1: planilha de análise no modelo Agosto/26 – Humberto (seção 8.2).

Abas: Análise (colunas A–W + rodapé), Memória IMR e Apontamentos.
Totais usam só SUM e aritmética simples, para abrir igual no Excel e no
Google Sheets.
"""
from __future__ import annotations

import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .banco import linhas as q_linhas
from .calculo import iniciais
from .imr import ResultadoIMR, dias_consulta_cirurgia
from .parametros import Parametros
from .planilha import celula
from .regras import EFEITOS, nome_regra
from .servico import LinhaAnalise

MESES = ["JANEIRO", "FEVEREIRO", "MARÇO", "ABRIL", "MAIO", "JUNHO", "JULHO", "AGOSTO", "SETEMBRO",
         "OUTUBRO", "NOVEMBRO", "DEZEMBRO"]

TITULOS = [
    "Nº", "NOME", "INICIAIS", "Nº Chave SISREG", "PROCEDIMENTO", "CÓDIGO SIGTAP", "DATA CONSULTA PRÉ-OPERATÓRIA",
    "ADMISSÃO", "Tempo entre a 1° consulta e a cirurgia", "ALTA", "DIAS INTERNAÇÃO", "DATA CONSULTA PÓS-CIRÚRGICA",
    "Tempo entre a cirurgia e a consulta pós", "QUANTIDADE ITENS DO PACOTE", "QUANTIDADE ITENS REALIZADOS",
    "QUANTIDADE ITENS NÃO REALIZADOS", "Número da AIH", "VALOR EMPRESA", "VALOR PACOTE",
    "VALOR DE GLOSA", "VALOR TÉCNICO APROVADO", "OBSERVAÇÕES",
]
# Sem a coluna "VALOR AIH" (Pedro, 26/11/2026, dúvida 10: o sistema não tem esse valor; a coluna saía vazia).
LARGURAS = [5, 34, 12, 16, 30, 15, 13, 12, 12, 12, 10, 13, 12, 11, 11, 11, 16, 14, 14, 14, 15, 90]
COL_OBS = TITULOS.index("OBSERVAÇÕES") + 1
COLS_BRL = tuple(TITULOS.index(t) + 1 for t in ("VALOR EMPRESA", "VALOR PACOTE", "VALOR DE GLOSA",
                                                  "VALOR TÉCNICO APROVADO"))
COL_APROVADO = TITULOS.index("VALOR TÉCNICO APROVADO") + 1

FINO = Side(style="thin", color="000000")
BORDA = Border(left=FINO, right=FINO, top=FINO, bottom=FINO)
AZUL = PatternFill("solid", fgColor="BDD7EE")
CINZA = PatternFill("solid", fgColor="D9D9D9")
FMT_BRL = '"R$" #,##0.00'
FMT_DATA = "DD/MM/YYYY"


def ultima_pos(l: LinhaAnalise):
    a = l.caso.at
    if l.caso.pacote.consulta_pos_final() == "consulta_pos_2" and a.get("data_consulta_pos_2"):
        return a["data_consulta_pos_2"]
    return a.get("data_consulta_pos_1")


def exportar(linhas_: list[LinhaAnalise], comp: dict, imr: ResultadoIMR, p: Parametros, conn=None) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Análise"
    ncol = len(TITULOS)
    ult = get_column_letter(ncol)
    cab = [p.contrato["hospital"],
           f"{p.contrato['especialidade']} - Competência: {MESES[int(comp['mes']) - 1]}/{comp['ano']}",
           p.contrato["linha_edital"]]
    for i, txt in enumerate(cab, start=1):
        c = celula(ws, i, 1, txt)
        c.font = Font(bold=True, size=12 if i == 1 else 11)
        c.alignment = Alignment(horizontal="center")
        ws.merge_cells(f"A{i}:{ult}{i}")
    for i, t in enumerate(TITULOS, start=1):
        c = celula(ws, 4, i, t)
        c.font, c.fill, c.border = Font(bold=True), AZUL, BORDA
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[4].height = 48

    r = 5
    for n, l in enumerate(linhas_, start=1):
        a = l.caso.at
        pos = ultima_pos(l)
        H, G, J = a.get("data_admissao"), a.get("data_consulta_pre"), a.get("data_alta")
        vals = [
            n, a["nome"], iniciais(a["nome"]), a.get("chave_sisreg"), l.caso.pacote.procedimento,
            l.caso.pacote.sigtap_principal, G, H,
            dias_consulta_cirurgia(l.caso),   # a mesma conta do IMR 1 (Pedro, 26/11/2026; dúvida 21)
            J, (J - H).days if J and H else None,
            pos if pos else "-", (pos - H).days if pos and H else "-",
            l.previstos, l.realizados, l.previstos - l.realizados,
            a.get("aih_planilha"), l.resultado.total_cobrado,
            l.caso.pacote.valor_contratual(l.caso.data_ref), l.resultado.glosa, l.resultado.aprovado,
            l.observacao,
        ]
        for i, v in enumerate(vals, start=1):
            c = celula(ws, r, i, v)
            c.border = BORDA
            c.alignment = Alignment(vertical="top", wrap_text=(i == COL_OBS))
            if i in (7, 8, 10, 12) and v not in (None, "-"):
                c.number_format = FMT_DATA
            if i in COLS_BRL:
                c.number_format = FMT_BRL
        r += 1
    primeira, ultima = 5, r - 1

    # Rodapé — intervalos completos (corrige o P117 = SUM(P6:P116) da planilha atual)
    som = r
    ws.cell(som, 2, "SOMATÓRIO").font = Font(bold=True)
    for col in (14, 15, 16) + COLS_BRL:   # N, O, P (itens) e os valores
        letra = get_column_letter(col)
        c = ws.cell(som, col, f"=SUM({letra}{primeira}:{letra}{ultima})")
        c.font = Font(bold=True)
        if col in COLS_BRL:
            c.number_format = FMT_BRL
    # média de I como no IMR 1: só os pacientes com consulta pré e data da cirurgia (células vazias ficam de fora)
    c = ws.cell(som, 9, f"=IFERROR(AVERAGE(I{primeira}:I{ultima}),0)")
    c.number_format = "0.00"
    c.font = Font(bold=True)
    for col in range(1, ncol + 1):
        ws.cell(som, col).fill = CINZA
        ws.cell(som, col).border = BORDA

    med = som + 1
    ws.cell(med, 14, "MÉDIA").font = Font(bold=True)
    c = ws.cell(med, 15, f"=O{som}/N{som}")
    c.number_format = "0.00%"

    apr = get_column_letter(COL_APROVADO)
    desc = som + 2
    ws.cell(desc, COL_APROVADO - 1, f"DESCONTO IMR: {imr.percentual * 100:.1f}%".replace(".", ",")).font =         Font(bold=True)
    c = ws.cell(desc, COL_APROVADO, f"=ROUND({apr}{som}*{imr.percentual},2)")
    c.number_format = FMT_BRL

    pagar = som + 3
    ws.cell(pagar, COL_APROVADO - 1, "TOTAL A PAGAR").font = Font(bold=True)
    c = ws.cell(pagar, COL_APROVADO, f"=ROUND({apr}{som},2)-{apr}{desc}")
    c.number_format = FMT_BRL
    c.font = Font(bold=True)

    for i, w in enumerate(LARGURAS, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "C5"

    # Aba Memória IMR (cl. 7.3.3 c)
    m = wb.create_sheet("Memória IMR")
    hdr = ["Indicador", "Nome", "Numerador", "Denominador", "Resultado", "Unidade", "Meta", "Conforme",
           "Desconto", "Memória de cálculo"]
    for i, t in enumerate(hdr, start=1):
        c = celula(m, 1, i, t)
        c.font, c.fill, c.border = Font(bold=True), AZUL, BORDA
    for k, ind in enumerate(imr.indicadores, start=2):
        for i, v in enumerate([ind.id, ind.nome, ind.numerador, ind.denominador, ind.resultado, ind.unidade,
                               ind.meta, "Sim" if ind.conforme else "Não", ind.desconto, ind.memoria], start=1):
            c = celula(m, k, i, v)
            c.border = BORDA
            if i == 9:
                c.number_format = "0.0%"
    k = len(imr.indicadores) + 3
    for rot, val, fmt in (("Valor técnico aprovado", imr.aprovado, FMT_BRL),
                          ("Desconto total (%)", imr.percentual, "0.0%"),
                          ("Desconto (R$)", imr.desconto, FMT_BRL),
                          ("Total a pagar", imr.a_pagar, FMT_BRL)):
        m.cell(k, 2, rot).font = Font(bold=True)
        c = celula(m, k, 3, val)
        c.number_format = fmt
        k += 1
    for col, w in zip("ABCDEFGHIJ", [10, 50, 12, 12, 12, 9, 10, 10, 10, 70]):
        m.column_dimensions[col].width = w

    # Aba Apontamentos (trilha de auditoria para recurso)
    ap = wb.create_sheet("Apontamentos")
    hdr = ["Nº", "Paciente", "Chave SISREG", "Regra", "Efeito proposto", "Mensagem", "Cláusula", "Decisão",
           "Valor final", "Justificativa", "Decidido em", "Órfã"]
    for i, t in enumerate(hdr, start=1):
        c = celula(ap, 1, i, t)
        c.font, c.fill, c.border = Font(bold=True), AZUL, BORDA
    rr = 2
    if conn is not None:
        for n, l in enumerate(linhas_, start=1):
            aps = q_linhas(conn, "SELECT * FROM apontamento WHERE atendimento_id=? ORDER BY regra", (l.at["id"],))
            decs = {d["chave_apontamento"]: d for d in
                    q_linhas(conn, "SELECT * FROM decisao WHERE atendimento_id=?", (l.at["id"],))}
            vistos = set()
            for a in aps:
                d = decs.get(a["chave"], {})
                vistos.add(a["chave"])
                for i, v in enumerate([n, l.caso.at["nome"], l.caso.at.get("chave_sisreg"), nome_regra(a["regra"]), EFEITOS.get(a["efeito"], a["efeito"]),
                                       a["mensagem"], a["clausula"], d.get("decisao", "PENDENTE"),
                                       d.get("valor_final"), d.get("justificativa"), d.get("decidido_em"), ""],
                                      start=1):
                    celula(ap, rr, i, v).border = BORDA
                ap.cell(rr, 9).number_format = FMT_BRL
                rr += 1
            for chave, d in decs.items():
                if chave not in vistos:
                    for i, v in enumerate([n, l.caso.at["nome"], l.caso.at.get("chave_sisreg"), nome_regra(d["regra"]), "",
                                           f"(apontamento não existe mais: {chave})", "", d["decisao"],
                                           d["valor_final"], d["justificativa"], d["decidido_em"], "Sim"], start=1):
                        celula(ap, rr, i, v).border = BORDA
                    rr += 1
    for col, w in zip("ABCDEFGHIJKL", [5, 34, 16, 34, 15, 70, 26, 11, 13, 40, 19, 6]):
        ap.column_dimensions[col].width = w

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
