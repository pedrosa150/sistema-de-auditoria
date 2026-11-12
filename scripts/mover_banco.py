"""Tira o banco de uma pasta sincronizada (OneDrive) para uma pasta local (plano geral, item 1.11).

Passos, nesta ordem, parando no primeiro problema:
1. recusa se o banco estiver aberto (feche o sistema antes);
2. copia o banco com a API de backup do SQLite e confere integridade e contagem de cada tabela;
3. copia as cópias soltas (*.db em dados/ e dados/backups/) e confere o conteúdo byte a byte;
4. só com --apagar-origem, e depois de tudo conferido, apaga os originais (banco, -wal, -shm e as cópias).

Depois aponte o sistema para o banco novo (uma vez, no PowerShell):
    setx FISCALIZACAO_DB "<destino>\\fiscalizacao.db"
e abra um terminal novo antes de rodar o Streamlit.

Uso:  python scripts/mover_banco.py <pasta dados de origem> <pasta de destino> [--apagar-origem]
"""
from __future__ import annotations

import filecmp
import os
import shutil
import sqlite3
import sys
from pathlib import Path


def em_uso(arquivo: Path) -> bool:
    """No Windows, o SQLite abre o arquivo sem permitir renomear: se renomear falha, alguém o tem aberto."""
    if not arquivo.exists():
        return False
    temp = arquivo.with_name(arquivo.name + ".verificando")
    try:
        os.rename(arquivo, temp)
    except OSError:
        return True
    os.rename(temp, arquivo)
    return False


def contagens(caminho: Path) -> dict[str, int]:
    c = sqlite3.connect(f"file:{caminho.as_posix()}?mode=ro", uri=True)
    try:
        tabs = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        return {t: c.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in tabs}
    finally:
        c.close()


def copiar_banco(banco: Path, novo: Path) -> None:
    """Copia pela API de backup do SQLite (inclui o que estiver no -wal) e confere."""
    src = sqlite3.connect(banco)
    dst = sqlite3.connect(novo)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    c = sqlite3.connect(novo)
    ok = c.execute("PRAGMA integrity_check").fetchone()[0]
    c.close()
    if ok != "ok":
        raise SystemExit(f"Cópia com problema de integridade: {ok}")
    antes, depois = contagens(banco), contagens(novo)
    if antes != depois or conteudo(banco) != conteudo(novo):
        raise SystemExit(f"Conteúdo diferente após a cópia:\n  origem {antes}\n  destino {depois}")
    print(f"Banco copiado e conferido: {novo} ({sum(depois.values())} linhas em {len(depois)} tabelas)")


def conteudo(caminho: Path) -> str:
    """Impressão digital do conteúdo inteiro do banco (todas as tabelas e linhas, via dump SQL)."""
    import hashlib
    c = sqlite3.connect(f"file:{caminho.as_posix()}?mode=ro", uri=True)
    try:
        h = hashlib.sha256()
        for linha in c.iterdump():
            h.update(linha.encode("utf-8"))
        return h.hexdigest()
    finally:
        c.close()


def mover(origem: Path, destino: Path, apagar: bool) -> None:
    banco = origem / "fiscalizacao.db"
    if not banco.exists():
        raise SystemExit(f"Banco não encontrado: {banco}")
    if destino.resolve() == origem.resolve():
        raise SystemExit("Origem e destino são a mesma pasta.")
    if "onedrive" in str(destino.resolve()).lower():
        raise SystemExit("O destino está dentro do OneDrive. Escolha uma pasta local.")
    if em_uso(banco):
        raise SystemExit("O banco está aberto (sistema rodando?). Feche o Streamlit e rode de novo.")
    novo = destino / "fiscalizacao.db"
    destino.mkdir(parents=True, exist_ok=True)
    if novo.exists():
        # Segunda rodada (com --apagar-origem): aceita a cópia já feita só se ela conferir com a origem.
        if not apagar or conteudo(banco) != conteudo(novo):
            raise SystemExit(f"Já existe {novo} e ela não confere com a origem (ou faltou --apagar-origem). "
                             "Não sobrescrevo: confira à mão.")
        print(f"Cópia já existente confere com a origem: {novo}")
    else:
        copiar_banco(banco, novo)

    # 2. cópias soltas e backups
    soltas = [p for p in origem.glob("*.db") if p.name != "fiscalizacao.db"]
    soltas += list((origem / "backups").glob("*.db")) if (origem / "backups").exists() else []
    for p in soltas:
        alvo = destino / "backups" / p.name
        alvo.parent.mkdir(parents=True, exist_ok=True)
        if alvo.exists() and not filecmp.cmp(p, alvo, shallow=False):
            raise SystemExit(f"Já existe {alvo} com conteúdo diferente. Pare e confira.")
        shutil.copy2(p, alvo)
        if not filecmp.cmp(p, alvo, shallow=False):
            raise SystemExit(f"Cópia diferente do original: {p}")
        print(f"Cópia conferida: {alvo}")

    if not apagar:
        print("\nNada foi apagado. Confira o destino e rode de novo com --apagar-origem para remover os originais.")
        return
    if em_uso(banco):
        raise SystemExit("O banco foi aberto durante a cópia. Nada apagado.")
    for p in [banco, banco.with_name("fiscalizacao.db-wal"), banco.with_name("fiscalizacao.db-shm"), *soltas]:
        if p.exists():
            p.unlink()
            print(f"Apagado: {p}")
    if (origem / "backups").exists() and not any((origem / "backups").iterdir()):
        try:
            (origem / "backups").rmdir()
        except OSError:   # o OneDrive às vezes trava a pasta recém-esvaziada; vazia, não importa
            print(f"Pasta vazia mantida (em uso pelo sistema): {origem / 'backups'}")
    print(f'\nPronto. Agora rode:  setx FISCALIZACAO_DB "{novo}"  e abra um terminal novo.')


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        raise SystemExit(__doc__)
    mover(Path(args[0]), Path(args[1]), "--apagar-origem" in sys.argv)
