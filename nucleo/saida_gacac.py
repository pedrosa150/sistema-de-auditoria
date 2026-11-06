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

from .calculo import chave_extra, valor_unitario
from .parametros import Parametros
from .servico import LinhaAnalise

AMARELO = PatternFill("solid", fgColor="FFFF00")
CINZA = PatternFill("solid", fgColor="D9D9D9")
FINO = Side(style="thin", color="000000")
BORDA = Border(left=FINO, right=FINO, top=FINO, bottom=FINO)
FMT_BRL = '"R$" #,##0.00'

COLUNAS = ["Código SIGTAP", "Especificação do Procedimento", "Valor apresentado", "Quantidade apresentada",
           "Quantidade Glosada", "Valor Glosado", "Quantidade Aprovada", "Valor aprovado"]


SEM_ITEM = "—"
DESC_SEM_ITEM = "Glosas sem item específico"


@dataclass
class LinhaGacac:
    sigtap: str
    descricao: str
    qtd_apresentada: int = 0
    valor_apresentado: float = 0.0
    qtd_glosada: int = 0
    valor_glosado: float = 0.0
    qtd_sobrestada: int = 0
    valor_sobrestado: float = 0.0

    @property
    def qtd_aprovada(self) -> int:
        return self.qtd_apresentada - self.qtd_glosada - self.qtd_sobrestada

    @property
    def valor_aprovado(self) -> float:
        return round(self.valor_apresentado - self.valor_glosado - self.valor_sobrestado, 2)

    @property
    def vazia(self) -> bool:
        return not (self.qtd_apresentada or abs(self.valor_apresentado) > 0.005 or abs(self.valor_glosado) > 0.005
                    or abs(self.valor_sobrestado) > 0.005)


@dataclass
class BlocoGacac:
    pacote_id: int
    titulo: str
    linhas: list[LinhaGacac] = field(default_factory=list)

    def total(self, attr: str):
        return round(sum(getattr(l, attr) for l in self.linhas), 2)


def montar(linhas_: list[LinhaAnalise], p: Parametros, data_ref: date) -> list[BlocoGacac]:
    """Resumo por SIGTAP a partir das MESMAS decisões da saída 1 (plano A1).

    Glosa e sobrestado por item = soma do valor decidido para aquele SIGTAP.
    O que não pertence a nenhum item (R08, alertas glosados, diferença entre o valor
    cobrado e a soma dos itens) vai para a linha "Glosas sem item específico".
    Assim o aprovado da GACAC é sempre igual ao da saída 1.
    """
    blocos = []
    for pac in p.pacotes.values():
        mapa: dict[str, LinhaGacac] = {it.sigtap: LinhaGacac(it.sigtap, it.descricao) for it in pac.itens}
        sem_item = LinhaGacac(SEM_ITEM, DESC_SEM_ITEM)

        def linha_de(sig: str, descricao: str) -> LinhaGacac:
            if sig not in mapa:
                mapa[sig] = LinhaGacac(sig, descricao)
            return mapa[sig]

        for l in (x for x in linhas_ if x.caso.pacote.id == pac.id):
            caso, res = l.caso, l.resultado
            apresentado: dict[str, float] = {}
            for sig, q in caso.cobrados.items():
                fora = p.itens_fora_do_pacote.get(sig, {})
                lg = linha_de(sig, f"{fora.get('descricao', sig)} (fora do pacote)")
                v = round(q * valor_unitario(p, pac, sig, data_ref), 2)
                lg.qtd_apresentada += q
                lg.valor_apresentado += v
                apresentado[sig] = apresentado.get(sig, 0.0) + v
            soma_itens = round(sum(apresentado.values()), 2)
            for e in caso.extras:
                sig = chave_extra(e)
                lg = linha_de(sig, f"Extra: {e.get('tipo')}")
                v = float(e.get("valor_cobrado") or 0)
                lg.qtd_apresentada += int(e.get("qtd") or 1)
                lg.valor_apresentado += v
                apresentado[sig] = apresentado.get(sig, 0.0) + v
            # valor cobrado na planilha que os itens não explicam
            dif = round(caso.valor_cobrado - soma_itens, 2)
            sem_item.valor_apresentado += dif

            if res.glosa_total:
                for sig, v in apresentado.items():
                    mapa[sig].valor_glosado += v
                for sig, q in res.glosa_qtd.items():
                    if sig in mapa:
                        mapa[sig].qtd_glosada += q
                sem_item.valor_glosado += dif
                continue
            for sig, v in res.glosa_valor.items():
                lg = mapa.get(sig) or sem_item
                lg.valor_glosado += v
                lg.qtd_glosada += res.glosa_qtd.get(sig, 0) if lg is not sem_item else 0
            sem_item.valor_glosado += round(res.glosa - sum(res.glosa_valor.values()), 2)
            for sig, v in res.sobrestado_valor.items():
                lg = mapa.get(sig) or sem_item
                lg.valor_sobrestado += v
                lg.qtd_sobrestada += res.sobrestado_qtd.get(sig, 0) if lg is not sem_item else 0
            sem_item.valor_sobrestado += round(res.sobrestado - sum(res.sobrestado_valor.values()), 2)

        linhas_bloco = list(mapa.values()) + ([] if sem_item.vazia else [sem_item])
        for lg in linhas_bloco:
            lg.valor_apresentado = round(lg.valor_apresentado, 2)
            lg.valor_glosado = round(lg.valor_glosado, 2)
            lg.valor_sobrestado = round(lg.valor_sobrestado, 2)
        blocos.append(BlocoGacac(pac.id, pac.titulo_gacac, linhas_bloco))
    return blocos


def total_aprovado(blocos: list[BlocoGacac]) -> float:
    return round(sum(b.total("valor_aprovado") for b in blocos), 2)


def exportar(blocos: list[BlocoGacac], titulo: str) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "GACAC"
    tem_sobrestado = any(l.qtd_sobrestada or l.valor_sobrestado for b in blocos for l in b.linhas)
    cols = COLUNAS + (["Quantidade Sobrestada", "Valor Sobrestado"] if tem_sobrestado else [])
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
                vals += [l.qtd_sobrestada, l.valor_sobrestado]
            for i, v in enumerate(vals, start=1):
                c = ws.cell(r, i, v)
                c.border = BORDA
                if i in (3, 6, 8, 10):
                    c.number_format = FMT_BRL
            r += 1
        fim = r - 1
        ws.cell(r, 1, "TOTAL").font = Font(bold=True)
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=2)
        for i, letra in ((3, "C"), (4, "D"), (5, "E"), (6, "F"), (7, "G"), (8, "H")) + (
                ((9, "I"), (10, "J")) if tem_sobrestado else ()):
            c = ws.cell(r, i, f"=SUM({letra}{inicio}:{letra}{fim})")
            c.font = Font(bold=True)
            if i in (3, 6, 8, 10):
                c.number_format = FMT_BRL
        for col in range(1, ncol + 1):
            ws.cell(r, col).border = BORDA
        r += 3
    larguras = [16, 60, 18, 14, 14, 16, 14, 18, 14, 16]
    for i, w in enumerate(larguras[:ncol], start=1):
        ws.column_dimensions[chr(64 + i)].width = w
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
