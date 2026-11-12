"""Login e permissões: quem entra, o que cada papel pode e o registro de quem fez cada coisa."""
import sqlite3
from pathlib import Path

import pytest

from nucleo import acesso, banco, servico
from nucleo.acesso import AcessoNegado
from nucleo.importar import gravar, ler_planilha
from nucleo.parametros import carregar
from nucleo.regras import DECISAO_PROPOSTA

P = carregar()
EXEMPLO = Path(__file__).resolve().parent.parent / "exemplos" / "entrada_exemplo_08-2026.xlsx"


@pytest.fixture
def conn():
    c = banco.conectar(":memory:")
    banco.sincronizar_parametros(c, P)
    acesso.adicionar(c, "chefe@gmail.com", "admin", "Chefe")
    acesso.adicionar(c, "auditor@gmail.com", "auditor", "Auditor")
    return c


@pytest.fixture
def comp(conn):
    leitura = ler_planilha(str(EXEMPLO))
    return gravar(conn, leitura.cabecalho, leitura.linhas, P, "x.xlsx", leitura.total_declarado,
                  por="Auditor@Gmail.com ")


# ------------------------------------------------------------------ quem entra

def test_so_entra_email_cadastrado_ativo_e_confirmado(conn):
    assert acesso.autorizar(conn, "auditor@gmail.com", True)["papel"] == "auditor"
    assert acesso.autorizar(conn, "  AUDITOR@gmail.com ", True) is not None      # maiúsculas e espaços não atrapalham
    assert acesso.autorizar(conn, "estranho@gmail.com", True) is None            # fora da lista
    assert acesso.autorizar(conn, "auditor@gmail.com", False) is None            # e-mail não confirmado pelo Google
    assert acesso.autorizar(conn, None, True) is None
    acesso.alterar(conn, "auditor@gmail.com", ativo=False)
    assert acesso.autorizar(conn, "auditor@gmail.com", True) is None             # desativado


def test_adicionar_valida_email_papel_e_repeticao(conn):
    with pytest.raises(ValueError, match="e-mail válido"):
        acesso.adicionar(conn, "sem-arroba", "auditor")
    with pytest.raises(ValueError, match="Papel"):
        acesso.adicionar(conn, "novo@gmail.com", "chefe")
    with pytest.raises(ValueError, match="já está cadastrado"):
        acesso.adicionar(conn, "AUDITOR@gmail.com", "auditor")


def test_papel_invalido_barrado_pelo_banco(conn):
    with pytest.raises(sqlite3.IntegrityError):
        with conn:
            conn.execute("UPDATE usuario SET papel='dono' WHERE email='auditor@gmail.com'")


# ------------------------------------------------------------------ admins

def test_admin_da_configuracao_sempre_volta_a_ser_admin_ativo(conn):
    acesso.adicionar(conn, "dono@gmail.com", "auditor")
    acesso.alterar(conn, "dono@gmail.com", ativo=False)
    acesso.garantir_admins(conn, ["Dono@Gmail.com", "invalido"])
    u = acesso.usuario(conn, "dono@gmail.com")
    assert (u["papel"], u["ativo"]) == ("admin", 1)
    assert acesso.usuario(conn, "invalido") is None


def test_admin_da_configuracao_nao_muda_pela_tela(conn):
    with pytest.raises(ValueError, match="configuração"):
        acesso.alterar(conn, "chefe@gmail.com", papel="auditor", protegidos={"chefe@gmail.com"})


def test_nunca_fica_sem_admin_ativo(conn):
    with pytest.raises(ValueError, match="ao menos um administrador"):
        acesso.alterar(conn, "chefe@gmail.com", ativo=False)
    with pytest.raises(ValueError, match="ao menos um administrador"):
        acesso.alterar(conn, "chefe@gmail.com", papel="auditor")
    acesso.alterar(conn, "auditor@gmail.com", papel="admin")          # com outro admin, pode
    acesso.alterar(conn, "chefe@gmail.com", ativo=False)
    assert acesso.usuario(conn, "chefe@gmail.com")["ativo"] == 0


# ------------------------------------------------------------------ permissões

def test_permissoes_por_papel():
    assert acesso.pode("admin", "excluir_competencia")
    assert not acesso.pode("auditor", "excluir_competencia")
    assert not acesso.pode("auditor", "gerenciar_usuarios")
    assert acesso.pode("auditor", "reabrir_competencia")      # ação não restrita: os dois papéis
    assert acesso.pode("admin", "reabrir_competencia")
    assert not acesso.pode(None, "reabrir_competencia")


def test_auditor_nao_exclui_competencia_nem_chamando_a_funcao(conn, comp):
    with pytest.raises(AcessoNegado):
        servico.excluir_competencia(conn, comp, por="auditor@gmail.com")
    with pytest.raises(AcessoNegado):
        servico.excluir_competencia(conn, comp, por="estranho@gmail.com")
    assert servico.competencia(conn, comp) is not None
    servico.excluir_competencia(conn, comp, por="chefe@gmail.com")
    assert servico.competencia(conn, comp) is None
    reg = acesso.registros(conn, acao="excluiu_competencia")
    assert reg[0]["por"] == "chefe@gmail.com" and "08/2026" in reg[0]["detalhe"]


# ------------------------------------------------------------------ autor de cada ação

def test_registra_quem_importou_decidiu_fechou_e_reabriu(conn, comp):
    assert servico.competencia(conn, comp)["importada_por"] == "auditor@gmail.com"
    servico.validar_competencia(conn, comp, P)
    ap = next(a for at in servico.atendimentos(conn, comp) for a in servico.apontamentos(conn, at["id"])
              if a["efeito"] != "bloqueio")
    servico.decidir(conn, ap["atendimento_id"], ap, DECISAO_PROPOSTA[ap["efeito"]], por="auditor@gmail.com")
    assert servico.decisoes(conn, ap["atendimento_id"])[ap["chave"]]["decidido_por"] == "auditor@gmail.com"

    with conn:   # para fechar, a competência não precisa estar completa neste teste
        conn.execute("UPDATE competencia SET status='em_analise' WHERE id=?", (comp,))
    servico.fechar_competencia(conn, comp, por="chefe@gmail.com")
    servico.reabrir_competencia(conn, comp, "laudo reenviado", por="auditor@gmail.com")
    eventos = servico.eventos_competencia(conn, comp)
    assert [(e["tipo"], e["por"]) for e in eventos] == [("fechamento", "chefe@gmail.com"),
                                                        ("reabertura", "auditor@gmail.com")]
    acoes = [r["acao"] for r in acesso.registros(conn)]
    assert acoes[:3] == ["reabriu_competencia", "fechou_competencia", "importou_competencia"]


def test_entrada_grava_ultimo_acesso_nome_e_registro(conn):
    acesso.adicionar(conn, "semnome@gmail.com", "auditor")
    acesso.marcar_entrada(conn, "semnome@gmail.com", "Fulana de Tal")
    u = acesso.usuario(conn, "semnome@gmail.com")
    assert u["nome"] == "Fulana de Tal" and u["ultimo_acesso"]
    acesso.marcar_entrada(conn, "semnome@gmail.com", "Outro Nome")           # não sobrescreve nome já preenchido
    assert acesso.usuario(conn, "semnome@gmail.com")["nome"] == "Fulana de Tal"
    assert acesso.registros(conn, por="semnome@gmail.com")[0]["acao"] == "entrou"


def test_usuario_do_modo_local_segue_as_mesmas_travas(conn, comp):
    acesso.garantir_usuario_local(conn, "auditor@modo.local", "auditor", "Auditor (modo local)")
    with pytest.raises(AcessoNegado):
        servico.excluir_competencia(conn, comp, por="auditor@modo.local")
    acesso.garantir_usuario_local(conn, "admin@modo.local", "admin", "Admin (modo local)")
    servico.excluir_competencia(conn, comp, por="admin@modo.local")
    assert servico.competencia(conn, comp) is None


# ---- plano geral 1.1: modo sem login só local e só pela variável de ambiente
@pytest.mark.parametrize("variavel,endereco,esperado", [
    ("1", "127.0.0.1", True),
    ("1", "localhost", True),
    ("1", " LocalHost ", True),
    ("1", "::1", True),
    ("1", "0.0.0.0", False),        # servidor aberto para a rede
    ("1", "", False),               # vazio = todas as interfaces no Streamlit
    ("1", None, False),
    ("1", "192.168.0.10", False),
    (None, "127.0.0.1", False),     # sem a variável, nunca
    ("0", "127.0.0.1", False),
    ("true", "127.0.0.1", False),
])
def test_sem_login_so_local_e_pela_variavel(variavel, endereco, esperado):
    assert acesso.sem_login_permitido(variavel, endereco) is esperado


def test_sem_login_nao_le_secrets():
    import inspect
    import ui_comum
    fonte = inspect.getsource(ui_comum.sem_login)
    assert "desenvolvimento" not in fonte and "_segredo" not in fonte


# ---- auditores da configuração ([acesso] auditores): entram sozinhos, sem sobrepor a tela Usuários
def test_auditores_da_configuracao_entram_sem_mudar_quem_ja_existe(conn):
    acesso.adicionar(conn, "chefe@x.gov.br", "admin", por="configuração")
    acesso.adicionar(conn, "desligado@x.gov.br", "auditor", por="chefe@x.gov.br")
    acesso.alterar(conn, "desligado@x.gov.br", ativo=False, por="chefe@x.gov.br")
    acesso.garantir_auditores(conn, ["Diretoria.Auditoria@Asor.adm.br", "chefe@x.gov.br", "desligado@x.gov.br", "lixo"])
    novo = acesso.usuario(conn, "diretoria.auditoria@asor.adm.br")
    assert (novo["papel"], novo["ativo"]) == ("auditor", 1)
    assert acesso.autorizar(conn, "diretoria.auditoria@asor.adm.br", True)
    assert acesso.usuario(conn, "chefe@x.gov.br")["papel"] == "admin"          # admin não vira auditor
    assert not acesso.usuario(conn, "desligado@x.gov.br")["ativo"]             # desativado pela tela continua
    assert acesso.usuario(conn, "lixo") is None
