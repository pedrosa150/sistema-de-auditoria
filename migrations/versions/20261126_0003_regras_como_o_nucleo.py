"""regras e IMR 3 dos contratos já carregados iguais aos do núcleo (revisão v6, 2.1)

Até aqui toda regra era gravada ativa=True e a R13 com o parâmetro antigo vasectomia_consulta_pos_dias. Esta migração
relê parametros/contratos/<pasta_parametros>/ de cada contrato e acerta:
- regra_contrato.ativa = ligada no contrato.yaml (regras.desligadas); R00 e R22 sempre ligadas;
- regra_contrato.parametros da R13 = prazos da consulta pós por pacote (pacotes.yaml, prazo_consulta_pos);
- regra R30 (extra acima do previsto) incluída onde faltar;
- indicador_contrato do IMR 3 com base consultas_pos = imr3_consultas_pos (Ginecologia).
Contrato sem pasta nos parâmetros fica como está. Sem downgrade de dados (o estado anterior estava errado).

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-26
"""
import json
from pathlib import Path

import sqlalchemy as sa
import yaml
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

RAIZ = Path(__file__).resolve().parents[2] / "parametros" / "contratos"
OBRIGATORIAS = {"R00", "R22"}


def _ler(pasta: Path, nome: str) -> dict:
    arq = pasta / nome
    return yaml.safe_load(arq.read_text(encoding="utf-8")) or {} if arq.exists() else {}


def upgrade() -> None:
    conn = op.get_bind()
    contratos = conn.execute(sa.text("SELECT id, pasta_parametros FROM contrato")).fetchall()
    for contrato_id, pasta_nome in contratos:
        pasta = RAIZ / (pasta_nome or "")
        if not pasta_nome or not pasta.is_dir():
            continue
        con, pac = _ler(pasta, "contrato.yaml"), _ler(pasta, "pacotes.yaml")
        desligadas = set((con.get("regras") or {}).get("desligadas") or [])
        conn.execute(sa.text("UPDATE regra_contrato SET ativa = NOT (regra = ANY(:desl)) OR regra = ANY(:obrig)"
                             " WHERE contrato_id = :c"),
                     {"desl": sorted(desligadas), "obrig": sorted(OBRIGATORIAS), "c": contrato_id})
        por_pacote = {}
        for p in pac.get("pacotes") or []:
            cfg = p.get("prazo_consulta_pos")
            if cfg:
                por_pacote[str(p["id"])] = list(cfg) if isinstance(cfg, list) else [cfg]
        params = json.dumps({"prazos_consulta_pos": por_pacote} if por_pacote else {}, default=str)
        conn.execute(sa.text("UPDATE regra_contrato SET parametros = CAST(:p AS jsonb)"
                             " WHERE contrato_id = :c AND regra = 'R13'"), {"p": params, "c": contrato_id})
        conn.execute(sa.text(
            "INSERT INTO regra_contrato (contrato_id, regra, ativa, parametros, inicio)"
            " SELECT :c, 'R30', :ativa, '{}'::jsonb,"
            " (SELECT COALESCE(MIN(inicio), DATE '2025-01-01') FROM regra_contrato WHERE contrato_id = :c)"
            " WHERE NOT EXISTS (SELECT 1 FROM regra_contrato WHERE contrato_id = :c AND regra = 'R30')"),
            {"c": contrato_id, "ativa": "R30" not in desligadas})
        for ind in con.get("imr") or []:
            if ind.get("id") == 3 and ind.get("base") == "consultas_pos":
                conn.execute(sa.text("UPDATE indicador_contrato SET indicador = 'imr3_consultas_pos'"
                                     " WHERE contrato_id = :c AND indicador = 'imr3_itens_executados'"),
                             {"c": contrato_id})


def downgrade() -> None:
    op.execute("DELETE FROM regra_contrato WHERE regra = 'R30'")
    op.execute("UPDATE indicador_contrato SET indicador = 'imr3_itens_executados'"
               " WHERE indicador = 'imr3_consultas_pos'")
