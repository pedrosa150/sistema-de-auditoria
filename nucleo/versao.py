"""Versão do sistema em uso (plano de atualização, 26/11/2026).

As versões liberadas para o auditor são tags do git (v2026.11.26). A tela mostra qual está rodando, para o Pedro saber
em que versão o auditor achou alguma coisa. Sem git (pasta copiada à mão), "versão desconhecida".
"""
from __future__ import annotations

import subprocess
from functools import lru_cache
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DESCONHECIDA = "versão desconhecida"


@lru_cache(maxsize=1)
def versao() -> str:
    """'v2026.11.26' na tag exata; 'v2026.11.26+3 (a1b2c3d)' com commits depois dela; o commit sem nenhuma tag.
    Arquivos alterados e não commitados acrescentam ' com alterações locais'."""
    try:
        bruto = subprocess.run(["git", "describe", "--tags", "--always", "--dirty"], cwd=RAIZ, capture_output=True,
                               text=True, timeout=5, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return DESCONHECIDA
    return formatar(bruto) or DESCONHECIDA


def formatar(bruto: str) -> str:
    """Texto do `git describe` em português: 'v2026.11.26-3-ga1b2c3d-dirty' -> 'v2026.11.26+3 (a1b2c3d) com
    alterações locais'."""
    bruto = (bruto or "").strip()
    if not bruto:
        return ""
    sujo = bruto.endswith("-dirty")
    if sujo:
        bruto = bruto[: -len("-dirty")]
    partes = bruto.rsplit("-", 2)
    if len(partes) == 3 and partes[1].isdigit() and partes[2].startswith("g"):
        texto = f"{partes[0]}+{partes[1]} ({partes[2][1:]})"
    else:
        texto = bruto
    return texto + (" com alterações locais" if sujo else "")
