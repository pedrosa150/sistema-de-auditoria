"""Dias úteis: segunda a sexta, menos os feriados de parametros/feriados.yaml (nacionais, do DF e pontos
facultativos em que a repartição não funciona). Usado pelos prazos contados em dias úteis (contrato 058167/2026:
cirurgia até 15 dias úteis após o risco cirúrgico e 1ª consulta pós até 15 dias úteis após a cirurgia)."""
from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache

from . import parametros as _parametros


def pascoa(ano: int) -> date:
    """Domingo de Páscoa (algoritmo de Meeus/Jones/Butcher, calendário gregoriano)."""
    a, b, c = ano % 19, ano // 100, ano % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    mes = (h + l_ - 7 * m + 114) // 31
    dia = (h + l_ - 7 * m + 114) % 31 + 1
    return date(ano, mes, dia)


def _versao_arquivo() -> tuple:
    """Muda quando o feriados.yaml muda (caminho, data de gravação e tamanho): o cache relê o arquivo, como a
    assinatura dos parâmetros (revisão v4, 1.2)."""
    arq = _parametros.ARQUIVO_FERIADOS
    try:
        st = arq.stat()
        return (str(arq), st.st_mtime_ns, st.st_size)
    except OSError:
        return (str(arq), None, None)


@lru_cache(maxsize=8)
def _config(versao: tuple) -> dict:
    return _parametros._feriados_raw()


def feriados(ano: int) -> frozenset[date]:
    return _feriados_do_ano(ano, _versao_arquivo())


@lru_cache(maxsize=128)
def _feriados_do_ano(ano: int, versao: tuple) -> frozenset[date]:
    cfg = _config(versao)
    out = set()
    for dm in (cfg.get("fixos") or {}):
        mes, dia = (int(x) for x in str(dm).split("-"))
        out.add(date(ano, mes, dia))
    p = pascoa(ano)
    for desloc in (cfg.get("moveis") or {}).values():
        out.add(p + timedelta(days=int(desloc)))
    for txt in (cfg.get("avulsos") or {}):
        d = date.fromisoformat(str(txt))
        if d.year == ano:
            out.add(d)
    return frozenset(out)


def dia_util(d: date) -> bool:
    return d.weekday() < 5 and d not in feriados(d.year)


def dias_uteis(inicio: date | None, fim: date | None) -> int | None:
    """Dias úteis depois de `inicio` até `fim`, inclusive (o dia do início não conta, como nos prazos).
    Fim antes do início: negativo, com a mesma contagem ao contrário."""
    if inicio is None or fim is None:
        return None
    if fim < inicio:
        return -dias_uteis(fim, inicio)
    n, d = 0, inicio
    while d < fim:
        d += timedelta(days=1)
        if dia_util(d):
            n += 1
    return n
