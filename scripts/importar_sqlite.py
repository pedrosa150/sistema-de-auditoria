"""Importa o banco do sistema atual (SQLite) para o PostgreSQL do sistema web (plano geral 3.3).

O SQLite é aberto só para leitura. Os totais de cada competência são conferidos antes e depois; se algo não
bater, nada é gravado. Valores com mais de 2 casas e marcações de documentos que não existem mais no contrato
são listados para conferência.

Uso:  python scripts/importar_sqlite.py <banco.db> <seu e-mail> [--gravar]
      sem --gravar, só simula (importa numa transação e desfaz), mostrando o relatório
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.competencias.importacao_sqlite import importar   # noqa: E402
from app.db import fabrica   # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
if len(args) != 2:
    raise SystemExit(__doc__)
gravar = "--gravar" in sys.argv
s = fabrica()()
try:
    rel = importar(s, Path(args[0]), args[1].strip().lower())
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
