"""Gera uma planilha de entrada FICTÍCIA no formato do PDF 08/2026 do HUEB.

83 pacientes (39 vasectomias, 29 RTU de próstata, 15 ureterolitotripsias),
total R$ 393.761,51 — os mesmos números da entrada real, com nomes inventados.
Uso:  python scripts/gerar_exemplo.py  ->  exemplos/entrada_exemplo_08-2026.xlsx
"""
import random
import sys
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

RAIZ = Path(__file__).resolve().parent.parent
random.seed(42)

NOMES = ["JOSE", "JOAO", "ANTONIO", "FRANCISCO", "CARLOS", "PAULO", "PEDRO", "LUCAS", "LUIZ", "MARCOS",
         "LUIS", "GABRIEL", "RAFAEL", "DANIEL", "MARCELO", "BRUNO", "EDUARDO", "FELIPE", "RAIMUNDO", "RODRIGO",
         "MANOEL", "MATEUS", "ANDRE", "FERNANDO", "FABIO", "LEONARDO", "GUSTAVO", "GUILHERME", "LEANDRO", "TIAGO"]
SOBRENOMES = ["SILVA", "SANTOS", "OLIVEIRA", "SOUZA", "RODRIGUES", "FERREIRA", "ALVES", "PEREIRA", "LIMA",
              "GOMES", "COSTA", "RIBEIRO", "MARTINS", "CARVALHO", "ALMEIDA", "LOPES", "SOARES", "FERNANDES",
              "VIEIRA", "BARBOSA", "ROCHA", "DIAS", "NASCIMENTO", "ANDRADE", "MOREIRA", "NUNES", "MARQUES"]

PACOTES = [
    ("04.09.04.024-0", "VASECTOMIA", 1213.11, 39, 0, "Foi cobrado consulta pre cirurgica e procedimento"),
    ("04.09.03.004-0", "RESSECÇÃO ENDOSCÓPICA DE PRÓSTATA", 7570.78, 29, 2,
     "Foi cobrado consulta pre cirurgica, pre anestesica, risco cirurgico, procedimento, anatomopatologico e 2 consultas pos operatorias"),
    ("04.09.01.059-6", "URETEROLITOTRIPSIA TRANSURETEROSCÓPICA", 8459.84, 15, 2,
     "Foi cobrado consulta pre cirurgica, pre anestesica, risco cirurgico, procedimento, retirada do duplo J e consulta pos operatoria"),
]


def nome():
    return f"{random.choice(NOMES)} {random.choice(SOBRENOMES)} {random.choice(['DA', 'DE', 'DOS'])} {random.choice(SOBRENOMES)}"


def main(destino: Path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Faturamento"
    ws["A1"] = "PLANILHA DE FATURAMENTO"
    ws["A2"] = "HOSPITAL HUEB LTDA"
    ws["A3"] = "055041/2025 - 08/2026"
    for c in ("A1", "A2", "A3"):
        ws[c].font = Font(bold=True)
    titulos = ["N°", "NOME DO PACIENTE", "CODIGO SIGTAP", "N° DA CHAVE SISREG", "N° DA AIH",
               "DATA CONSULTA MÉDICA PRÉ CIRÚRGICA", "DATA DE ADMISSÃO", "DATA DA ALTA",
               "DATA DA CONSULTA PÓS OPERATÓRIA", "PROCEDIMENTO", "VALOR DO PROCEDIMENTO", "OBSERVAÇÃO"]
    for i, t in enumerate(titulos, start=1):
        ws.cell(5, i, t).font = Font(bold=True)
    r, n, total, usados = 6, 1, 0.0, set()
    for sigtap, proc, valor, qtd, dias_int, obs in PACOTES:
        for k in range(qtd):
            nm = nome()
            while nm in usados:
                nm = nome()
            usados.add(nm)
            cir = date(2026, 8, 1) + timedelta(days=random.randint(0, 29))   # competência 08/2026 (regra R27)
            pre = cir - timedelta(days=random.randint(5, 40))
            alta = cir + timedelta(days=dias_int + random.choice([0, 0, 0, 1]))
            pos = None if sigtap == "04.09.04.024-0" else alta + timedelta(days=random.randint(7, 20))
            # algumas anomalias de propósito, para as regras terem o que apontar
            if sigtap == "04.09.03.004-0" and k == 3:
                alta = cir + timedelta(days=1)          # R16: internação < 48h
            if sigtap == "04.09.01.059-6" and k == 5:
                pre = cir + timedelta(days=2)           # R14: consulta pré depois da cirurgia
            vals = [n, nm, sigtap, f"{random.randint(400000000, 499999999)}",
                    f"53{random.randint(10, 99)}1{random.randint(10000000, 99999999)}",
                    pre, cir, alta, pos, proc, valor, obs]
            for i, v in enumerate(vals, start=1):
                c = ws.cell(r, i, v)
                if isinstance(v, date):
                    c.number_format = "DD/MM/YYYY"
            total += valor
            r += 1
            n += 1
    ws.cell(r, 10, "TOTAL").font = Font(bold=True)
    ws.cell(r, 11, round(total, 2)).font = Font(bold=True)
    destino.parent.mkdir(parents=True, exist_ok=True)
    wb.save(destino)
    print(f"{n - 1} pacientes, total R$ {total:,.2f} -> {destino}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "exemplos" / "entrada_exemplo_08-2026.xlsx")
