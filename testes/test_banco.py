"""Migrações de esquema (B1): banco novo e banco antigo chegam ao mesmo esquema."""
import shutil
import sqlite3

from nucleo import banco


def colunas(conn, tabela):
    return {r[1] for r in conn.execute(f"PRAGMA table_info({tabela})")}


def test_banco_novo_ja_nasce_na_versao_atual():
    conn = banco.conectar(":memory:")
    assert conn.execute("PRAGMA user_version").fetchone()[0] == banco.VERSAO_ATUAL
    assert {"valor_proposto", "qtd_proposta", "desatualizada"} <= colunas(conn, "decisao")
    assert "validada_em" in colunas(conn, "competencia")


def test_banco_antigo_recebe_as_colunas_novas_e_mantem_os_dados(tmp_path):
    caminho = tmp_path / "antigo.db"
    antigo = sqlite3.connect(caminho)          # banco do jeito que era antes das migrações
    antigo.executescript(banco.ESQUEMA)
    antigo.execute("INSERT INTO competencia (mes, ano, rotulo, status, criado_em) VALUES (8, 2026, '08/2026', 'aberta', 'x')")
    antigo.commit(); antigo.close()
    conn = banco.conectar(caminho)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == banco.VERSAO_ATUAL
    assert "desatualizada" in colunas(conn, "decisao")
    assert conn.execute("SELECT rotulo FROM competencia").fetchone()[0] == "08/2026"
    conn.close()
    assert banco.migrar(banco.conectar(caminho)) == []   # segunda abertura não reaplica nada


def test_variavel_de_ambiente_define_o_banco(monkeypatch, tmp_path):
    monkeypatch.setenv(banco.VARIAVEL_BANCO, str(tmp_path / "outro.db"))
    assert banco.caminho_padrao() == tmp_path / "outro.db"
    conn = banco.conectar()
    assert banco.caminho_do_banco(conn).name == "outro.db"
    conn.close()


def test_backup_copia_com_o_banco_aberto(tmp_path):
    conn = banco.conectar(tmp_path / "f.db")
    conn.execute("INSERT INTO competencia (mes, ano, rotulo, status, criado_em) VALUES (8, 2026, '08/2026', 'aberta', 'x')")
    conn.commit()
    destino = banco.backup(conn, sufixo="_teste")
    assert sqlite3.connect(destino).execute("SELECT rotulo FROM competencia").fetchone()[0] == "08/2026"
    assert banco.backup(banco.conectar(":memory:")) is None
