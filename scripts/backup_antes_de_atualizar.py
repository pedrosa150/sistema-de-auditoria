"""Antes de trocar de versão (scripts/atualizar.ps1): confere que o sistema está fechado e faz backup de todos os bancos.

Bancos: o acesso.db e o fiscalizacao.db de cada contrato, na pasta FISCALIZACAO_DADOS. Cada backup fica em backups\\
ao lado do próprio banco (banco.backup, API de backup do SQLite), com o sufixo _antes_de_atualizar_<versão>.

Saída (código): 0 = backups feitos (ou nenhum banco ainda, inclusive pasta ainda não criada); 2 = sistema aberto (nada
feito); 3 = variável FISCALIZACAO_DADOS ausente; 4 = falha num backup (os que já foram feitos ficam).

Uso:  python scripts/backup_antes_de_atualizar.py <versão de destino>
"""
from __future__ import annotations

import os
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import banco  # noqa: E402
from scripts.mover_banco import em_uso  # noqa: E402


def bancos_da_pasta(raiz: Path) -> list[Path]:
    """acesso.db e contratos\\<id>\\fiscalizacao.db que existem na pasta de dados."""
    out = [raiz / banco.NOME_ACESSO] if (raiz / banco.NOME_ACESSO).is_file() else []
    pasta = raiz / "contratos"
    if pasta.is_dir():
        out += sorted(p / banco.NOME_BANCO for p in pasta.iterdir() if (p / banco.NOME_BANCO).is_file())
    return out


def fazer_backups(raiz: Path, versao: str) -> tuple[int, list[str]]:
    """(código, mensagens). Não toca em nada se algum banco estiver aberto."""
    bancos = bancos_da_pasta(raiz)
    abertos = [b for b in bancos if em_uso(b)]
    if abertos:
        return 2, [f"O sistema está aberto (banco em uso: {abertos[0]}). Feche a janela do sistema e tente de novo."]
    sufixo = "_antes_de_atualizar_" + (re.sub(r"[^\w.+-]", "_", versao) or "versao")
    msgs = []
    for b in bancos:
        conn = sqlite3.connect(str(b))
        try:
            destino = banco.backup(conn, sufixo=sufixo)
        except (sqlite3.Error, OSError) as e:
            return 4, msgs + [f"Falha no backup de {b}: {e}"]
        finally:
            conn.close()
        msgs.append(f"Backup: {destino}")
    if not bancos:
        msgs.append("Nenhum banco ainda nesta pasta (primeiro uso): nada para copiar.")
    return 0, msgs


def main(args: list[str]) -> int:
    dados = os.environ.get(banco.VARIAVEL_DADOS)
    if not dados:
        print("Falta a variável FISCALIZACAO_DADOS (pasta dos dados). Veja o INSTALAR.md.")
        return 3
    if not Path(dados).is_dir():   # sistema ainda nunca aberto nesta máquina: a pasta nasce na 1ª abertura
        print(f"A pasta de dados ainda não existe ({dados}): nenhum banco para copiar.")
        return 0
    codigo, msgs = fazer_backups(Path(dados), args[0] if args else "versao")
    print("\n".join(msgs))
    return codigo


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
