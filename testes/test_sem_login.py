"""Uso sem login na máquina de cada um (plano de 26/11/2026, Parte A) e versão em uso (Parte B)."""
from nucleo import acesso, banco
from nucleo.versao import DESCONHECIDA, formatar, versao


def test_nome_do_usuario_local_vira_email_do_modo_local():
    assert acesso.usuario_local_do_nome("Maria Souza") == {"email": "maria.souza@modo.local", "nome": "Maria Souza"}
    assert acesso.usuario_local_do_nome("  João   da  Conceição ")["email"] == "joao.da.conceicao@modo.local"
    assert acesso.usuario_local_do_nome("  João   da  Conceição ")["nome"] == "João da Conceição"


def test_sem_nome_nao_ha_usuario_nomeado():
    for vazio in (None, "", "   ", "!!!"):
        assert acesso.usuario_local_do_nome(vazio) is None


def test_email_do_modo_local_nunca_e_de_conta_google():
    # nenhum provedor real tem o domínio .local: com login (servidor), ninguém entra com este usuário
    assert acesso.usuario_local_do_nome("Maria").get("email").endswith("@modo.local")


def test_modo_sem_login_so_no_proprio_computador():
    assert acesso.sem_login_permitido("1", "127.0.0.1")
    assert not acesso.sem_login_permitido("1", "0.0.0.0")
    assert not acesso.sem_login_permitido("1", None)          # Streamlit sem endereço = todas as interfaces
    assert not acesso.sem_login_permitido(None, "127.0.0.1")


def test_autor_das_acoes_e_o_auditor_da_maquina():
    conn = banco.conectar(":memory:")
    u = acesso.usuario_local_do_nome("Maria Souza")
    acesso.garantir_usuario_local(conn, u["email"], "admin", u["nome"])
    acesso.registrar(conn, u["email"], "salvou_conferencia", detalhe="teste")
    r = acesso.registros(conn)[0]
    assert (r["por"], r["nome"], r["acao"]) == ("maria.souza@modo.local", "Maria Souza", "salvou_conferencia")
    acesso.exigir(conn, u["email"], "excluir_competencia")   # admin da própria máquina: pode tudo


def test_texto_da_versao():
    assert formatar("v2026.11.26") == "v2026.11.26"
    assert formatar("v2026.11.26-3-ga1b2c3d") == "v2026.11.26+3 (a1b2c3d)"
    assert formatar("v2026.11.26-dirty") == "v2026.11.26 com alterações locais"
    assert formatar("a1b2c3d") == "a1b2c3d"
    assert formatar("") == ""


def test_versao_nunca_quebra():
    assert isinstance(versao(), str) and versao()
    assert versao() != "" and (versao() == DESCONHECIDA or len(versao()) >= 7)


def test_copia_dev_e_identificada_como_dados_reais():
    from pathlib import Path
    raiz = banco.PASTA_DADOS_REAL
    assert banco.copia_de_desenvolvimento(raiz / "dev" / "acesso.db")
    assert not banco.copia_de_desenvolvimento(raiz / "dados" / "acesso.db")
    assert banco.dados_reais(raiz / "dados" / "acesso.db")
    assert not banco.copia_de_desenvolvimento(Path("C:/qualquer/outra/acesso.db"))
