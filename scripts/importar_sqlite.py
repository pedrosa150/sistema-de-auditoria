"""Importa o banco de UM contrato do sistema atual (SQLite) para o PostgreSQL do sistema web (plano geral 3.3).

O SQLite é aberto só para leitura. Os totais de cada competência são conferidos antes e depois; se algo não
bater, nada é gravado. Valores com mais de 2 casas e marcações de documentos que não existem mais no contrato
são listados para conferência.

Revisão v3, 1.3:
- --contrato <id> (padrão 055041-2025, o HUEB): o banco tem de dizer o mesmo contrato (meta.contrato_id, que o
  scripts/organizar_bancos.py grava). Banco de outro contrato ou sem a marca: recusa.
- --acesso <acesso.db>: usuários e registro vêm do banco de acesso da organização nova (as ações gerais entram
  uma vez só, mesmo importando vários contratos).
- Competência já importada (mesmo contrato, mês e arquivo) é recusada; --permitir-repetida para importar de propósito.

Uso:  python scripts/importar_sqlite.py <banco.db> <seu e-mail> [--contrato 055052-2025] [--acesso <acesso.db>]
                                         [--permitir-repetida] [--gravar]
      sem --gravar, só simula (importa numa transação e desfaz), mostrando o relatório
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.competencias.importacao_sqlite import importar   # noqa: E402
from app.db import fabrica   # noqa: E402


def _opcao(nome: str) -> str | None:
    if nome in sys.argv:
        i = sys.argv.index(nome)
        if i + 1 >= len(sys.argv):
            raise SystemExit(f"Falta o valor de {nome}.\n\n{__doc__}")
        return sys.argv[i + 1]
    return None


contrato = _opcao("--contrato") or "055041-2025"
acesso = _opcao("--acesso")
valores_de_opcao = {contrato, acesso}
args = [a for a in sys.argv[1:] if not a.startswith("--") and a not in valores_de_opcao]
if len(args) != 2:
    raise SystemExit(__doc__)
gravar = "--gravar" in sys.argv
s = fabrica()()
try:
    rel = importar(s, Path(args[0]), args[1].strip().lower(), contrato_id=contrato,
                   acesso_sqlite=Path(acesso) if acesso else None,
                   permitir_repetida="--permitir-repetida" in sys.argv)
    print(rel.texto())
    if gravar:
        s.commit()
        print("\nGravado no PostgreSQL.")
    else:
        s.rollback()
        print("\nSimulação: nada foi gravado. Rode com --gravar para gravar.")
except Exception:
    s.rollback()
    raise
finally:
    s.close()
