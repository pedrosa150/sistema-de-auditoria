"""Passa os bancos da organização antiga para a nova (revisão v3, item 1.1).

Antiga (hoje):                         Nova:
  <pasta>\\fiscalizacao.db               <destino>\\acesso.db                        usuários, login e registro
     (HUEB + usuários + registro)        <destino>\\contratos\\055041-2025\\fiscalizacao.db   HUEB
  <pasta>\\fiscalizacao_055052-2025.db   <destino>\\contratos\\055052-2025\\fiscalizacao.db   HC Ceilândia

O que faz, nesta ordem, parando no primeiro problema:
1. acha os bancos de cada contrato (o do HUEB e os "fiscalizacao_<contrato>.db" ao lado dele);
2. SEM --gravar: só mostra o que faria. Nada é criado.
3. com --gravar: recusa se o sistema estiver aberto ou se o destino já existir (nunca sobrescreve);
   copia cada banco pela API de backup do SQLite, confere a integridade e o conteúdo de cada tabela
   (contagem e impressão digital das linhas), grava meta.contrato_id em cada um;
   cria o acesso.db com os usuários de todos os bancos (sem duplicar) e o registro de ações de todos,
   com o contrato, a competência e o paciente no começo do detalhe.
4. NÃO apaga nada: lista os arquivos antigos que podem ser apagados depois do aceite do Pedro.

Depois, aponte o sistema para a pasta nova (uma vez, no PowerShell) e abra um terminal novo:
    setx FISCALIZACAO_DADOS "<destino>"

Uso:  python scripts/organizar_bancos.py <banco antigo do HUEB> <pasta de destino> [--gravar] [--copia-dev]
      --copia-dev: só para a cópia de desenvolvimento (fiscalizacao-dados\\dev): aceita o sistema aberto.
"""
from __future__ import annotations

import hashlib
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import acesso as acesso_mod  # noqa: E402
from nucleo import banco  # noqa: E402
from nucleo.parametros import CONTRATO_PADRAO, contratos_disponiveis  # noqa: E402
from scripts.mover_banco import em_uso  # noqa: E402

ACOES_GERAIS = {"entrou", "acesso_negado", "adicionou_usuario", "alterou_usuario"}   # não são de um contrato


def bancos_antigos(hueb: Path) -> dict[str, Path]:
    """Contrato -> arquivo, na organização antiga."""
    out = {CONTRATO_PADRAO: hueb}
    for cid in contratos_disponiveis():
        outro = hueb.parent / f"{hueb.stem}_{cid}{hueb.suffix or '.db'}"
        if cid != CONTRATO_PADRAO and outro.exists():
            out[cid] = outro
    return out


def _so_leitura(caminho: Path) -> sqlite3.Connection:
    c = sqlite3.connect(f"file:{caminho.as_posix()}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    return c


def impressao(caminho: Path, sem: tuple[str, ...] = ("meta",)) -> dict[str, tuple[int, str]]:
    """Tabela -> (linhas, impressão digital do conteúdo). 'meta' fica de fora: a cópia ganha o contrato_id."""
    c = _so_leitura(caminho)
    try:
        out = {}
        for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                              " ORDER BY name"):
            if t in sem:
                continue
            h = hashlib.sha256()
            n = 0
            for r in c.execute(f'SELECT * FROM "{t}" ORDER BY rowid'):
                h.update(repr(tuple(r)).encode("utf-8"))
                n += 1
            out[t] = (n, h.hexdigest())
        return out
    finally:
        c.close()


def _copiar(origem: Path, destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{origem.as_posix()}?mode=ro", uri=True)   # a origem só é lida
    dst = sqlite3.connect(destino)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    c = sqlite3.connect(destino)
    try:
        ok = c.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        c.close()
    if ok != "ok":
        raise SystemExit(f"Cópia com problema de integridade ({destino}): {ok}")


def organizar(hueb: Path, destino: Path, gravar: bool = False, copia_dev: bool = False) -> dict:
    """copia_dev: cópia para desenvolvimento (revisão v3, 0.1) com o sistema aberto. A API de backup copia um
    retrato consistente; só não serve para a mudança definitiva, porque o que for gravado depois fica de fora."""
    hueb, destino = Path(hueb), Path(destino)
    if not hueb.exists():
        raise SystemExit(f"Banco não encontrado: {hueb}")
    antigos = bancos_antigos(hueb)
    plano = {cid: destino / "contratos" / cid / banco.NOME_BANCO for cid in antigos}
    acesso_db = destino / banco.NOME_ACESSO
    rel = {"contratos": {cid: {"origem": str(o), "destino": str(plano[cid]),
                               "tabelas": {t: n for t, (n, _) in impressao(o).items()}}
                         for cid, o in antigos.items()},
           "acesso": str(acesso_db), "conferido": False,
           "pode_apagar": [str(p) for o in antigos.values()
                           for p in (o, o.with_name(o.name + "-wal"), o.with_name(o.name + "-shm")) if p.exists()]}
    if not gravar:
        return rel

    existentes = [p for p in [*plano.values(), acesso_db] if p.exists()]
    if existentes:
        raise FileExistsError("Já existe no destino (não sobrescrevo): " + ", ".join(map(str, existentes)))
    abertos = [] if copia_dev else [o for o in antigos.values() if em_uso(o)]
    if abertos:
        raise SystemExit("Banco aberto (sistema rodando?): " + ", ".join(map(str, abertos)) + ". Feche e rode de novo.")

    for cid, origem in antigos.items():
        _copiar(origem, plano[cid])
        if impressao(origem) != impressao(plano[cid]):
            raise SystemExit(f"Conteúdo diferente depois da cópia do contrato {cid}. Pare e confira.")
        c = banco.conectar(plano[cid])
        with c:
            c.execute("INSERT OR REPLACE INTO meta (chave, valor) VALUES ('contrato_id', ?)", (cid,))
        c.close()

    ac = banco.conectar(acesso_db)
    usuarios = registros = 0
    for cid in sorted(antigos, key=lambda x: x != CONTRATO_PADRAO):   # o HUEB primeiro: era o banco dos usuários
        origem = _so_leitura(antigos[cid])
        try:
            with ac:
                for u in origem.execute("SELECT * FROM usuario"):
                    cur = ac.execute("INSERT OR IGNORE INTO usuario (email, nome, papel, ativo, criado_em, criado_por,"
                                     " ultimo_acesso) VALUES (?,?,?,?,?,?,?)",
                                     (u["email"], u["nome"], u["papel"], u["ativo"], u["criado_em"],
                                      u["criado_por"], u["ultimo_acesso"]))
                    usuarios += cur.rowcount
                for r in origem.execute("SELECT * FROM registro ORDER BY em, id"):
                    detalhe, comp_id, at_id = r["detalhe"], r["competencia_id"], r["atendimento_id"]
                    if r["acao"] not in ACOES_GERAIS or comp_id or at_id:
                        ident = acesso_mod._identificacao(origem, cid, comp_id, at_id)
                        detalhe = " · ".join(p for p in (ident, detalhe) if p) or None
                        comp_id = at_id = None
                    ac.execute("INSERT INTO registro (em, por, acao, competencia_id, atendimento_id, detalhe)"
                               " VALUES (?,?,?,?,?,?)", (r["em"], r["por"], r["acao"], comp_id, at_id, detalhe))
                    registros += 1
        finally:
            origem.close()
    ac.close()
    rel.update(conferido=True, usuarios=usuarios, registros=registros)
    return rel


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        raise SystemExit(__doc__)
    gravar = "--gravar" in sys.argv
    r = organizar(Path(args[0]), Path(args[1]), gravar=gravar, copia_dev="--copia-dev" in sys.argv)
    for cid, c in r["contratos"].items():
        print(f"{cid}: {c['origem']}\n   -> {c['destino']}  ({sum(c['tabelas'].values())} linhas em "
              f"{len(c['tabelas'])} tabelas)")
    print(f"usuários e registro -> {r['acesso']}")
    if not gravar:
        print("\nSimulação: nada foi gravado. Rode de novo com --gravar para copiar.")
    elif "--copia-dev" in sys.argv:
        print(f"\nCópia de desenvolvimento pronta. Usuários: {r['usuarios']} · registros: {r['registros']}.")
        print("Os bancos de origem continuam em uso, como estavam. Para desenvolver com a cópia, só no terminal"
              f' de desenvolvimento:  $env:FISCALIZACAO_DADOS = "{Path(args[1])}"')
    else:
        print(f"\nCopiado e conferido. Usuários: {r['usuarios']} · registros: {r['registros']}.")
        print("Nada foi apagado. Depois do aceite do Pedro, podem ser apagados:")
        for p in r["pode_apagar"]:
            print(f"   {p}")
        print(f'\nPara usar a pasta nova:  setx FISCALIZACAO_DADOS "{Path(args[1])}"  e abra um terminal novo.')
