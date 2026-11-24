"""Exporta os dados de UM contrato do PostgreSQL do sistema web para um arquivo JSON (revisão v3, 3.4).

Serve de cópia de segurança por contrato (o PostgreSQL guarda todos juntos). Tem dados de saúde: grave o arquivo
FORA do repositório e de pastas sincronizadas (OneDrive), por exemplo em C:\\Users\\osrod\\fiscalizacao-dados\\.

Uso:  python scripts/exportar_contrato_pg.py <número do contrato, ex.: 055052/2025> <arquivo.json>
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.competencias.exportacao import exportar_contrato  # noqa: E402
from app.contratos.modelos import Contrato  # noqa: E402
from app.db import fabrica  # noqa: E402

if len(sys.argv) != 3:
    raise SystemExit(__doc__)
destino = Path(sys.argv[2])
if "onedrive" in str(destino.resolve()).lower():
    raise SystemExit("O destino está dentro do OneDrive (dados de saúde). Escolha uma pasta local.")
s = fabrica()()
try:
    contrato = s.scalar(select(Contrato).where(Contrato.numero == sys.argv[1]))
    if contrato is None:
        raise SystemExit(f"Contrato {sys.argv[1]} não encontrado no PostgreSQL.")
    dados = exportar_contrato(s, contrato.id)
    destino.write_text(json.dumps(dados, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    n = sum(len(c["atendimentos"]) for c in dados["competencias"])
    print(f"{len(dados['competencias'])} competência(s), {n} paciente(s) do contrato {sys.argv[1]} em {destino}")
finally:
    s.close()
