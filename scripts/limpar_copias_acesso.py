"""Esvazia as cópias antigas de `usuario` e `registro` dentro dos bancos de contrato (revisão v4, 0.4).

Na organização nova, usuários, login e registro de ações ficam só no acesso.db. Os bancos de contrato que vieram da
organização antiga (o do HUEB guardava tudo) ainda têm uma cópia dessas tabelas: e-mails e nomes repetidos, que o
sistema não usa mais (LGPD: minimização). Autorizado pelo Pedro em 24/11/2026.

O que faz, parando no primeiro problema:
1. para cada contratos\\<id>\\fiscalizacao.db da organização em uso (FISCALIZACAO_DADOS), confere que:
   - todo e-mail da tabela usuario do contrato existe no acesso.db;
   - toda linha da tabela registro do contrato existe no acesso.db (mesma data/hora, pessoa e ação; o detalhe foi
     reescrito pelo organizar_bancos.py), contando repetições;
2. SEM --gravar: só mostra o que faria. Nada é alterado.
3. com --gravar: recusa se o sistema estiver aberto; faz backup do banco do contrato (backups\\ dentro da pasta do
   contrato), confere o backup e só então esvazia as duas tabelas. O esquema não muda (congelado na migração 10).

Uso:  python scripts/limpar_copias_acesso.py [--gravar]
"""
from __future__ import annotations

import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import banco  # noqa: E402
from scripts.mover_banco import em_uso  # noqa: E402

TABELAS = ("usuario", "registro")


def _ro(caminho: Path) -> sqlite3.Connection:
    c = sqlite3.connect(f"file:{caminho.as_posix()}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    return c


def _chave(r) -> tuple:
    return (r["em"], (r["por"] or "").strip().lower() or None, r["acao"])


def conferir(contrato_db: Path, acesso_db: Path) -> dict:
    """Quantas linhas há em cada tabela do contrato e o que falta no acesso.db (vazio = pode esvaziar)."""
    c, a = _ro(contrato_db), _ro(acesso_db)
    try:
        emails_acesso = {(r["email"] or "").strip().lower() for r in a.execute("SELECT email FROM usuario")}
        usuarios = [r["email"] for r in c.execute("SELECT email FROM usuario")]
        faltam_usuarios = [e for e in usuarios if (e or "").strip().lower() not in emails_acesso]
        no_acesso = Counter(_chave(r) for r in a.execute("SELECT em, por, acao FROM registro"))
        no_contrato = Counter(_chave(r) for r in c.execute("SELECT em, por, acao FROM registro"))
        faltam_registros = [(k, n - no_acesso[k]) for k, n in no_contrato.items() if no_acesso[k] < n]
        return {"usuario": len(usuarios), "registro": sum(no_contrato.values()),
                "faltam_usuarios": faltam_usuarios, "faltam_registros": faltam_registros}
    finally:
        c.close()
        a.close()


def limpar(raiz: Path, gravar: bool = False) -> dict[str, dict]:
    raiz = Path(raiz)
    acesso_db = raiz / banco.NOME_ACESSO
    if not acesso_db.is_file():
        raise SystemExit(f"acesso.db não encontrado em {raiz}: este script é para a organização nova.")
    bancos = sorted((raiz / "contratos").glob(f"*/{banco.NOME_BANCO}"))
    rel = {}
    for db in bancos:
        r = conferir(db, acesso_db)
        rel[db.parent.name] = r
        if r["faltam_usuarios"] or r["faltam_registros"]:
            raise SystemExit(f"{db.parent.name}: há dados que não estão no acesso.db (nada foi alterado): "
                             f"usuários {r['faltam_usuarios']}, registros {r['faltam_registros'][:5]}")
    if not gravar:
        return rel
    abertos = [db for db in bancos if em_uso(db)]
    if abertos:
        raise SystemExit("Banco aberto (sistema rodando?): " + ", ".join(map(str, abertos)) + ". Feche e rode de novo.")
    for db in bancos:
        if not (rel[db.parent.name]["usuario"] or rel[db.parent.name]["registro"]):
            continue
        conn = sqlite3.connect(db)
        try:
            destino = banco.backup(conn, sufixo="_antes_de_limpar_acesso")
            b = _ro(destino)
            try:
                ok = b.execute("PRAGMA integrity_check").fetchone()[0] == "ok" and all(
                    b.execute(f"SELECT count(*) FROM {t}").fetchone()[0] == rel[db.parent.name][t] for t in TABELAS)
            finally:
                b.close()
            if not ok:
                raise SystemExit(f"Backup de {db} não conferiu ({destino}). Nada foi apagado.")
            with conn:
                for t in TABELAS:
                    conn.execute(f"DELETE FROM {t}")
            rel[db.parent.name]["backup"] = str(destino)
            rel[db.parent.name]["esvaziado"] = True
        finally:
            conn.close()
    return rel


if __name__ == "__main__":
    gravar = "--gravar" in sys.argv
    raiz = banco.raiz_dados()
    print(f"Organização nova em: {raiz}")
    for cid, r in limpar(raiz, gravar=gravar).items():
        situacao = ("esvaziado (backup: " + r["backup"] + ")") if r.get("esvaziado") else \
            ("nada a fazer" if not (r["usuario"] or r["registro"]) else "tudo conferido no acesso.db")
        print(f"  {cid}: usuario {r['usuario']}, registro {r['registro']} — {situacao}")
    if not gravar:
        print("\nSimulação: nada foi alterado. Rode de novo com --gravar (sistema fechado) para esvaziar.")
