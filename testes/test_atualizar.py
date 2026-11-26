"""Backup antes de atualizar a versão (scripts/backup_antes_de_atualizar.py; plano de 26/11/2026, Parte B)."""
import sqlite3

from nucleo import banco
from scripts import backup_antes_de_atualizar as b


def _bancos(raiz):
    banco.conectar(raiz / "acesso.db").close()
    banco.conectar(raiz / "contratos" / "055041-2025" / "fiscalizacao.db", "055041-2025").close()


def test_backup_de_todos_os_bancos(tmp_path):
    _bancos(tmp_path)
    codigo, msgs = b.fazer_backups(tmp_path, "v2026.11.26")
    assert codigo == 0 and len(msgs) == 2
    assert list((tmp_path / "backups").glob("acesso_*_antes_de_atualizar_v2026.11.26.db"))
    copia = next((tmp_path / "contratos" / "055041-2025" / "backups").glob("*_antes_de_atualizar_v2026.11.26.db"))
    assert sqlite3.connect(copia).execute("SELECT valor FROM meta WHERE chave='contrato_id'").fetchone()[0] == "055041-2025"


def test_sistema_aberto_nada_e_feito(tmp_path):
    _bancos(tmp_path)
    aberto = sqlite3.connect(tmp_path / "acesso.db")
    aberto.execute("SELECT 1")
    try:
        codigo, msgs = b.fazer_backups(tmp_path, "v1")
    finally:
        aberto.close()
    assert codigo == 2 and "aberto" in msgs[0]
    assert not (tmp_path / "backups").exists()


def test_primeiro_uso_sem_bancos(tmp_path):
    assert b.fazer_backups(tmp_path, "v1") == (0, ["Nenhum banco ainda nesta pasta (primeiro uso): nada para copiar."])


def test_pasta_de_dados_ainda_nao_criada(tmp_path, monkeypatch):
    monkeypatch.setenv("FISCALIZACAO_DADOS", str(tmp_path / "nao-existe"))
    assert b.main(["v1"]) == 0


def test_sem_a_variavel_recusa(monkeypatch):
    monkeypatch.delenv("FISCALIZACAO_DADOS", raising=False)
    assert b.main(["v1"]) == 3
