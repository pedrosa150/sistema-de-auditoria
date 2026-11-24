"""Monta a planilha de ENTRADA de um mês do vascular a partir da aba de ANÁLISE feita pelos auditores.

O arquivo de análise do HC Ceilândia ("Hospital das Clinicas-VARIZES- EDITAL 2025.xlsx") tem, por mês, as colunas
da prestação de contas do hospital (nome, SIGTAP, chave, AIH, datas, procedimento, "VALOR RECURSO EMPRESA") e o
resultado da auditoria (VALOR GLOSADO, VALOR TÉCNICO APROVADO, OBSERVAÇÕES). Este script refaz a entrada no
formato que o hospital envia (o mesmo do PDF de Agosto/26), para o teste de ponta a ponta
(testes/test_gabarito_vascular.py) importar como se fosse a planilha do hospital.

Contém dados de saúde: grave o resultado FORA do repositório e de pastas sincronizadas (OneDrive).

Uso:  python scripts/montar_entrada_vascular.py <análise.xlsx> <aba, ex.: Setembro2026> <saída.xlsx>
"""
from __future__ import annotations

import re
import sys
import unicodedata
from datetime import date, datetime
from pathlib import Path

import openpyxl

MESES = ["JANEIRO", "FEVEREIRO", "MARÇO", "ABRIL", "MAIO", "JUNHO", "JULHO", "AGOSTO", "SETEMBRO", "OUTUBRO",
         "NOVEMBRO", "DEZEMBRO"]
TITULOS_ENTRADA = ["Nº", "NOME PACIENTE", "CÓDIGO SIGTAP", "Nº da Chave SISREG", "Nº da AIH",
                   "Data Consulta Médica pré-cirúrgica", "Data de Admissão", "Data da Alta",
                   "Data da Consulta Pós Operatória", "Procedimento", "Valor do Procedimento"]
# coluna da análise -> palavras do título (sem acento, maiúsculas); a primeira que casar vale
COLUNAS_ANALISE = {
    "nome": ["NOME"], "chave": ["CHAVE SISREG"], "data_sisreg": ["DATA SISREG"], "sigtap": ["CODIGO SIGTAP"],
    "procedimento": ["PROCEDIMENTO"], "pre": ["CONSULTA PRE"], "admissao": ["ADMISSAO"], "alta": ["DATA ALTA"],
    "pos": ["CONSULTA POS"], "aih": ["NUMERO AIH"], "cobrado": ["VALOR RECURSO EMPRESA"],
    "glosado": ["VALOR GLOSADO"], "aprovado": ["VALOR TECNICO APROVADO"], "observacao": ["OBSERVAC"],
}


def _norm(v) -> str:
    t = unicodedata.normalize("NFKD", str(v or "")).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", t).strip().upper()


def _data(v) -> date | None:
    if isinstance(v, datetime):
        return v.date()
    return v if isinstance(v, date) else None


def ler_analise(caminho: Path | str, aba: str) -> tuple[int, int, list[dict]]:
    """(mês, ano, linhas) da aba de análise. Cada linha: os campos da entrada mais glosado/aprovado/observação."""
    ws = openpyxl.load_workbook(caminho, data_only=True)[aba]
    rows = [list(r) for r in ws.iter_rows(values_only=True)]
    mes = ano = None
    linha_tit = None
    for i, r in enumerate(rows[:15]):
        texto = _norm(" ".join(str(c) for c in r if c is not None))
        m = re.search(r"(" + "|".join(_norm(x) for x in MESES) + r")\W+(\d{4})", texto)
        if m and mes is None:
            mes, ano = [_norm(x) for x in MESES].index(m.group(1)) + 1, int(m.group(2))
        if any(_norm(c) == "NOME" for c in r):
            linha_tit = i
            break
    if linha_tit is None or mes is None:
        raise ValueError(f"Aba {aba}: não encontrei o mês ou a linha de títulos.")
    tit = [_norm(c) for c in rows[linha_tit]]
    col = {}
    for chave, palavras in COLUNAS_ANALISE.items():
        col[chave] = next(i for i, t in enumerate(tit) if any(p in t for p in palavras) and i not in col.values())
    out = []
    for r in rows[linha_tit + 1:]:
        nome = r[col["nome"]]
        if not nome or not isinstance(r[0], (int, float)):
            continue   # linha de total, IMR ou vazia
        out.append({
            "ordem": int(r[0]), "nome": str(nome).strip(), "sigtap": str(r[col["sigtap"]]).strip(),
            "chave": str(int(r[col["chave"]])) if isinstance(r[col["chave"]], (int, float)) else str(r[col["chave"]]),
            "aih": str(r[col["aih"]]).strip(), "data_sisreg": _data(r[col["data_sisreg"]]),
            "pre": _data(r[col["pre"]]), "admissao": _data(r[col["admissao"]]), "alta": _data(r[col["alta"]]),
            "pos": _data(r[col["pos"]]), "procedimento": str(r[col["procedimento"]]).strip(),
            "cobrado": float(r[col["cobrado"]]), "glosado": float(r[col["glosado"]] or 0),
            "aprovado": float(r[col["aprovado"]] or 0), "observacao": str(r[col["observacao"]] or ""),
        })
    return mes, ano, out


def montar_entrada(mes: int, ano: int, linhas: list[dict], numero_contrato: str = "0550522025") -> openpyxl.Workbook:
    """Planilha no formato que o HC Ceilândia envia (cabeçalho com mês por extenso, "NOME PACIENTE")."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Planilha1"
    ws.append(["HOSPITAL DAS CLÍNICAS E PRONTO SOCORRO DE FRATURAS"])
    ws.append([f"CIRURGIA VASCULAR CONTRATO Nº {numero_contrato} - {MESES[mes - 1]} {ano}"])
    ws.append(TITULOS_ENTRADA)
    for l in linhas:
        ws.append([l["ordem"], l["nome"], l["sigtap"], l["chave"], l["aih"], l["pre"], l["admissao"], l["alta"],
                   l["pos"], l["procedimento"], l["cobrado"]])
    ws.append([None] * 9 + ["TOTAL GERAL:", round(sum(l["cobrado"] for l in linhas), 2)])
    return wb


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    m, a, ls = ler_analise(sys.argv[1], sys.argv[2])
    destino = Path(sys.argv[3])
    montar_entrada(m, a, ls).save(destino)
    print(f"{len(ls)} pacientes de {m:02d}/{a} gravados em {destino}")
