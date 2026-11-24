"""Retrato de uma competência (plano geral, etapa 2.2, passo 1).

Grava, para cada atendimento, os dados conferidos, apontamentos, decisões, observação final e
o resultado consolidado; e os três arquivos de saída (análise, GACAC, relatório analítico).
O retrato é a base do teste de gabarito (testes/test_gabarito.py).

Nunca grava no banco informado: trabalha sobre uma cópia temporária. Contém dados de saúde:
guarde a pasta de destino FORA do repositório e de pastas sincronizadas (OneDrive).

Uso:  python scripts/retrato_competencia.py <banco.db> <competencia mm/aaaa> <pasta de destino> [--revalidar]
      --revalidar: antes do retrato, refaz os apontamentos da CÓPIA com as regras atuais (como o teste de
      gabarito faz). É assim que se gera uma versão nova do gabarito (revisão v3, 4.4).
"""
from __future__ import annotations

import json
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import banco, relatorio, saida_analise, saida_gacac, servico   # noqa: E402
from nucleo.parametros import carregar   # noqa: E402

TABELAS_POR_ATENDIMENTO = {
    "documentos": "SELECT documento_id, status, data_documento, motivo_irregularidade, observacao"
                  " FROM verificacao_documento WHERE atendimento_id=? ORDER BY documento_id",
    "cobrados": "SELECT sigtap, qtd_cobrada, valor_cobrado FROM item_cobrado WHERE atendimento_id=? ORDER BY sigtap",
    "extras": "SELECT * FROM item_extra WHERE atendimento_id=? ORDER BY id",
    "apontamentos": "SELECT chave, regra, efeito, item_sigtap, qtd, valor_em_risco, mensagem, clausula"
                    " FROM apontamento WHERE atendimento_id=? ORDER BY chave",
    "decisoes": "SELECT * FROM decisao WHERE atendimento_id=? ORDER BY chave_apontamento",
}


def retratar(caminho_db: Path, rotulo: str, destino: Path, revalidar: bool = False) -> Path:
    destino.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        copia = Path(tmp) / "copia.db"
        origem = sqlite3.connect(f"file:{caminho_db.as_posix()}?mode=ro", uri=True)
        alvo = sqlite3.connect(copia)
        origem.backup(alvo)
        origem.close()
        alvo.close()

        conn = banco.conectar(copia)
        p = carregar()
        comp = banco.linha(conn, "SELECT * FROM competencia WHERE rotulo=? ORDER BY id DESC", (rotulo,))
        if not comp:
            raise SystemExit(f"Competência {rotulo} não encontrada em {caminho_db}")
        cid = comp["id"]
        if revalidar:   # só na cópia: o banco informado nunca é gravado
            hist = servico._historico_efetivo(conn)
            for a in servico.atendimentos(conn, cid):
                if a["status"] != "nao_iniciado":
                    servico.validar_atendimento(conn, a["id"], p, hist)
        linhas = servico.analise(conn, cid, p)
        t = servico.totais(linhas, conn, cid)
        imr = servico.calcular_imr(conn, cid, p, linhas)
        blocos = saida_gacac.montar(linhas, p, servico.data_ref(comp))

        atendimentos = []
        for l in linhas:
            at_id = l.at["id"]
            item = {"atendimento": {k: v for k, v in l.at.items()}}
            for chave, sql in TABELAS_POR_ATENDIMENTO.items():
                item[chave] = banco.linhas(conn, sql, (at_id,))
            r = l.resultado
            item["resultado"] = {
                "total_cobrado": r.total_cobrado, "glosa": r.glosa,
                "aprovado": r.aprovado, "glosa_total": r.glosa_total, "glosa_qtd": r.glosa_qtd,
                "realizados": l.realizados, "previstos": l.previstos,
                "pendentes": l.pendentes, "bloqueios": l.bloqueios, "orfas": l.orfas,
            }
            item["observacao"] = l.observacao
            atendimentos.append(item)

        retrato = {
            "competencia": comp,
            "versao_regras_no_banco": (banco.linha(conn, "SELECT valor FROM meta WHERE chave='versao_regras'") or {}).get("valor"),
            "totais": {"n": t.n, "cobrado": t.cobrado, "glosado": t.glosado,
                       "aprovado": t.aprovado, "pendentes": t.pendentes, "bloqueios": t.bloqueios, "orfas": t.orfas},
            "imr": {"percentual": imr.percentual, "desconto": imr.desconto, "a_pagar": imr.a_pagar,
                    "indicadores": [{"id": i.id, "numerador": i.numerador, "denominador": i.denominador,
                                     "resultado": i.resultado, "conforme": i.conforme, "desconto": i.desconto,
                                     "memoria": i.memoria} for i in imr.indicadores]},
            "gacac": [{"pacote": b.pacote_id, "linhas": [
                {"sigtap": x.sigtap, "qtd_apresentada": x.qtd_apresentada, "valor_apresentado": x.valor_apresentado,
                 "qtd_glosada": x.qtd_glosada, "valor_glosado": x.valor_glosado, "qtd_aprovada": x.qtd_aprovada,
                 "valor_aprovado": x.valor_aprovado} for x in b.linhas]} for b in blocos],
            "atendimentos": atendimentos,
        }
        base = rotulo.replace("/", "-")
        (destino / f"retrato_{base}.json").write_text(
            json.dumps(retrato, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        (destino / f"saida1_analise_{base}.xlsx").write_bytes(saida_analise.exportar(linhas, comp, imr, p, conn))
        (destino / f"saida2_gacac_{base}.xlsx").write_bytes(saida_gacac.exportar(blocos, f"Competência {rotulo}"))
        rel = relatorio.gerar_html(relatorio.montar(conn, cid, p, rascunho=bool(t.pendentes or t.bloqueios)))
        (destino / f"relatorio_analitico_{base}.html").write_text(rel, encoding="utf-8")
        conn.close()
        # Banco de entrada do gabarito: o teste revalida esta cópia com as regras atuais.
        shutil.copy2(copia, destino / f"banco_{base}.db")
    return destino


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 3:
        raise SystemExit(__doc__)
    pasta = retratar(Path(args[0]), args[1], Path(args[2]), revalidar="--revalidar" in sys.argv)
    print(f"Retrato gravado em {pasta}")
