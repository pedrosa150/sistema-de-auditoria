"""Escrita segura nas planilhas exportadas (revisão v6, 0.4).

No openpyxl, um texto que começa com "=" vira FÓRMULA na planilha. Nome do paciente (vem da planilha do hospital),
observação, justificativa e motivo (digitados) chegam às saídas oficiais: "=HYPERLINK(...)" ou "@SOMA(...)" virariam
fórmula no Excel da SES (injeção de fórmula). Todo dado passa por `celula`, que grava esses textos como texto.
As fórmulas do próprio sistema (rodapé com =SUM, =ROUND) são escritas direto, sem esta função.
"""
from __future__ import annotations

INICIOS_PERIGOSOS = ("=", "+", "-", "@", "\t", "\r")


def perigoso(v) -> bool:
    return isinstance(v, str) and v.startswith(INICIOS_PERIGOSOS)


def celula(ws, linha: int, coluna: int, valor):
    """ws.cell(linha, coluna, valor), mas texto que começa com = + - @ (ou tab/CR) fica como TEXTO literal."""
    c = ws.cell(linha, coluna, valor)
    if perigoso(valor):
        c.data_type = "s"
    return c
