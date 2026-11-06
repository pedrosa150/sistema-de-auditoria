"""Saída 2: resumo por pacote (GACAC), seção 8.3.

Uma linha por SIGTAP, na ordem da seção 3.2, mais extras e itens fora do
pacote quando existirem, e uma linha TOTAL por bloco. Valores antes do IMR.
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field
from datetime import date

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from .calculo import valor_unitario
from .parametros import Parametros
from .servico import LinhaAnalise

AMARELO = PatternFill("solid", fgColor="FFFF00")
CINZA = PatternFill("solid", fgColor="D9D9D9")
FINO = Side(style="thin", color="000000")
BORDA = Border(left=FINO, right=FINO, top=FINO, bottom=FINO)
FMT_BRL = '"R$" #,##0.00'

COLUNAS = ["Código SIGTAP", "Especificação do Procedimento", "Valor apresentado", "Quantidade apresentada",
           "Quantidade Glosada", "Valor Glosado", "Quantidade Aprovada", "Valor aprovado"]


@dataclass
class LinhaGacac:
    sigtap: str
    descricao: str
    qtd_apresentada: int = 0
    valor_apresentado: float = 0.0
    qtd_glosada: int = 0
    valor_glosado: float = 0.0
    qtd_sobrestada: int = 0
    valor_unit: float = 0.0

    @property
    def qtd_aprovada(self) -> int:
        return self.qtd_apresentada - self.qtd_glosada - self.qtd_sobrestada

    @property
    def valor_aprovado(self) -> float:
        return round(self.valor_apresentado - self.valor_glosado - self.qtd_sobrestada * self.valor_unit, 2)


@dataclass
class BlocoGacac:
    pacote_id: int
    titulo: str
    linhas: list[LinhaGacac] = field(default_factory=list)

    def total(self, attr: str):
        return round(sum(getattr(l, attr) for l in self.linhas), 2)


def montar(linhas_: list[LinhaAnalise], p: Parametros, data_ref: date) -> list[BlocoGacac]:
    blocos = []
    for pac in p.pacotes.values():
        doPac = [l for l in linhas_ if l.caso.pacote.id == pac.id]
        mapa: dict[str, LinhaGacac] = {}
        for it in pac.itens:
            mapa[it.sigtap] = LinhaGacac(it.sigtap, it.descricao, valor_unit=it.valor(data_ref))
        for l in doPac:
            for sig, q in l.caso.cobrados.items():
                if sig not in mapa:
                    fora = p.itens_fora_do_pacote.get(sig, {})
                    mapa[sig] = LinhaGacac(sig, f"{fora.get('descricao', sig)} (fora do pacote)",
                                           valor_unit=valor_unitario(p, pac, sig, data_ref))
                mapa[sig].qtd_apresentada += q
            for e in l.caso.extras:
                sig = e.get("sigtap") or f"EXTRA-{e.get('tipo')}"
                if sig not in mapa:
                    mapa[sig] = LinhaGacac(sig, f"Extra: {e.get('tipo')}", valor_unit=0.0)
                mapa[sig].qtd_apresentada += int(e.get("qtd") or 1)
                mapa[sig].valor_apresentado += float(e.get("valor_cobrado") or 0)
            for sig, q in l.resultado.glosa_qtd.items():
                if sig in mapa:
                    mapa[sig].qtd_glosada += q
                    if sig.startswith("EXTRA") or mapa[sig].valor_unit == 0:
                        # extras: glosa pelo valor cobrado proporcional
                        ext = [e for e in l.caso.extras if (e.get("sigtap") or f"EXTRA-{e.get('tipo')}") == sig]
                        tot_q = sum(int(e.get("qtd") or 1) for e in ext) or 1
                        mapa[sig].valor_glosado += sum(float(e.get("valor_cobrado") or 0) for e in ext) * q / tot_q
            for sig, q in l.resultado.sobrestado_qtd.items():
                if sig in mapa:
                    mapa[sig].qtd_sobrestada += q
        for lg in mapa.values():
            if lg.valor_unit:
                lg.valor_apresentado = round(lg.qtd_apresentada * lg.valor_unit, 2)
                lg.valor_glosado = round(lg.qtd_glosada * lg.valor_unit, 2)
            else:
                lg.valor_apresentado = round(lg.valor_apresentado, 2)
                lg.valor_glosado = round(lg.valor_glosado, 2)
        blocos.append(BlocoGacac(pac.id, pac.titulo_gacac, list(mapa.values())))
    return blocos


def total_aprovado(blocos: list[BlocoGacac]) -> float:
    return round(sum(b.total("valor_aprovado") for b in blocos), 2)


def exportar(blocos: list[BlocoGacac], titulo: str) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "GACAC"
    tem_sobrestado = any(l.qtd_sobrestada for b in blocos for l in b.linhas)
    cols = COLUNAS + (["Quantidade Sobrestada"] if tem_sobrestado else [])
    ncol = len(cols)
    ws.cell(1, 1, titulo).font = Font(bold=True, size=12)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncol)
    r = 3
    for b in blocos:
        c = ws.cell(r, 1, b.titulo)
        c.fill, c.font, c.alignment = AMARELO, Font(bold=True), Alignment(horizontal="center", wrap_text=True)
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=ncol)
        for col in range(1, ncol + 1):
            ws.cell(r, col).border = BORDA
        ws.row_dimensions[r].height = 30
        r += 1
        for i, t in enumerate(cols, start=1):
            c = ws.cell(r, i, t)
            c.font, c.fill, c.border = Font(bold=True), CINZA, BORDA
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.row_dimensions[r].height = 32
        r += 1
        inicio = r
        for l in b.linhas:
            vals = [l.sigtap, l.descricao, l.valor_apresentado, l.qtd_apresentada, l.qtd_glosada,
                    l.valor_glosado, l.qtd_aprovada, l.valor_aprovado]
            if tem_sobrestado:
                vals.append(l.qtd_sobrestada)
            for i, v in enumerate(vals, start=1):
                c = ws.cell(r, i, v)
                c.border = BORDA
                if i in (3, 6, 8):
                    c.number_format = FMT_BRL
            r += 1
        fim = r - 1
        ws.cell(r, 1, "TOTAL").font = Font(bold=True)
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=2)
        for i, letra in ((3, "C"), (4, "D"), (5, "E"), (6, "F"), (7, "G"), (8, "H")) + (((9, "I"),) if tem_sobrestado else ()):
            c = ws.cell(r, i, f"=SUM({letra}{inicio}:{letra}{fim})")
            c.font = Font(bold=True)
            if i in (3, 6, 8):
                c.number_format = FMT_BRL
        for col in range(1, ncol + 1):
            ws.cell(r, col).border = BORDA
        r += 3
    larguras = [16, 60, 18, 14, 14, 16, 14, 18, 14]
    for i, w in enumerate(larguras[:ncol], start=1):
        ws.column_dimensions[chr(64 + i)].width = w
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
