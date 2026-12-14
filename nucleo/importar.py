"""Leitura e validação da planilha de faturamento do hospital (seção 8.1).

Fluxo: ler_planilha() -> validar_linhas() (prévia com erros, editável na tela)
-> gravar() só depois que o auditor confirma.
"""
from __future__ import annotations

import io
import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import openpyxl

from .acesso import normalizar_email, registrar
from .banco import agora
from .calculo import separar_excedente
from .cobranca import docs_cobrados_padrao
from .parametros import Pacote, Parametros, brl

COLUNAS = {
    # chave interna: palavras que identificam o título da coluna (sem acento, maiúsculas)
    "numero": ["N°", "Nº", "NO"],
    "nome": ["NOME DO PACIENTE", "NOME"],
    "sigtap": ["CODIGO SIGTAP", "SIGTAP"],
    "chave_sisreg": ["CHAVE SISREG", "SISREG", "CHAVE"],   # Lago Sul: só "Chave"
    "aih": ["DA AIH", "AIH"],
    "data_consulta_pre": ["CONSULTA MEDICA PRE", "PRE CIRURGICA", "PRE-CIRURGICA"],
    "data_admissao": ["ADMISSAO"],
    "data_alta": ["DATA DA ALTA", "ALTA"],
    "data_consulta_pos_1": ["POS OPERATORIA", "POS-OPERATORIA", "POS CIRURGICA"],
    "procedimento": ["PROCEDIMENTO"],
    "valor": ["VALOR DO PROCEDIMENTO", "VALOR"],
    "observacao": ["OBSERVACAO", "OBSERVACOES"],
}

SIGTAP_RE = r"\b\d\d\.\d\d\.\d\d\.\d{3}-\d\b"
EXTRA_SIGTAP_RE = r"\+ SIGTAP (\d\d\.\d\d\.\d\d\.\d{3}-\d)"   # marca do 2º SIGTAP da célula, no PROCEDIMENTO
TIPO_EXTRA_SIGTAP = "complicacao"   # tipo do item_extra gravado para esse SIGTAP (contrato.yaml, tipos_extras)

LIMITE_LINHAS = 5000  # por aba: acima disso a planilha não é de faturamento mensal (revisão v6, 0.5)

CAMPOS_PREVIA = ["nome", "sigtap", "chave_sisreg", "aih", "data_consulta_pre", "data_admissao",
                 "data_alta", "data_consulta_pos_1", "procedimento", "valor", "observacao"]


def normalizar(txt) -> str:
    txt = "" if txt is None else str(txt)
    txt = unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", txt).strip().upper()


def para_data(v) -> date | None:
    if v is None or v == "" or str(v).strip() in ("-", "—"):
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip()
    for fmt in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"data inválida: {s!r}")


def texto_sem_data(v) -> bool:
    """Texto sem nenhum número no lugar de uma data (ex.: "Sem consulta pos", Lago Sul 08/2026): não é data
    digitada errado, é o hospital dizendo que não houve. A prévia avisa (alerta, não trava) e grava a data vazia.
    Texto com números que não forma data ("31/02/2026") continua erro: pode ser uma data de verdade digitada errado."""
    return isinstance(v, str) and bool(v.strip()) and v.strip() not in ("-", "—") and not re.search(r"\d", v)


def para_valor(v) -> float | None:
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return round(float(v), 2)
    s = str(v).replace("R$", "").replace(" ", "").replace(" ", "").strip()
    # o separador decimal é o último que aparece (revisão v6, 1.6): "1.213,11" e "1,213.11" valem 1213.11
    if "," in s and "." in s:
        decimal = "," if s.rfind(",") > s.rfind(".") else "."
        milhar = "." if decimal == "," else ","
        s = s.replace(milhar, "").replace(decimal, ".")
    elif "," in s:
        s = s.replace(",", ".") if s.count(",") == 1 else s.replace(",", "")
    elif s.count(".") > 1:
        s = s.replace(".", "")
    return round(float(s), 2)


@dataclass
class Cabecalho:
    contrato: str | None
    rotulo: str | None      # "08/2026"
    mes: int | None
    ano: int | None
    hospital: str | None


@dataclass
class Leitura:
    cabecalho: Cabecalho
    linhas: list[dict]                 # valores crus, já com datas/valores convertidos quando possível
    total_declarado: float | None
    arquivo: str
    avisos: list[str] = field(default_factory=list)


def _achar_coluna(titulos: list[str]) -> dict[str, int]:
    mapa: dict[str, int] = {}
    # "PRE- CIRURGICA" / "POS- CIRURGICA" (Lago Sul) e "PRE-CIRURGICA" (HUEB): hífen vira espaço só para casar o título
    titulos = [re.sub(r"\s*-\s*", " ", t) for t in titulos]
    for chave in ["nome", "sigtap", "chave_sisreg", "aih", "data_consulta_pre", "data_admissao",
                  "data_alta", "data_consulta_pos_1", "valor", "observacao", "procedimento", "numero"]:
        for idx, t in enumerate(titulos):
            if idx in mapa.values():
                continue
            if chave == "procedimento" and t != "PROCEDIMENTO":
                continue  # evita casar com "VALOR DO PROCEDIMENTO"
            if chave == "numero" and t not in ("N°", "Nº", "NO", "N", "N.O", "N O"):
                continue
            if chave == "valor":
                continue   # por prioridade, abaixo
            if any(k in t for k in COLUNAS[chave]):
                mapa[chave] = idx
                break
        if chave == "valor":
            # São Mateus: "VALOR SIGTAP" (valor da AIH) vem antes de "VALOR TOTAL" (o cobrado). Procura por prioridade
            # e nunca usa a coluna do valor SIGTAP/AIH.
            for k in ("VALOR DO PROCEDIMENTO", "VALOR TOTAL", "VALOR"):
                idx = next((i for i, t in enumerate(titulos) if i not in mapa.values() and k in t
                            and "SIGTAP" not in t and "AIH" not in t), None)
                if idx is not None:
                    mapa["valor"] = idx
                    break
    return mapa


def _colunas_do_titulo(ws, linha_titulos: int, col: int | None, titulos: list[str]) -> list[int]:
    """Colunas (base 0) cobertas por um título: as da célula mesclada e, sem mesclagem,
    as colunas seguintes com título vazio."""
    if col is None:
        return []
    linha_excel, col_excel = linha_titulos + 1, col + 1
    for faixa in ws.merged_cells.ranges:
        if faixa.min_row <= linha_excel <= faixa.max_row and faixa.min_col <= col_excel <= faixa.max_col:
            return list(range(faixa.min_col - 1, faixa.max_col))
    cols = [col]
    while cols[-1] + 1 < len(titulos) and not titulos[cols[-1] + 1]:
        cols.append(cols[-1] + 1)
    return cols


MESES_POR_NOME = {"JANEIRO": 1, "FEVEREIRO": 2, "MARCO": 3, "ABRIL": 4, "MAIO": 5, "JUNHO": 6, "JULHO": 7,
                  "AGOSTO": 8, "SETEMBRO": 9, "OUTUBRO": 10, "NOVEMBRO": 11, "DEZEMBRO": 12}


def _contrato_formatado(numero: str) -> str:
    """0550522025 ou 055050-2025 -> 055052/2025."""
    numero = numero.replace("-", "/")
    return numero if "/" in numero else f"{numero[:-4]}/{numero[-4:]}"


def ler_contrato_sozinho(texto: str) -> str | None:
    """Linha só com o contrato, sem a competência (Lago Sul: "CONTRATO: Nº 055050-2025")."""
    m = re.search(r"CONTRATO\b[^0-9]*(\d{5,6}[/-]\d{4}|\d{9,10})\b", normalizar(texto))
    return _contrato_formatado(m.group(1)) if m else None


def ler_competencia_sozinha(texto: str) -> tuple[int, int] | None:
    """Linha só com a competência, sem o contrato (Lago Sul: "08/2026"; aceita "COMPETENCIA: 08/2026")."""
    m = re.fullmatch(r"(?:COMPETENCIA\s*:?\s*)?(\d{1,2})/(\d{4})", normalizar(texto))
    if m and 1 <= int(m.group(1)) <= 12:
        return int(m.group(1)), int(m.group(2))
    return None


def ler_competencia_no_texto(texto: str) -> tuple[int, int] | None:
    """Competência no meio de um texto maior (São Mateus: "RESUMO FATURAS ... CONTRATO Nº 055363/2025
    COMPETÊNCIA :08/2026"). Só com a palavra COMPETÊNCIA antes, para não confundir com o número do contrato."""
    m = re.search(r"\bCOMPETENCIA\s*:?\s*(\d{1,2})/(\d{4})\b", normalizar(texto))
    if m and 1 <= int(m.group(1)) <= 12:
        return int(m.group(1)), int(m.group(2))
    return None


def sigtap_formatado(v) -> str | None:
    """SIGTAP só com números (São Mateus: 402010043, número no Excel) vira "04.02.01.004-3"; também só com o hífen do
    dígito verificador (São Mateus Vascular: "040602056-6" → "04.06.02.056-6"). O que já vem formatado, ou não tem
    9–10 dígitos, fica como está."""
    if v is None:
        return None
    s = str(v).strip()
    if s.endswith(".0"):
        s = s[:-2]
    if re.fullmatch(r"\d{8,9}-\d", s):
        s = s.replace("-", "")
    if s.isdigit() and len(s) in (9, 10):
        z = s.zfill(10)
        return f"{z[0:2]}.{z[2:4]}.{z[4:6]}.{z[6:9]}-{z[9]}"
    return s


def sigtap_opme(v) -> str | None:
    """O SIGTAP formatado, quando é do grupo 07 (órteses, próteses e materiais especiais: a tela das hérnias); senão None."""
    s = sigtap_formatado(v)
    return s if s and re.fullmatch(r"07\.\d\d\.\d\d\.\d{3}-\d", s) else None


def datas_da_consulta_pos(v, ano_padrao: int | None = None) -> tuple[date, date] | None:
    """Duas datas na coluna da consulta pós (São Mateus: "24/08;14/09/2026", "31/08;14/09/26", "17/08;24/08"): 1ª e
    2ª consulta pós. A 1ª sem ano usa o ano da 2ª; as duas sem ano usam ano_padrao (o da competência).
    Três datas ou mais (HUEB Otorrino: "28/10/2026; 30/10/2026; 11/11/2026"): a 1ª e a última; as do meio vão para o
    aviso da prévia (datas_do_meio_da_consulta_pos). Devolve None se não for esse formato."""
    if not isinstance(v, str) or ";" not in v:
        return None
    partes = [x.strip() for x in v.split(";")]
    if len(partes) < 2 or not all(partes):
        return None
    partes = [partes[0], partes[-1]]
    try:
        segunda_sem_ano = partes[1].count("/") == 1
        if segunda_sem_ano and ano_padrao:
            partes[1] = f"{partes[1]}/{ano_padrao}"
        segunda = para_data(partes[1])
        primeira_sem_ano = partes[0].count("/") != 2
        primeira = para_data(f"{partes[0]}/{segunda.year}" if primeira_sem_ano else partes[0])
        # virada do ano (revisão v6, N.3): "31/12;05/01" — a 2ª consulta é depois da 1ª
        if primeira and segunda and primeira > segunda:
            if segunda_sem_ano:
                segunda = segunda.replace(year=segunda.year + 1)
            elif primeira_sem_ano:
                primeira = primeira.replace(year=primeira.year - 1)
    except (ValueError, AttributeError):
        return None
    return (primeira, segunda) if primeira and segunda else None


def datas_do_meio_da_consulta_pos(v) -> list[str]:
    """As datas entre a 1ª e a última da coluna da consulta pós ("28/10; 30/10; 11/11" -> ["30/10"])."""
    if not isinstance(v, str) or v.count(";") < 2:
        return []
    return [x.strip() for x in v.split(";")[1:-1] if x.strip()]


def ler_contrato_competencia(texto: str) -> tuple[str | None, int | None, int | None]:
    """Contrato e mês do cabeçalho da planilha. Aceita os jeitos que os hospitais escrevem:
    "055041/2025 - 08/2026" (HUEB), "CONTRATO Nº 0550522025 - AGOSTO 2026" (HC Ceilândia) e o número com hífen
    "055050-2025 - 08/2026". O número sai sempre como "055052/2025". (Contrato e competência em linhas separadas,
    como no Lago Sul: ler_contrato_sozinho e ler_competencia_sozinha.)"""
    t = normalizar(texto)
    numero = r"(\d{5,6}[/-]\d{4}|\d{9,10})"
    m = re.search(numero + r"\s*-\s*(\d{1,2})/(\d{4})", t)
    if m:
        mes, ano = int(m.group(2)), int(m.group(3))
    else:
        m = re.search(numero + r"\s*-\s*([A-Z]+)\s*(?:/|DE)?\s*(\d{4})", t)
        if not m or m.group(2) not in MESES_POR_NOME:
            return None, None, None
        mes, ano = MESES_POR_NOME[m.group(2)], int(m.group(3))
    return _contrato_formatado(m.group(1)), mes, ano


def _valor_em_outra_aba(wb, linha_titulos: int, principal) -> tuple[str, list[list], int] | None:
    """(nome da aba, linhas, coluna) da coluna de valor numa aba que não é a principal, com o título "VALOR..." na
    MESMA linha dos títulos da aba principal (as linhas das duas abas se correspondem uma a uma)."""
    for ws in wb.worksheets:
        if ws is principal:
            continue
        linhas = [list(r) for r in ws.iter_rows(values_only=True)]
        if linha_titulos >= len(linhas):
            continue
        for col, c in enumerate(linhas[linha_titulos]):
            if normalizar(c).startswith("VALOR"):
                return ws.title, linhas, col
    return None


def ler_planilha(arquivo, nome_arquivo: str | None = None) -> Leitura:
    if isinstance(arquivo, (bytes, bytearray)):
        wb = openpyxl.load_workbook(io.BytesIO(arquivo), data_only=True)
    elif hasattr(arquivo, "read"):
        wb = openpyxl.load_workbook(io.BytesIO(arquivo.read()), data_only=True)
    else:
        wb = openpyxl.load_workbook(arquivo, data_only=True)
        nome_arquivo = nome_arquivo or Path(arquivo).name
    cab = Cabecalho(None, None, None, None, None)

    def ler_cabecalho(texto: str) -> None:
        if not cab.rotulo:
            contrato, mes, ano = ler_contrato_competencia(texto)
            if contrato:
                cab.contrato, cab.mes, cab.ano = contrato, mes, ano
                cab.rotulo = f"{mes:02d}/{ano}"
            else:   # contrato e competência em linhas separadas (Lago Sul) ou no meio do texto (São Mateus)
                cab.contrato = cab.contrato or ler_contrato_sozinho(texto)
                comp = ler_competencia_sozinha(texto) or ler_competencia_no_texto(texto)
                if comp and cab.contrato:
                    cab.mes, cab.ano = comp
                    cab.rotulo = f"{comp[0]:02d}/{comp[1]}"
        if "HOSPITAL" in normalizar(texto) and not cab.hospital:
            cab.hospital = texto.strip()

    # A linha de títulos fica na 1ª aba; no São Mateus (PDF convertido), a 1ª aba só tem o título e a tabela está na
    # 2ª ("Table 2"). O cabeçalho é lido de todas as abas até a dos títulos, na ordem.
    ws, rows, linha_titulos = None, [], None
    for aba in wb.worksheets:
        if (aba.max_row or 0) > LIMITE_LINHAS:   # revisão v6, 0.5: planilha mensal tem centenas de linhas, não milhares
            raise ValueError(f"A aba '{aba.title}' tem {aba.max_row} linhas (limite {LIMITE_LINHAS}). Confira se é a "
                             "planilha de faturamento do mês.")
        linhas_aba = [list(r) for r in aba.iter_rows(values_only=True)]
        for i, r in enumerate(linhas_aba[:30]):
            ler_cabecalho(" ".join(str(c) for c in r if c is not None))
            if any(re.search(r"\bNOME (DO )?PACIENTE\b", normalizar(c)) for c in r):   # HUEB: "do"; vascular: sem
                ws, rows, linha_titulos = aba, linhas_aba, i
                break
        if linha_titulos is not None:
            break
    if linha_titulos is None:
        raise ValueError("Não encontrei a linha de títulos (coluna 'NOME DO PACIENTE' ou 'NOME PACIENTE').")

    titulos = [normalizar(c) for c in rows[linha_titulos]]
    mapa = _achar_coluna(titulos)
    avisos = []
    # Valor em outra aba (Lago Sul - Cabeça e Pescoço, 08/2026: o PDF convertido pôs "VALOR DO PROCEDIMENTO" na
    # aba "Table 2", na mesma linha do Excel de cada paciente). Só quando a aba principal não tem a coluna.
    valor_fora = _valor_em_outra_aba(wb, linha_titulos, ws) if "valor" not in mapa else None
    if valor_fora:
        avisos.append(f"Valor lido da aba '{valor_fora[0]}' (mesma linha de cada paciente).")
    faltando = [c for c in ("nome", "sigtap", "chave_sisreg", "aih", "valor")
                if c not in mapa and not (c == "valor" and valor_fora)]
    avisos += [f"Coluna não encontrada: {c}" for c in faltando]
    cols_valor = _colunas_do_titulo(ws, linha_titulos, mapa.get("valor"), titulos)

    def ler_valor(r, i):
        """O PDF convertido costuma separar 'R$' e o número em duas células sob o mesmo título.
        Devolve o primeiro número encontrado; se não houver, o texto da primeira célula preenchida."""
        texto = None
        if valor_fora:
            _, linhas_fora, col = valor_fora
            r, cols = (linhas_fora[i] if i < len(linhas_fora) else []), [col]
        else:
            cols = cols_valor
        for col in cols:
            v = r[col] if col < len(r) else None
            if v is None or str(v).strip() in ("", "R$"):
                continue
            try:
                return para_valor(v)
            except ValueError:
                texto = texto or str(v)
        return texto

    linhas, total = [], None
    for i, r in enumerate(rows[linha_titulos + 1:], start=linha_titulos + 1):
        def g(c):
            return r[mapa[c]] if c in mapa and mapa[c] < len(r) else None
        nome = g("nome")
        valor = ler_valor(r, i)
        if (nome is None or str(nome).strip() == "") and valor is None:
            continue   # linha vazia ou só com texto solto
        sig_opme = sigtap_opme(g("sigtap"))
        if sig_opme and isinstance(valor, float) and linhas and (
                nome is None or str(nome).strip() == "" or normalizar(nome) == normalizar(linhas[-1]["nome"])):
            # HC Ceilândia - Cirurgia Geral: a tela (OPME, grupo 07 do SIGTAP) vem numa linha própria, abaixo do pacote,
            # com nome, chave e datas mesclados (ou repetidos). Soma no paciente de cima; a sobra acima do pacote vira o
            # extra "opme" na gravação (pacotes.yaml, excedente_como_extra).
            ant = linhas[-1]
            if isinstance(ant["valor"], float):
                ant["valor"] = round(ant["valor"] + valor, 2)
            # o SIGTAP da tela fica no texto do PROCEDIMENTO (a prévia é editável e só guarda as colunas): a validação o
            # lê de lá para avisar tela fora da lista do contrato
            proc = " ".join(x for x in (sig_opme, str(g("procedimento") or "").strip()) if x)
            ant["procedimento"] = " + ".join(x for x in (str(ant.get("procedimento") or "").strip(), proc) if x)
            avisos.append(f"OPME {sig_opme} ({brl(valor)}) da linha {i + 1} somada ao paciente de cima "
                          f"({str(ant['nome']).strip()}).")
            continue
        if nome is None or "TOTAL" in normalizar(nome) or (str(nome).strip() == "" and valor is not None):
            if isinstance(valor, float):
                total = valor
            continue
        bruto = {c: g(c) for c in CAMPOS_PREVIA}
        bruto["valor"] = valor
        for c in ("sigtap", "chave_sisreg", "aih"):
            if bruto[c] is not None:
                bruto[c] = str(bruto[c]).strip()
                if bruto[c].endswith(".0"):
                    bruto[c] = bruto[c][:-2]
        varios = re.findall(SIGTAP_RE, str(bruto["sigtap"] or ""))
        sem_pontos = False
        if len(varios) <= 1 and re.search(r"[+/]", str(bruto["sigtap"] or "")):
            # Otorrino (057933/2026): "0404010520 + 0404010415 + 0209040041 + 0902010018", códigos sem os pontos
            partes = [sigtap_formatado(x) for x in re.split(r"[+/]", str(bruto["sigtap"])) if x.strip()]
            if len(partes) > 1 and all(x and re.fullmatch(SIGTAP_RE, x) for x in partes):
                varios, sem_pontos = partes, True
        if len(varios) > 1 and sem_pontos:
            bruto["sigtap"] = varios[0]
            bruto["procedimento"] = " ".join(
                [str(bruto.get("procedimento") or "").strip()] + [f"+ SIGTAP {s}" for s in varios[1:]]).strip()
            avisos.append(f"Linha {i + 1} ({str(bruto['nome']).strip()}): {len(varios)} SIGTAP na mesma célula; "
                          f"{varios[0]} é o pacote e {', '.join(varios[1:])} são separados na gravação (item do pacote "
                          "ou extra pela tabela SIGTAP).")
        elif len(varios) > 1:
            # HUEB - Cirurgia Geral (11/2026): "04.07.04.009-9 / 04.07.04.003-0" (hernioplastia + drenagem de hematoma
            # pela tabela SIGTAP, cl. 4.3.9.9). O 1º é o pacote; os outros vão para o PROCEDIMENTO com a marca
            # "+ SIGTAP" (a prévia só guarda as colunas) e viram extra na gravação, com o valor citado na OBSERVAÇÃO.
            bruto["sigtap"] = varios[0]
            bruto["procedimento"] = " ".join(
                [str(bruto.get("procedimento") or "").strip()] + [f"+ SIGTAP {s}" for s in varios[1:]]).strip()
            avisos.append(f"Linha {i + 1} ({str(bruto['nome']).strip()}): {len(varios)} SIGTAP na mesma célula; "
                          f"{varios[0]} é o pacote e {', '.join(varios[1:])} vai como extra.")
        bruto["sigtap"] = sigtap_formatado(bruto["sigtap"])
        duas = datas_da_consulta_pos(bruto["data_consulta_pos_1"], cab.ano)
        if duas:   # "24/08;14/09/2026": a 1ª vira a consulta pós; a 2ª só aparece no aviso da prévia
            bruto["datas_pos_do_meio"] = datas_do_meio_da_consulta_pos(bruto["data_consulta_pos_1"])
            bruto["data_consulta_pos_1"], bruto["data_consulta_pos_2_planilha"] = duas
        for c in ("data_consulta_pre", "data_admissao", "data_alta", "data_consulta_pos_1"):
            try:
                bruto[c] = para_data(bruto[c])
            except ValueError:
                bruto[c] = str(bruto[c])   # mantém o texto para a validação apontar
        bruto["nome"] = str(bruto["nome"]).strip()
        linhas.append(bruto)

    return Leitura(cab, linhas, total, nome_arquivo or "planilha.xlsx", avisos)


def itens_declarados(texto: str | None, pacote: Pacote) -> dict[str, int]:
    """Lê a coluna OBSERVAÇÃO ("Foi cobrado consulta pre cirurgica, ...") por palavras-chave."""
    t = normalizar(texto).lower()
    if not t:
        return {}
    out: dict[str, int] = {}
    consulta = 0
    if re.search(r"pre[\s-]*(cirurg|operat|consult)", t):   # HUEB Cirurgia Geral: "pré consulta"
        consulta += 1
    if re.search(r"pre[\s-]*anest", t):
        consulta += 1
    m = re.search(r"(\d)\s*consultas?\s*pos", t)
    if m:
        consulta += int(m.group(1))
    else:
        consulta += len(re.findall(r"pos[\s-]*(cirurg|operat|consult)", t))
    if not consulta:   # "+3 Consultas" sem dizer quais (Lago Sul - Cabeça e Pescoço): conta; quais = ordem do checklist
        m = re.search(r"(\d)\s*consultas?\b", t)
        consulta = int(m.group(1)) if m else 0
    sig_consulta = pacote.item_consulta
    if consulta and pacote.item(sig_consulta):
        out[sig_consulta] = consulta
    if ("risco" in t or re.search(r"\boci\b", t)) and pacote.tem_oci:
        out[pacote.item_oci] = 1
    if re.search(r"\bprocedimento\b|\bcirurgia\b(?![\s-]*(pre|pos))", t):
        out[pacote.sigtap_principal] = 1
    # Demais itens: palavras definidas por pacote em pacotes.yaml (palavras_itens), ex.: duplo J, AP, Doppler.
    for sigtap, palavras in pacote.palavras_itens.items():
        item = pacote.item(sigtap)
        if item and any(normalizar(w).lower() in t for w in palavras):
            out[sigtap] = item.qtd_prevista
    return out


def itens_declarados_texto(linha: dict, pacote: Pacote) -> str | None:
    """Texto em que o hospital declara os itens cobrados: a OBSERVAÇÃO; sem ela, o PROCEDIMENTO quando o pacote
    pede (pacotes.yaml, itens_no_procedimento). É o que fica gravado em atendimento.itens_declarados."""
    obs = linha.get("observacao")
    if (obs is None or not str(obs).strip()) and pacote.itens_no_procedimento:
        return linha.get("procedimento")
    return obs


def extras_sigtap(linha: dict) -> list[tuple[str, float | None]]:
    """2º SIGTAP da célula (marca "+ SIGTAP" no PROCEDIMENTO, ver ler_planilha) com o valor citado na OBSERVAÇÃO
    ("cobrado R$ 437,83 tabela do sigtap a drenagem de hematoma"), na mesma ordem. Valor None quando a OBSERVAÇÃO não
    traz um "R$" para cada SIGTAP: a validação barra até o auditor escrever o valor."""
    sigs = re.findall(EXTRA_SIGTAP_RE, str(linha.get("procedimento") or ""))
    if not sigs:
        return []
    valores = [float(v.replace(".", "").replace(",", "."))
               for v in re.findall(r"R\$\s*(\d{1,3}(?:\.\d{3})*,\d{2})", str(linha.get("observacao") or ""))]
    if len(valores) != len(sigs):
        return [(s, None) for s in sigs]
    return list(zip(sigs, valores))


def valor_dos_extras_sigtap(linha: dict) -> float:
    return round(sum(v for _, v in extras_sigtap(linha) if v), 2)


def excedente_extra(linha: dict, pacote: Pacote | None, data_ref: date) -> float | None:
    """Valor acima do pacote que a planilha explica como exame pela tabela SIGTAP (pacotes.yaml, excedente_como_extra;
    São Mateus: "4.7.1.5 ... TSH e T4 livre ... SIGTAP", R$ 20,56). Devolve a sobra, que o importador grava como item
    extra; None quando o pacote não pede, o valor não passa do pacote ou o texto não cita as palavras."""
    cfg = pacote.excedente_como_extra if pacote else None
    valor = linha.get("valor")
    if not cfg or not isinstance(valor, (int, float)):
        return None
    sobra = round(valor - valor_dos_extras_sigtap(linha) - pacote.valor_contratual(data_ref), 2)
    if sobra <= 0.005:
        return None
    if cfg.get("sem_texto"):   # São Mateus Cirurgia Geral: a tela das hérnias vem somada, sem texto na OBSERVAÇÃO
        return sobra
    texto = normalizar(" ".join(str(linha.get(c) or "") for c in ("observacao", "procedimento"))).lower()
    if any(re.search(r"\b" + re.escape(normalizar(p).lower()), texto) for p in cfg.get("palavras", [])):
        return sobra
    return None


def qtd_do_extra(sobra: float, cfg: dict) -> tuple[int, bool]:
    """(quantidade, fecha?) do extra separado: com valor_unitario (tela média, R$ 125,00), quantas unidades a sobra
    paga e se fecha exato; sem valor_unitario, 1."""
    unit = float(cfg.get("valor_unitario") or 0)
    if unit <= 0:
        return 1, True
    qtd = round(sobra / unit)
    return (qtd, True) if qtd >= 1 and abs(qtd * unit - sobra) < 0.005 else (1, False)


def cobranca_parcial(linha: dict, pacote: Pacote, data_ref: date) -> dict[str, int] | None:
    """Itens cobrados quando o valor fica abaixo do pacote e a OBSERVAÇÃO declara itens que somam exatamente o valor
    (HUEB - Cirurgia Geral, 11/2026: "Foi cobrado pré consulta e risco cirurgico", R$ 230,00); senão None."""
    valor = linha.get("valor")
    if not isinstance(valor, (int, float)) or valor >= pacote.valor_contratual(data_ref) - 0.005:
        return None
    decl = itens_declarados(itens_declarados_texto(linha, pacote), pacote)
    soma = round(sum(q * pacote.item(s).valor(data_ref) for s, q in decl.items() if pacote.item(s)), 2)
    return decl if decl and abs(soma - valor) < 0.005 else None


def extras_configurados(linha: dict, pacote: Pacote | None) -> list[dict]:
    """Extras pagos pela tabela SIGTAP na mesma linha, pelo pacotes.yaml (extras_por_sigtap; Otorrino 057933/2026:
    videoendoscopia nasal R$ 45,50 e OCI R$ 130,00). Valem os códigos da célula SIGTAP (marca "+ SIGTAP" no
    PROCEDIMENTO) e, para o código que não veio na célula, as palavras do PROCEDIMENTO/OBSERVAÇÃO ("CONSULTA + OCI"),
    desde que o valor cobrado comporte o extra. O valor é o do contrato, nunca o "R$" da OBSERVAÇÃO (que também cita o
    valor do pacote). Código da célula sem configuração volta com valor None (a validação barra)."""
    cfg = (pacote.extras_por_sigtap if pacote else None) or {}
    if not cfg:
        return []
    marcados = re.findall(EXTRA_SIGTAP_RE, str(linha.get("procedimento") or ""))
    out: list[dict] = []
    for sig in marcados:
        c = cfg.get(sig)
        if c and c.get("do_pacote"):
            continue
        if c is None and pacote.item(sig):
            continue   # item do pacote citado na célula
        out.append({"sigtap": sig, "tipo": (c or {}).get("tipo"), "valor": float(c["valor"]) if c else None,
                    "origem": "sigtap"})
    valor = linha.get("valor")
    texto = normalizar(" ".join(str(linha.get(c) or "") for c in ("procedimento", "observacao"))).lower()
    texto = re.sub(r"\+ sigtap \S+", " ", texto)
    for sig, c in cfg.items():
        if c.get("do_pacote") or sig in marcados or not c.get("palavras"):
            continue
        if not any(re.search(r"\b" + re.escape(normalizar(w).lower()) + r"\b", texto) for w in c["palavras"]):
            continue
        ja = sum(e["valor"] or 0 for e in out)
        # na linha da cirurgia, o pacote inteiro tem de continuar cabendo ("videoendoscopia não cobrada" na
        # OBSERVAÇÃO de uma cobrança de R$ 7.364,88 não tira R$ 45,50 do pacote)
        piso = pacote.valor_total if sigtap_formatado(linha.get("sigtap")) == pacote.sigtap_principal else 0.0
        if isinstance(valor, (int, float)) and valor - ja - float(c["valor"]) - piso < -0.005:
            continue
        out.append({"sigtap": sig, "tipo": c.get("tipo"), "valor": float(c["valor"]), "origem": "palavra"})
    return out


def cobranca_de_item(linha: dict, pacote: Pacote, data_ref: date) -> tuple[dict[str, int], float] | None:
    """Linha só com o SIGTAP de um item do pacote (pacotes.yaml, aceita_sigtap_de_item; Otorrino: a consulta do
    paciente devolvido à regulação): ({sigtap: quantidade}, sobra). A quantidade é o valor sem os extras dividido
    pelo preço do item (até a quantidade prevista); a sobra que nenhum item explica volta à parte. None quando a
    linha é do procedimento principal ou o pacote não aceita."""
    sig = str(linha.get("sigtap") or "").strip()
    item = pacote.item(sig) if pacote and pacote.aceita_sigtap_de_item else None
    valor = linha.get("valor")
    if item is None or sig == pacote.sigtap_principal or not isinstance(valor, (int, float)):
        return None
    resto = round(valor - sum(e["valor"] or 0 for e in extras_configurados(linha, pacote)), 2)
    unit = item.valor(data_ref)
    qtd = min(int((resto + 0.005) // unit), item.qtd_prevista) if unit > 0 else 0
    return ({sig: qtd} if qtd else {}), round(resto - qtd * unit, 2)


def inferir_cobrados(valor: float | None, observacao: str | None, pacote: Pacote, data_ref: date) -> dict[str, int]:
    """Dúvida 10: pacote cheio = todos os itens cobrados. Se o valor for diferente,
    usa o que a OBSERVAÇÃO declara (se a soma bater); senão, todos os itens."""
    cheio = {i.sigtap: i.qtd_prevista for i in pacote.itens}
    if valor is None or abs(valor - pacote.valor_contratual(data_ref)) < 0.005 or valor > pacote.valor_contratual(data_ref):
        return cheio
    decl = itens_declarados(observacao, pacote)
    soma = round(sum(q * pacote.item(s).valor(data_ref) for s, q in decl.items() if pacote.item(s)), 2)
    if decl and abs(soma - valor) < 0.005:
        return decl
    return decl or cheio


def validar_linhas(linhas: list[dict], p: Parametros, hoje: date | None = None,
                   data_ref: date | None = None) -> list[list[tuple[str, str]]]:
    """Para cada linha, lista de (nível, mensagem).

    Só é 'erro' (impede gravar) o que torna a linha inutilizável: sem nome, SIGTAP fora do
    contrato, valor ausente ou data ilegível. Problemas nos dados do hospital (chave/AIH
    vazia ou repetida, datas faltando ou incoerentes) são 'alerta': a linha entra e as
    regras da validação (R01, R04, R22, R23) apontam o problema para o auditor decidir."""
    hoje = hoje or date.today()
    chaves: dict[str, int] = {}
    aihs: dict[str, int] = {}
    resultado = []
    for i, l in enumerate(linhas):
        prob: list[tuple[str, str]] = []
        if not (l.get("nome") or "").strip():
            prob.append(("erro", "Nome obrigatório"))
        pac = p.pacote_por_sigtap(str(l.get("sigtap") or ""))
        if not pac:
            prob.append(("erro", f"SIGTAP fora do contrato: {l.get('sigtap')}"))
        chave = (str(l.get("chave_sisreg") or "")).strip()
        if not chave:
            prob.append(("alerta", "Chave SISREG vazia (R01 vai sinalizar)"))
        elif chave in chaves:
            prob.append(("alerta", f"Chave SISREG repetida (linha {chaves[chave] + 1}) — possível cobrança em duplicidade (R04)"))
        else:
            chaves[chave] = i
        aih = str(l.get("aih") or "").strip()
        if not aih:
            prob.append(("alerta", "Nº da AIH vazio"))
        elif aih in aihs:
            prob.append(("alerta", f"AIH repetida (linha {aihs[aih] + 1}) — possível cobrança em duplicidade (R04)"))
        else:
            aihs[aih] = i
        datas = {}
        for c, nome in (("data_consulta_pre", "consulta pré"), ("data_admissao", "admissão"),
                        ("data_alta", "alta"), ("data_consulta_pos_1", "consulta pós")):
            v = l.get(c)
            if v in (None, ""):
                if c in ("data_admissao", "data_alta", "data_consulta_pre"):
                    prob.append(("alerta", f"Data de {nome} vazia"))
                continue
            if isinstance(v, datetime):
                v = v.date()
            if texto_sem_data(v):
                prob.append(("alerta", f"Data de {nome} com texto no lugar da data: '{v.strip()}' (será gravada vazia; "
                                       "confira no prontuário)"))
                continue
            if not isinstance(v, date):
                try:
                    v = para_data(v)
                except ValueError:
                    prob.append(("erro", f"Data de {nome} inválida: {v}"))
                    continue
            datas[c] = v
            if v > hoje:
                prob.append(("alerta", f"Data de {nome} no futuro (R22 vai bloquear até corrigir)"))
        if "data_alta" in datas and "data_admissao" in datas and datas["data_alta"] < datas["data_admissao"]:
            prob.append(("alerta", "Alta antes da admissão (R22 vai bloquear até corrigir conforme prontuário)"))
        if "data_consulta_pre" in datas and "data_admissao" in datas and datas["data_admissao"] < datas["data_consulta_pre"]:
            prob.append(("alerta", "Admissão anterior à consulta pré (R14 vai sinalizar)"))
        valor = l.get("valor")
        cfg_extras = extras_configurados(l, pac) if pac else []
        de_item = cobranca_de_item(l, pac, data_ref or hoje) if pac and isinstance(valor, (int, float)) else None
        for e in cfg_extras:   # Otorrino: vídeo e OCI pela tabela SIGTAP (pacotes.yaml, extras_por_sigtap)
            if e["valor"] is None:
                prob.append(("erro", f"SIGTAP {e['sigtap']} fora do contrato (nem item do pacote, nem extra previsto)"))
            else:
                nome_tipo = (p.regras.get("tipos_extras") or {}).get(e["tipo"], e["tipo"])
                prob.append(("alerta", f"{nome_tipo} ({brl(e['valor'])}, SIGTAP {e['sigtap']}) separado como extra"
                                       + (" pelo texto da linha" if e["origem"] == "palavra" else "")
                                       + ": confira o laudo (R18)"))
        if not isinstance(valor, (int, float)):
            prob.append(("erro", "Valor do procedimento vazio" if valor in (None, "") else f"Valor inválido: {valor}"))
        elif de_item is not None:
            # Otorrino: só a consulta cobrada (paciente devolvido à regulação); cobrança parcial do pacote
            cob, resto = de_item
            itens = ", ".join(f"{q} × {pac.item(s).descricao}" for s, q in cob.items()) or "nenhum item"
            prob.append(("alerta", f"Cobrança parcial de {brl(valor)}: {itens}, sem a cirurgia (paciente devolvido "
                                   "à regulação?)"))
            if resto > 0.005:
                prob.append(("alerta", f"{brl(resto)} sem item correspondente: separado como exame extra sem SIGTAP; "
                                       "confira a justificativa (R18)"))
        elif pac and cfg_extras and abs(valor - sum(e["valor"] or 0 for e in cfg_extras)
                                        - pac.valor_contratual(data_ref or hoje)) <= 0.005:
            pass   # pacote cheio + extras pela tabela SIGTAP (Otorrino)
        elif pac and (parcial := cobranca_parcial(l, pac, data_ref or hoje)):
            # HUEB - Cirurgia Geral (11/2026): paciente não operado, cobrados só a consulta pré e o risco (R$ 230,00),
            # e a OBSERVAÇÃO explica o valor centavo a centavo (Pedro, 11/12/2026)
            itens = ", ".join(f"{q} × {pac.item(s).descricao}" for s, q in parcial.items())
            sem_cirurgia = "" if pac.sigtap_principal in parcial else " Sem a cirurgia: paciente não operado?"
            prob.append(("alerta", f"Cobrança parcial de {brl(valor)}: {itens}, como diz a observação.{sem_cirurgia}"))
        elif pac and valor < 0.1 * pac.valor_contratual(data_ref or hoje):
            # valor lido 1.000 vezes menor (separador trocado) ou digitado errado: não deixa gravar (revisão v6, 1.6)
            prob.append(("erro", f"Valor {brl(valor)} menor que 10% do pacote "
                                 f"({brl(pac.valor_contratual(data_ref or hoje))}): confira o separador de milhar"))
        elif pac and (sobra := excedente_extra(l, pac, data_ref or hoje)):
            cfg = pac.excedente_como_extra
            nome_tipo = (p.regras.get("tipos_extras") or {}).get(cfg.get("tipo"), cfg.get("tipo"))
            comprovante = "o lacre" if cfg.get("tipo") == "opme" else "o laudo"
            if cfg.get("valor_unitario"):   # tela (OPME) das hérnias e TSH/T4 do São Mateus: teto do contrato
                unit = float(cfg["valor_unitario"])
                extra, qtd = separar_excedente(sobra, cfg)
                prob.append(("alerta", f"{brl(extra)} acima do pacote separados como {nome_tipo} (qtd {qtd}), previsto "
                                       f"até {cfg.get('max_qtd') or '-'} × {brl(unit)}: confira {comprovante} (R18)"))
                if sobra - extra > 0.005:   # telas contadas pelo valor: só sobra o que passa do máximo × teto
                    prob.append(("alerta", f"{brl(sobra - extra)} da sobra de {brl(sobra)} acima do previsto no "
                                           f"contrato ({cfg.get('clausula', '')}): fica no valor do pacote e a R08 glosa"))
            else:
                prob.append(("alerta", f"{brl(sobra)} acima do pacote separados como exame extra "
                                       f"({cfg.get('tipo')}): confira {comprovante} (R18)"))
        elif pac and abs(valor - pac.valor_contratual(data_ref or hoje)) > 0.005:
            prob.append(("alerta", f"Valor diferente do pacote ({pac.valor_contratual(data_ref or hoje):.2f}) — R08"))
        if isinstance(l.get("data_consulta_pos_2_planilha"), date):
            vai_pro_checklist = pac and any(d.id == "consulta_pos_2" for d in p.documentos_do_pacote(pac.id))
            prob.append(("alerta", f"2ª data informada na consulta pós ({l['data_consulta_pos_2_planilha']:%d/%m/%Y}): "
                                   + ("já preenchida na 2ª consulta pós do checklist; confirme no prontuário"
                                      if vai_pro_checklist else "confira a consulta pós do AP")))
        if l.get("datas_pos_do_meio"):
            prob.append(("alerta", f"Mais de duas datas na consulta pós: {'; '.join(l['datas_pos_do_meio'])} ficou de "
                                   "fora (vale a 1ª e a última); confira no prontuário"))
        proc = normalizar(l.get("procedimento"))
        if pac and proc and pac.palavra_chave_procedimento not in proc and de_item is None:
            prob.append(("alerta", f"Procedimento '{l.get('procedimento')}' não corresponde ao SIGTAP"))
        # Tela em linha própria (HC Ceilândia): o SIGTAP dela foi para o PROCEDIMENTO ao juntar as linhas
        cfg_opme = (pac.excedente_como_extra or {}) if pac else {}
        for sig in re.findall(r"\b07\.\d\d\.\d\d\.\d{3}-\d\b", str(l.get("procedimento") or "")):
            if cfg_opme.get("tipo") != "opme":
                prob.append(("alerta", f"OPME {sig} cobrada num pacote sem OPME prevista no contrato (R08)"))
            elif cfg_opme.get("sigtaps") and sig not in cfg_opme["sigtaps"]:
                prob.append(("alerta", f"Tela {sig} não está na lista do contrato ({cfg_opme.get('clausula', '')}: "
                                       f"{', '.join(cfg_opme['sigtaps'])}): confira"))
        # 2º SIGTAP da célula (HUEB - Cirurgia Geral): extra de complicação pela tabela SIGTAP (cl. 4.3.9.9)
        tipo_extra = (p.regras.get("tipos_extras") or {}).get(TIPO_EXTRA_SIGTAP, "Complicação/intercorrência")
        for sig, v in ([] if pac and (pac.extras_por_sigtap or pac.aceita_sigtap_de_item) else extras_sigtap(l)):
            if v is None:
                prob.append(("erro", f"SIGTAP {sig} sem valor: escreva na observação o valor cobrado dele "
                                      f"(ex.: \"R$ 437,83\")"))
            else:
                prob.append(("alerta", f"SIGTAP {sig} ({brl(v)}) separado como extra {tipo_extra}: confira a "
                                       "justificativa na descrição cirúrgica ou no relatório médico (R18)"))
        resultado.append(prob)
    return resultado


def avisos_de_preco(p: Parametros, data_ref: date) -> list[str]:
    """Itens sem preço vigente na competência (plano M4): o cálculo usa o último preço já iniciado."""
    out = []
    for pac in p.pacotes.values():
        for it in pac.itens_sem_preco_vigente(data_ref):
            out.append(f"{pac.nome}: {it.descricao} sem preço vigente em {data_ref:%m/%Y}; "
                       f"será usado R$ {it.valor(data_ref):.2f}. Confira parametros/pacotes.yaml.")
    return out


def conferir_total(linhas: list[dict], total_declarado: float | None) -> tuple[float, bool]:
    soma = round(sum(l["valor"] for l in linhas if isinstance(l.get("valor"), (int, float))), 2)
    return soma, (total_declarado is None or abs(soma - total_declarado) < 0.005)


def _texto(v) -> str:
    return "" if v is None or (isinstance(v, float) and v != v) else str(v).strip()


def gravar(conn, leitura_cab: Cabecalho, linhas: list[dict], p: Parametros, arquivo: str,
           total_declarado: float | None, processo_sei: str | None = None,
           data_recebimento: str | None = None, reclamacoes: int = 0, por: str | None = None) -> int:
    """Grava a competência e os atendimentos (ordem alfabética). Devolve o id da competência.
    por: e-mail de quem importou (None = rotina interna/testes)."""
    data_ref = date(leitura_cab.ano, leitura_cab.mes, 1)
    with conn:
        cur = conn.execute(
            "INSERT INTO competencia (mes, ano, rotulo, processo_sei, data_recebimento, reclamacoes_ouvidoria,"
            " arquivo_importado, total_declarado, status, criado_em, importada_por) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (leitura_cab.mes, leitura_cab.ano, leitura_cab.rotulo, processo_sei, data_recebimento,
             reclamacoes, arquivo, total_declarado, "aberta", agora(), normalizar_email(por) or None),
        )
        comp_id = cur.lastrowid
        ordenadas = sorted(linhas, key=lambda l: normalizar(l["nome"]))
        for n, l in enumerate(ordenadas, start=1):
            pac = p.pacote_por_sigtap(str(l["sigtap"]))
            declarado = itens_declarados_texto(l, pac)
            # São Mateus: TSH e T4 (cl. 4.7.1.5) cobrados junto com o pacote → o pacote fica com o valor contratual e
            # a sobra vira um exame extra; o total cobrado do paciente continua o da planilha.
            sobra = excedente_extra(l, pac, data_ref)
            if sobra:   # o que passa do teto do contrato fica no pacote: a R08 glosa (revisão v6, N.1)
                sobra, qtd_extra = separar_excedente(sobra, pac.excedente_como_extra)
            extras_sig = [(s, v) for s, v in extras_sigtap(l) if v]   # 2º SIGTAP da célula (HUEB - Cirurgia Geral)
            # Otorrino (057933/2026): vídeo e OCI pela configuração do pacote; consulta só do devolvido à regulação
            extras_cfg, de_item = [], None
            if pac.extras_por_sigtap or pac.aceita_sigtap_de_item:
                extras_sig = []
                extras_cfg = [e for e in extras_configurados(l, pac) if e["valor"]]
                de_item = cobranca_de_item(l, pac, data_ref)
                if de_item and de_item[1] > 0.005:   # sobra sem item: extra "exame", a R18 glosa até justificar
                    extras_cfg.append({"sigtap": None, "tipo": "exame", "valor": de_item[1]})
            valor_pacote = round(l["valor"] - (sobra or 0) - sum(v for _, v in extras_sig)
                                 - sum(e["valor"] for e in extras_cfg), 2)
            def iso(v):
                v = para_data(v) if v not in (None, "") and not texto_sem_data(v) else None
                return v.isoformat() if v else None
            cur = conn.execute(
                "INSERT INTO atendimento (competencia_id, ordem, nome, chave_sisreg, aih_planilha, pacote_id,"
                " sigtap_importado, procedimento_importado, valor_cobrado, data_consulta_pre, data_admissao,"
                " data_alta, data_consulta_pos_1, itens_declarados, correcoes, status)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (comp_id, n, l["nome"].strip(), _texto(l.get("chave_sisreg")), _texto(l.get("aih")), pac.id,
                 l["sigtap"], l.get("procedimento"), valor_pacote, iso(l.get("data_consulta_pre")),
                 iso(l.get("data_admissao")), iso(l.get("data_alta")), iso(l.get("data_consulta_pos_1")),
                 declarado, json.dumps({}), "nao_iniciado"),
            )
            at_id = cur.lastrowid
            if sobra:   # laudo/lacre ainda não conferido: tem_justificativa = 0 (a R18 propõe glosar até o auditor marcar)
                conn.execute("INSERT INTO item_extra (atendimento_id, tipo, sigtap, qtd, valor_cobrado, tem_justificativa)"
                             " VALUES (?,?,?,?,?,?)", (at_id, pac.excedente_como_extra.get("tipo", "exame"), None,
                                                       qtd_extra, sobra, 0))
            for sig, v in extras_sig:   # justificativa ainda não conferida: a R18 propõe glosar até o auditor marcar
                conn.execute("INSERT INTO item_extra (atendimento_id, tipo, sigtap, qtd, valor_cobrado, tem_justificativa)"
                             " VALUES (?,?,?,?,?,?)", (at_id, TIPO_EXTRA_SIGTAP, sig, 1, v, 0))
            for e in extras_cfg:   # laudo ainda não conferido: a R18 propõe glosar até o auditor marcar
                conn.execute("INSERT INTO item_extra (atendimento_id, tipo, sigtap, qtd, valor_cobrado, tem_justificativa)"
                             " VALUES (?,?,?,?,?,?)", (at_id, e["tipo"] or "exame", e["sigtap"], 1, e["valor"], 0))
            cobrados_linha = de_item[0] if de_item else inferir_cobrados(valor_pacote, declarado, pac, data_ref)
            for sig, q in cobrados_linha.items():
                it = pac.item(sig)
                docs = docs_cobrados_padrao(pac, sig, q, declarado)
                conn.execute("INSERT INTO item_cobrado (atendimento_id, sigtap, qtd_cobrada, valor_cobrado, documentos)"
                             " VALUES (?,?,?,?,?)", (at_id, sig, q, round(q * it.valor(data_ref), 2), json.dumps(docs)))
            # 2ª data da consulta pós (São Mateus, "24/08;14/09/2026"): já vai para a 2ª consulta pós do checklist, sem
            # marcar como recebida; o auditor confirma (revisão v6, N.3)
            pos2 = l.get("data_consulta_pos_2_planilha")
            sem_cirurgia = cobrados_linha.get(pac.sigtap_principal, 0) <= 0 and any(cobrados_linha.values())
            for d in p.documentos_do_pacote(pac.id):
                data_doc = pos2.isoformat() if d.id == "consulta_pos_2" and isinstance(pos2, date) else None
                # Otorrino: AIH, boletim e alta não se aplicam ao devolvido à regulação (só a consulta cobrada)
                status = "nao_se_aplica" if d.so_com_cirurgia and sem_cirurgia else d.padrao
                conn.execute("INSERT INTO verificacao_documento (atendimento_id, documento_id, status, data_documento)"
                             " VALUES (?,?,?,?)", (at_id, d.id, status, data_doc))
    registrar(conn, por, "importou_competencia", competencia_id=comp_id,
              detalhe=f"{leitura_cab.rotulo} · {len(linhas)} pacientes · {arquivo}")
    return comp_id
