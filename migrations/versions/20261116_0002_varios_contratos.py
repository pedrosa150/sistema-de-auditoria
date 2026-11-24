"""vários contratos: tipos de extra por contrato, lado operado e pasta de parâmetros (revisão v3, 3.2)

- contrato.tipos_extras: os tipos de item extra que o contrato aceita (HUEB: tc, usg, complicacao, uti;
  vascular: exame, complicacao, uti). A trava antiga (CHECK fixo com os tipos do HUEB) sai; no lugar, um
  gatilho confere o tipo contra o contrato da competência.
- contrato.pasta_parametros: a pasta em parametros/contratos/ (o núcleo calcula com ela).
- atendimento.lateralidade: lado operado conforme a descrição cirúrgica (R26/R28). No SQLite do Streamlit fica
  no JSON de correções (esquema congelado); aqui é coluna própria.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-16
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TIPOS_HUEB = '["tc", "usg", "complicacao", "uti"]'
SQL_TIPO = """
CREATE FUNCTION confere_tipo_extra() RETURNS trigger AS $$
DECLARE
    aceitos jsonb;
BEGIN
    SELECT k.tipos_extras INTO aceitos
      FROM atendimento a JOIN competencia c ON c.id = a.competencia_id JOIN contrato k ON k.id = c.contrato_id
     WHERE a.id = NEW.atendimento_id;
    IF aceitos IS NOT NULL AND NOT aceitos ? NEW.tipo THEN
        RAISE EXCEPTION 'Item extra do tipo "%" não é aceito neste contrato (aceitos: %).', NEW.tipo, aceitos
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""


def upgrade() -> None:
    op.add_column("contrato", sa.Column("tipos_extras", postgresql.JSONB(), nullable=False,
                                        server_default=sa.text(f"'{TIPOS_HUEB}'::jsonb")))
    op.add_column("contrato", sa.Column("pasta_parametros", sa.String(40), nullable=True))
    op.execute("UPDATE contrato SET pasta_parametros = replace(numero, '/', '-') WHERE pasta_parametros IS NULL")
    op.add_column("atendimento", sa.Column("lateralidade", sa.String(10), nullable=True))
    op.create_check_constraint("lateralidade", "atendimento",
                               "lateralidade IS NULL OR lateralidade IN ('bilateral', 'direita', 'esquerda', 'nenhuma')")
    op.drop_constraint(op.f("ck_item_extra_tipo"), "item_extra", type_="check")
    op.create_check_constraint("tipo", "item_extra", "tipo ~ '^[a-z_]{1,20}$'")
    op.execute(SQL_TIPO)
    op.execute("CREATE TRIGGER confere_tipo_extra BEFORE INSERT OR UPDATE OF tipo ON item_extra "
               "FOR EACH ROW EXECUTE FUNCTION confere_tipo_extra()")


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS confere_tipo_extra ON item_extra")
    op.execute("DROP FUNCTION IF EXISTS confere_tipo_extra()")
    op.drop_constraint(op.f("ck_item_extra_tipo"), "item_extra", type_="check")
    op.create_check_constraint("tipo", "item_extra", "tipo IN ('tc', 'usg', 'complicacao', 'uti')")
    op.drop_constraint(op.f("ck_atendimento_lateralidade"), "atendimento", type_="check")
    op.drop_column("atendimento", "lateralidade")
    op.drop_column("contrato", "pasta_parametros")
    op.drop_column("contrato", "tipos_extras")
