"""Planilha do recurso de glosa (modelos: Lago Sul - Cirurgia Geral jul/26 e HUEB Vascular jul/26).

Abas: Recurso (só os pacientes que recorrem, com as colunas de identificação da saída 1 e os 4 valores do recurso) e
Memória IMR do recurso. Rodapé com fórmulas: totais, DESCONTO IMR, VALOR RESSARCIDO IMR (só quando o % cai) e
TOTAL A PAGAR.
"""
from __future__ import annotations

import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

from .parametros import Parametros
from .planilha import celula
from .recurso import AnaliseRecurso
from .saida_analise import AZUL, BORDA, CINZA, FMT_BRL, FMT_DATA, MESES

TITULOS = [
    "Nº", "NOME", "INICIAIS", "Nº Chave SISREG", "PROCEDIMENTO", "CÓDIGO SIGTAP", "DATA CONSULTA PRÉ-OPERATÓRIA",
    "ADMISSÃO", "ALTA", "DATA CONSULTA PÓS-CIRÚRGICA", "Número da AIH", "VALOR RECURSO EMPRESA",
    "VALOR GLOSADO INICIAL", "VALOR DE GLOSA MANTIDO", "VALOR TÉCNICO APROVADO", "OBSERVAÇÕES",
]
LARGURAS = [5, 34, 12, 14, 30, 15, 13, 12, 12, 13, 17, 15, 15, 15, 15, 110]
COL = {t: i for i, t in enumerate(TITULOS, start=1)}
COLS_BRL = tuple(COL[t] for t in ("VALOR RECURSO EMPRESA", "VALOR GLOSADO INICIAL", "VALOR DE GLOSA MANTIDO",
                                   "VALOR TÉCNICO APROVADO"))
COLS_DATA = tuple(COL[t] for t in ("DATA CONSULTA PRÉ-OPERATÓRIA", "ADMISSÃO", "ALTA", "DATA CONSULTA PÓS-CIRÚRGICA"))


def _pct(v: float) -> str:
    return f"{v * 100:.2f}".rstrip("0").rstrip(".").replace(".", ",") + "%"


def exportar(a: AnaliseRecurso, p: Parametros) -> bytes:
    comp = a.competencia
    wb = Workbook()
    ws = wb.active
    ws.title = "Recurso"
    ncol, ult = len(TITULOS), get_column_letter(len(TITULOS))
    cab = [p.contrato["hospital"],
           f"{p.contrato['especialidade']} - {p.contrato['linha_edital']}",
           f"{MESES[int(comp['mes']) - 1]} – {comp['ano']} - RECURSO DE GLOSA"]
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
    L = {k: get_column_letter(v) for k, v in COL.items()}
    for l in a.recorrem:
        at = l.caso.at
        pos = at.get("data_consulta_pos_2") if l.caso.pacote.consulta_pos_final() == "consulta_pos_2" \
            and at.get("data_consulta_pos_2") else at.get("data_consulta_pos_1")
        vals = {
            "Nº": l.numero, "NOME": at.get("nome"), "INICIAIS": l.iniciais, "Nº Chave SISREG": at.get("chave_sisreg"),
            "PROCEDIMENTO": l.caso.pacote.procedimento, "CÓDIGO SIGTAP": l.caso.pacote.sigtap_principal,
            "DATA CONSULTA PRÉ-OPERATÓRIA": at.get("data_consulta_pre"), "ADMISSÃO": at.get("data_admissao"),
            "ALTA": at.get("data_alta"), "DATA CONSULTA PÓS-CIRÚRGICA": pos or "-",
            "Número da AIH": at.get("aih_planilha"), "VALOR RECURSO EMPRESA": l.valor_recursado,
            "VALOR GLOSADO INICIAL": l.glosa_regular, "VALOR DE GLOSA MANTIDO": l.mantida,
            "OBSERVAÇÕES": l.observacao,
        }
        for t, i in COL.items():
            if t == "VALOR TÉCNICO APROVADO":   # aprovado = recurso − mantido (modelo HUEB: R = P − Q)
                c = ws.cell(r, i, f"={L['VALOR RECURSO EMPRESA']}{r}-{L['VALOR DE GLOSA MANTIDO']}{r}")
            else:
                c = celula(ws, r, i, vals[t])
            c.border = BORDA
            c.alignment = Alignment(vertical="top", wrap_text=(t == "OBSERVAÇÕES"))
            if i in COLS_DATA and vals.get(t) not in (None, "-"):
                c.number_format = FMT_DATA
            if i in COLS_BRL:
                c.number_format = FMT_BRL
        r += 1
    primeira, ultima = 5, max(5, r - 1)

    tot = r
    ws.cell(tot, COL["NOME"], "TOTAL").font = Font(bold=True)
    for i in COLS_BRL:
        letra = get_column_letter(i)
        c = ws.cell(tot, i, f"=SUM({letra}{primeira}:{letra}{ultima})")
        c.font, c.number_format = Font(bold=True), FMT_BRL
    for i in range(1, ncol + 1):
        ws.cell(tot, i).fill = CINZA
        ws.cell(tot, i).border = BORDA

    apr = L["VALOR TÉCNICO APROVADO"]
    rot = COL["VALOR TÉCNICO APROVADO"] - 1
    linha = tot + 1
    ws.cell(linha, rot, f"DESCONTO IMR - {_pct(a.percentual)}").font = Font(bold=True)
    c = ws.cell(linha, rot + 1, f"=ROUND({apr}{tot}*{a.percentual},2)")
    c.number_format = FMT_BRL
    desc = linha
    ress = None
    if a.ressarcimento > 0:
        linha += 1
        ress = linha
        ws.cell(linha, rot, f"VALOR RESSARCIDO IMR ({_pct(a.imr_percentual_regular)} − {_pct(a.percentual)} "
                            "do aprovado regular)").font = Font(bold=True)
        dif = round(a.imr_percentual_regular - a.percentual, 4)
        c = ws.cell(linha, rot + 1, f"=ROUND({round(a.aprovado_regular, 2)}*{dif},2)")
        c.number_format = FMT_BRL
    linha += 1
    ws.cell(linha, rot, "TOTAL A PAGAR").font = Font(bold=True)
    formula = f"=ROUND({apr}{tot},2)-{apr}{desc}" + (f"+{apr}{ress}" if ress else "")
    c = ws.cell(linha, rot + 1, formula)
    c.number_format, c.font = FMT_BRL, Font(bold=True)
    ws.cell(linha + 2, 1, f"% do IMR na conta regular: {_pct(a.imr_percentual_regular)} sobre o aprovado de "
                          f"R$ {a.aprovado_regular:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))

    for i, w in enumerate(LARGURAS, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "D5"

    # Memória IMR do recurso: competência inteira, com os documentos do recurso
    m = wb.create_sheet("Memória IMR do recurso")
    hdr = ["Indicador", "Nome", "Numerador", "Denominador", "Resultado", "Unidade", "Meta", "Conforme",
           "Desconto", "Memória de cálculo"]
    for i, t in enumerate(hdr, start=1):
        c = celula(m, 1, i, t)
        c.font, c.fill, c.border = Font(bold=True), AZUL, BORDA
    for k, ind in enumerate(a.imr.indicadores, start=2):
        for i, v in enumerate([ind.id, ind.nome, ind.numerador, ind.denominador, ind.resultado, ind.unidade,
                               ind.meta, "Sim" if ind.conforme else "Não", ind.desconto, ind.memoria], start=1):
            c = celula(m, k, i, v)
            c.border = BORDA
            if i == 9:
                c.number_format = "0.0%"
    k = len(a.imr.indicadores) + 3
    for rot_, val, fmt in (("Aprovado no recurso", a.aprovado, FMT_BRL),
                           ("Desconto do recurso (%)", a.percentual, "0.00%"),
                           ("Desconto do recurso (R$)", a.desconto, FMT_BRL),
                           ("% aplicado na conta regular", a.imr_percentual_regular, "0.00%"),
                           ("Aprovado na conta regular", a.aprovado_regular, FMT_BRL),
                           ("Valor ressarcido IMR", a.ressarcimento, FMT_BRL),
                           ("Total a pagar no recurso", a.a_pagar, FMT_BRL)):
        m.cell(k, 2, rot_).font = Font(bold=True)
        c = celula(m, k, 3, val)
        c.number_format = fmt
        k += 1
    m.cell(k + 1, 2, "O IMR do recurso é recalculado para a competência inteira, com os documentos apresentados no "
                     "recurso; pacientes com glosa total revertida voltam à conta.")
    for col, w in zip("ABCDEFGHIJ", [10, 50, 12, 12, 12, 9, 10, 10, 10, 70]):
        m.column_dimensions[col].width = w

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
