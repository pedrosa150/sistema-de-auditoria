"""Consulta SOMENTE LEITURA (plano geral, item 1.8).

Lista glosas R12 (2ª consulta pós antes do AP) e R14 (consulta pré depois da cirurgia) decididas em
competências FECHADAS, indicando se a consulta glosada estava entre as consultas cobradas. Desde a
correção 1.2 essas regras só glosam consulta cobrada; competências fechadas não são revalidadas, então
cada caso marcado "NÃO COBRADA" precisa ser revisto pelo auditor.

Uso:  python scripts/auditoria_r12_r14.py [--contrato 055041-2025] [caminho/do/banco.db] [--todas]
      --todas  inclui competências abertas e em análise (que já são revalidadas pelo sistema)
      Sem caminho: o banco do contrato na organização em uso (banco.caminho_contrato; revisão v4, 2.1).
"""
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import banco, servico   # noqa: E402
from nucleo.parametros import CONTRATO_PADRAO, carregar   # noqa: E402

DOC_DA_REGRA = {"R12": "consulta_pos_2", "R14": "anamnese_pre"}

argv = sys.argv[1:]
contrato = CONTRATO_PADRAO
if "--contrato" in argv:
    i = argv.index("--contrato")
    contrato = argv[i + 1]
    del argv[i:i + 2]
args = [a for a in argv if not a.startswith("--")]
todas = "--todas" in argv
caminho = Path(args[0]) if args else banco.caminho_contrato(contrato)
print(f"Banco (só leitura): {caminho}")
conn = sqlite3.connect(f"file:{caminho.as_posix()}?mode=ro", uri=True)   # nunca grava
conn.row_factory = sqlite3.Row
p = carregar(contrato)
SIG_CONSULTA = p.pacotes[min(p.pacotes)].item_consulta

filtro = "" if todas else "AND c.status = 'fechada'"
linhas = conn.execute(f"""
SELECT c.rotulo, c.status, a.id AS at_id, a.ordem, a.nome, d.regra, d.valor_final, d.justificativa
FROM decisao d
JOIN atendimento a ON a.id = d.atendimento_id
JOIN competencia c ON c.id = a.competencia_id
WHERE d.regra IN ('R12', 'R14') AND d.decisao = 'glosar' AND d.orfa = 0 {filtro}
ORDER BY c.ano, c.mes, a.ordem
""").fetchall()

if not linhas:
    print("Nenhuma glosa R12/R14 decidida" + ("." if todas else " em competência fechada."))
revisar = 0
for r in linhas:
    caso = servico.carregar_caso(conn, r["at_id"], p)
    cobrada = DOC_DA_REGRA[r["regra"]] in caso.docs_cobrados.get(SIG_CONSULTA, [])
    revisar += not cobrada
    print(f"{r['rotulo']} ({r['status']}) · {r['ordem']}. {r['nome']} · {r['regra']} R$ {r['valor_final']:.2f} · "
          f"{'cobrada' if cobrada else 'NÃO COBRADA: revisar'}")
if linhas:
    print(f"\n{revisar} de {len(linhas)} glosa(s) sobre consulta não cobrada.")
