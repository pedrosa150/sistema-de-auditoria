"""Instalador do auditor (Instalar sistema.cmd). Nunca toca as variáveis do Windows nem a instalação deste computador."""
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
ARQUIVO = RAIZ / "Instalar sistema.cmd"
pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="instalador do Windows")


def _rodar(tmp_path, so_conferir=True, **extra):
    amb = {k: v for k, v in os.environ.items() if not k.upper().startswith(("FISCALIZACAO_", "INSTALADOR_"))}
    amb.update(INSTALADOR_TESTE="1", INSTALADOR_DESTINO=str(tmp_path / "sistema"),
               INSTALADOR_DADOS=str(tmp_path / "dados"), FISCALIZACAO_USUARIO="Auditora Ficticia")
    if so_conferir:
        amb["INSTALADOR_SO_CONFERIR"] = "1"
    amb.update(extra)
    r = subprocess.run(f'cmd /d /c ""{ARQUIVO}""', env=amb, cwd=tmp_path, capture_output=True, timeout=120,
                       stdin=subprocess.DEVNULL)
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


def test_arquivo_crlf_sem_bom_e_sem_token():
    b = ARQUIVO.read_bytes()
    assert b.startswith(b"<# :") and b"\n" not in b.replace(b"\r\n", b"")
    assert not re.search(rb"ghp_|github_pat_|https://[^/\s\"]*@", b)


def test_atalho_nao_pede_email_na_primeira_abertura():
    assert "--server.showEmailPrompt false" in (RAIZ / "Iniciar sistema.cmd").read_text("utf-8")


def test_so_conferir_nao_altera_nada(tmp_path):
    codigo, saida = _rodar(tmp_path)
    assert codigo == 0, saida
    assert "nada será alterado" in saida and list(tmp_path.iterdir()) == []


def test_recusa_pasta_ocupada_sem_apagar(tmp_path):
    (tmp_path / "sistema").mkdir()
    (tmp_path / "sistema" / "meu.txt").write_text("x")
    codigo, saida = _rodar(tmp_path, so_conferir=False)
    assert codigo == 1 and "Nada foi apagado" in saida
    assert (tmp_path / "sistema" / "meu.txt").exists()


@pytest.mark.parametrize("variavel", ["INSTALADOR_DADOS", "INSTALADOR_DESTINO", "FISCALIZACAO_DADOS"])
def test_recusa_pasta_sincronizada(tmp_path, variavel):
    codigo, saida = _rodar(tmp_path, **{variavel: r"C:\Users\x\OneDrive - SES\pasta"})
    assert codigo == 1 and "sincronizada" in saida


def test_recusa_organizacao_antiga(tmp_path):
    codigo, saida = _rodar(tmp_path, FISCALIZACAO_DB=r"C:\x\fiscalizacao.db")
    assert codigo == 1 and "FISCALIZACAO_DB" in saida


def test_recusa_outro_repositorio(tmp_path):
    destino = tmp_path / "sistema"
    subprocess.run(["git", "init", "-q", str(destino)], check=True)
    subprocess.run(["git", "-C", str(destino), "remote", "add", "origin", "https://exemplo.invalid/x.git"], check=True)
    codigo, saida = _rodar(tmp_path)
    assert codigo == 1 and "outro repositório" in saida


def test_git_guarda_o_instalador_em_crlf():
    """O auditor baixa só este arquivo pelo site do GitHub, sem a conversão do clone. Com LF, a janela abre e fecha."""
    r = subprocess.run(["git", "-C", str(RAIZ), "show", f":{ARQUIVO.name}"], capture_output=True, check=True)
    assert r.stdout.startswith(b"<# :") and b"\n" not in r.stdout.replace(b"\r\n", b"")
