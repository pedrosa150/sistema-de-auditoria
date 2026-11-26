"""Erros na tela sem detalhes internos (revisão v6, 0.3).

O Streamlit mostrava o traceback inteiro (caminhos do servidor, trechos de código e, em erro de dados, nomes de
pacientes) para quem estivesse na tela. Agora:
- erro esperado (banco de outro contrato, competência fechada, sem permissão...) vira uma mensagem própria;
- erro inesperado vira "Erro inesperado (código ...)", e o detalhe vai só para o log local, fora do repositório.
Sem Streamlit: a tela fica em app.py.
"""
from __future__ import annotations

import traceback
from datetime import datetime
from pathlib import Path

from . import banco
from .acesso import AcessoNegado


def mensagem_esperada(exc: BaseException) -> str | None:
    """Texto para o usuário quando o erro é uma situação conhecida (sem traceback). None = erro inesperado."""
    from .servico import CompetenciaFechada
    if isinstance(exc, (banco.ContratoErrado, banco.OrganizacaoNovaJaExiste)):
        return f"<b>Os bancos de dados não estão onde o sistema espera.</b> {exc}"
    if isinstance(exc, CompetenciaFechada):
        return f"<b>Competência fechada.</b> {exc}"
    if isinstance(exc, AcessoNegado):
        return f"<b>Acesso negado.</b> {exc}"
    return None


def pasta_logs() -> Path:
    """logs\\ ao lado da pasta de dados (fiscalizacao-dados\\logs), nunca dentro do repositório."""
    return banco.raiz_dados().parent / "logs"


def registrar_erro(exc: BaseException, pasta: Path | None = None) -> str:
    """Grava o traceback completo em erros.log e devolve o código que a tela mostra (data e hora do erro).
    Se o log não puder ser gravado, a tela continua sem o detalhe (o código ainda serve para achar a hora)."""
    codigo = datetime.now().strftime("%Y%m%d-%H%M%S")
    try:
        destino = pasta or pasta_logs()
        destino.mkdir(parents=True, exist_ok=True)
        with open(destino / "erros.log", "a", encoding="utf-8") as f:
            f.write(f"===== {codigo} =====\n")
            f.write("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
            f.write("\n")
    except OSError:
        pass
    return codigo
