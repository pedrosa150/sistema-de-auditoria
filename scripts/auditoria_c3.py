"""Consulta SOMENTE LEITURA (plano 1.2, C3).

Lista pacientes em que a glosa "Valor acima do contrato" (R08, diferença) foi
glosada junto com "Quantidade acima da prevista" (R07) ou "OCI cobrada na
vasectomia" (R09) — a glosa em dobro corrigida no C3. Serve para revisar
competências fechadas, que não são revalidadas.

Uso:  python scripts/auditoria_c3.py [caminho/do/banco.db]
"""
import sqlite3
import sys
from pathlib import Path

caminho = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "dados" / "fiscalizacao.db"
conn = sqlite3.connect(f"file:{caminho.as_posix()}?mode=ro", uri=True)   # nunca grava
SQL = """
SELECT c.rotulo, c.status, a.ordem, a.nome,
       r08.valor_final AS glosa_r08,
       (SELECT group_concat(d.regra || ' ' || printf('%.2f', d.valor_final), ', ') FROM decisao d
         WHERE d.atendimento_id = a.id AND d.regra IN ('R07', 'R09') AND d.decisao = 'glosar' AND d.orfa = 0) AS outras
FROM atendimento a
JOIN competencia c ON c.id = a.competencia_id
JOIN decisao r08 ON r08.atendimento_id = a.id AND r08.chave_apontamento LIKE 'R08||diferenca'
                AND r08.decisao = 'glosar' AND r08.orfa = 0
WHERE EXISTS (SELECT 1 FROM decisao d WHERE d.atendimento_id = a.id AND d.regra IN ('R07', 'R09')
              AND d.decisao = 'glosar' AND d.orfa = 0)
ORDER BY c.ano, c.mes, a.ordem
"""
linhas = conn.execute(SQL).fetchall()
if not linhas:
    print("Nenhum paciente com glosa em dobro (R08 + R07/R09).")
for rot, status, ordem, nome, r08, outras in linhas:
    print(f"{rot} ({status}) · {ordem}. {nome} · R08 R$ {r08:.2f} + {outras}")
