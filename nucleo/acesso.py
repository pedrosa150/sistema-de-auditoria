"""Acesso: quem pode entrar, o que cada papel pode fazer e o registro de ações.

Sem Streamlit (como o resto do núcleo). A tela de login fica em ui_comum.py; aqui só as regras:
- só entra e-mail cadastrado, ativo e confirmado pelo provedor (Google);
- papéis: admin (tudo, inclusive excluir competência e gerenciar usuários) e auditor (o fluxo de trabalho);
- os admins definidos na configuração do servidor são sempre admin (ninguém fica trancado para fora);
- nunca fica sem nenhum admin ativo.
"""
from __future__ import annotations

import re
from pathlib import Path

from . import banco as _banco
from .banco import PAPEIS, agora, linha, linhas

ROTULO_PAPEL = {"admin": "Administrador", "auditor": "Auditor"}

# Ações restritas -> papéis que podem. Ação fora desta lista: qualquer usuário ativo pode.
RESTRITAS: dict[str, set[str]] = {
    "excluir_competencia": {"admin"},
    "gerenciar_usuarios": {"admin"},
    "ver_registro": {"admin"},
}

# Nomes das ações gravadas no registro (o que aparece na tela de Usuários)
ACOES = {
    "entrou": "Entrou no sistema",
    "acesso_negado": "Acesso negado",
    "importou_competencia": "Importou competência",
    "excluiu_competencia": "Excluiu competência",
    "fechou_competencia": "Fechou competência",
    "reabriu_competencia": "Reabriu competência",
    "salvou_conferencia": "Salvou conferência",
    "concluiu_conferencia": "Concluiu conferência",
    "decidiu_em_lote": "Decidiu em lote",
    "desfez_decisao": "Desfez decisão",
    "abriu_recurso": "Abriu recurso de glosa",
    "importou_recurso": "Importou planilha do recurso",
    "salvou_recurso": "Salvou paciente do recurso",
    "decidiu_recurso": "Decidiu no recurso",
    "fechou_recurso": "Fechou recurso de glosa",
    "reabriu_recurso": "Reabriu recurso de glosa",
    "excluiu_recurso": "Excluiu recurso de glosa",
    "adicionou_usuario": "Adicionou usuário",
    "alterou_usuario": "Alterou usuário",
}

# Modo local sem login (plano geral 1.1): só com a variável de ambiente E o servidor preso a este computador.
# Copiar a pasta para um servidor (ou abrir o endereço para a rede) desliga o modo sozinho.
ENDERECOS_LOCAIS = {"127.0.0.1", "localhost", "::1"}


def sem_login_permitido(variavel: str | None, endereco_servidor: str | None) -> bool:
    """True só se FISCALIZACAO_SEM_LOGIN == "1" e o Streamlit escuta apenas em endereço local.
    Endereço vazio/None significa "todas as interfaces" no Streamlit, então não vale."""
    return variavel == "1" and (endereco_servidor or "").strip().lower() in ENDERECOS_LOCAIS


VARIAVEL_USUARIO = "FISCALIZACAO_USUARIO"   # nome de quem usa esta máquina no modo sem login (ex.: "Maria Souza")
DOMINIO_LOCAL = "modo.local"                # nenhuma conta Google tem este domínio: com login, ninguém entra com ele


def usuario_local_do_nome(nome: str | None) -> dict | None:
    """Usuário do modo sem login com o nome de quem usa a máquina (variável FISCALIZACAO_USUARIO).
    "Maria Souza" -> {"email": "maria.souza@modo.local", "nome": "Maria Souza"}. É o autor gravado nas decisões,
    conferências e no registro, já que sem login o sistema não sabe quem está usando. Nome vazio: None."""
    import unicodedata
    nome = " ".join((nome or "").split())
    if not nome:
        return None
    base = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()
    parte = ".".join(re.findall(r"[a-z0-9]+", base))
    if not parte:
        return None
    return {"email": f"{parte}@{DOMINIO_LOCAL}", "nome": nome}


_EMAIL =re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AcessoNegado(PermissionError):
    """O usuário não tem permissão para a ação."""


def normalizar_email(email: str | None) -> str:
    return (email or "").strip().lower()


def email_valido(email: str | None) -> bool:
    return bool(_EMAIL.match(normalizar_email(email)))


def iniciais(nome: str | None) -> str:
    """Até duas iniciais para o avatar, só de palavras com letras ("Admin (modo local)" -> "AL")."""
    palavras = re.findall(r"[^\W\d_]+", nome or "")
    if not palavras:
        return "?"
    return (palavras[0][0] + (palavras[-1][0] if len(palavras) > 1 else "")).upper()


def pode(papel: str | None, acao: str) -> bool:
    if papel not in PAPEIS:
        return False
    return papel in RESTRITAS.get(acao, set(PAPEIS))


# ------------------------------------------------------------------ usuários

def usuario(conn, email: str | None) -> dict | None:
    return linha(conn, "SELECT * FROM usuario WHERE email=?", (normalizar_email(email),))


def listar(conn) -> list[dict]:
    return linhas(conn, "SELECT * FROM usuario ORDER BY ativo DESC, papel, COALESCE(nome, email)")


def _admins_ativos(conn) -> set[str]:
    return {r["email"] for r in linhas(conn, "SELECT email FROM usuario WHERE papel='admin' AND ativo=1")}


def adicionar(conn, email: str, papel: str, nome: str | None = None, por: str | None = None) -> dict:
    email = normalizar_email(email)
    if not email_valido(email):
        raise ValueError("Informe um e-mail válido (ex.: nome@gmail.com).")
    if papel not in PAPEIS:
        raise ValueError(f"Papel inválido: {papel}.")
    if usuario(conn, email):
        raise ValueError(f"{email} já está cadastrado. Para mudar o papel ou reativar, use a lista abaixo.")
    with conn:
        conn.execute("INSERT INTO usuario (email, nome, papel, ativo, criado_em, criado_por) VALUES (?,?,?,1,?,?)",
                     (email, (nome or "").strip() or None, papel, agora(), normalizar_email(por) or None))
    registrar(conn, por, "adicionou_usuario", detalhe=f"{email} como {ROTULO_PAPEL[papel].lower()}")
    return usuario(conn, email)


def alterar(conn, email: str, *, papel: str | None = None, ativo: bool | None = None,
            por: str | None = None, protegidos: set[str] | frozenset[str] = frozenset()) -> dict:
    """Muda papel e/ou situação. 'protegidos' são os admins da configuração: não mudam pela tela."""
    email = normalizar_email(email)
    atual = usuario(conn, email)
    if not atual:
        raise ValueError(f"{email} não está cadastrado.")
    novo_papel = atual["papel"] if papel is None else papel
    novo_ativo = bool(atual["ativo"]) if ativo is None else bool(ativo)
    if novo_papel not in PAPEIS:
        raise ValueError(f"Papel inválido: {novo_papel}.")
    if email in {normalizar_email(e) for e in protegidos} and (novo_papel != "admin" or not novo_ativo):
        raise ValueError(f"{email} é administrador definido na configuração do servidor; não muda pela tela.")
    deixa_de_ser_admin = atual["papel"] == "admin" and atual["ativo"] and (novo_papel != "admin" or not novo_ativo)
    if deixa_de_ser_admin and not (_admins_ativos(conn) - {email}):
        raise ValueError("É preciso manter ao menos um administrador ativo.")
    with conn:
        conn.execute("UPDATE usuario SET papel=?, ativo=? WHERE email=?", (novo_papel, int(novo_ativo), email))
    mudancas = []
    if novo_papel != atual["papel"]:
        mudancas.append(f"papel {ROTULO_PAPEL[atual['papel']].lower()} → {ROTULO_PAPEL[novo_papel].lower()}")
    if novo_ativo != bool(atual["ativo"]):
        mudancas.append("reativado" if novo_ativo else "desativado")
    if mudancas:
        registrar(conn, por, "alterou_usuario", detalhe=f"{email}: {', '.join(mudancas)}")
    return usuario(conn, email)


def garantir_admins(conn, emails) -> None:
    """Os e-mails da configuração do servidor ficam sempre como admin ativo."""
    for e in {normalizar_email(x) for x in emails or []}:
        if not email_valido(e):
            continue
        with conn:
            conn.execute("INSERT INTO usuario (email, papel, ativo, criado_em, criado_por) VALUES (?, 'admin', 1, ?, ?)"
                         " ON CONFLICT(email) DO UPDATE SET papel='admin', ativo=1", (e, agora(), "configuração"))


def garantir_auditores(conn, emails) -> None:
    """E-mails da configuração ([acesso] auditores no secrets.toml) entram como auditor ativo se ainda não
    existirem. Quem já está cadastrado não muda: papel e situação continuam sendo definidos pela tela Usuários.
    Serve para hospedagens em que o banco é recriado a cada reinício (Streamlit Community Cloud)."""
    for e in {normalizar_email(x) for x in emails or []}:
        if not email_valido(e):
            continue
        with conn:
            conn.execute("INSERT INTO usuario (email, papel, ativo, criado_em, criado_por) VALUES (?, 'auditor', 1, ?, ?)"
                         " ON CONFLICT(email) DO NOTHING", (e, agora(), "configuração"))


def garantir_usuario_local(conn, email: str, papel: str, nome: str) -> dict:
    """Usuário de desenvolvimento (modo sem login): existe no banco para as travas funcionarem igual ao real.
    Usa o domínio .local, que nenhuma conta Google tem: no servidor, com login, ninguém entra com ele."""
    with conn:
        conn.execute("INSERT INTO usuario (email, nome, papel, ativo, criado_em, criado_por) VALUES (?,?,?,1,?,?)"
                     " ON CONFLICT(email) DO UPDATE SET papel=excluded.papel, ativo=1",
                     (normalizar_email(email), nome, papel, agora(), "modo local"))
    return usuario(conn, email)


def autorizar(conn, email: str | None, verificado: bool) -> dict | None:
    """Usuário ativo dono do e-mail, ou None. E-mail não confirmado pelo provedor nunca entra."""
    if not verificado or not email_valido(email):
        return None
    u = usuario(conn, email)
    return u if u and u["ativo"] else None


def marcar_entrada(conn, email: str, nome: str | None = None) -> None:
    """Grava o último acesso, completa o nome (se vazio) e registra a entrada."""
    email = normalizar_email(email)
    with conn:
        conn.execute("UPDATE usuario SET ultimo_acesso=?, nome=COALESCE(NULLIF(nome, ''), ?) WHERE email=?",
                     (agora(), (nome or "").strip() or None, email))
    registrar(conn, email, "entrou")


# ------------------------------------------------------------------ banco de acesso (revisão v3, 1.1)
# Usuários e registro ficam num banco só (acesso.db), fora dos contratos. As funções daqui aceitam a conexão
# de um contrato: conferem a permissão e gravam o registro no banco de acesso. Conexão em memória (testes de
# unidade) ou o próprio banco de acesso: usa a conexão recebida, como antes.

def _conexao_de_acesso(conn, conn_acesso=None):
    """(conexão com o banco de acesso, contrato da conexão recebida, se a conexão foi aberta aqui).
    conn_acesso (revisão v4, 1.5): a conexão de acesso que a tela já tem (ui_comum.conexao_acesso); evita abrir o
    acesso.db de novo a cada ação. Sem ela, abre uma conexão (leve, banco.conectar) e fecha no fim."""
    atual = _banco.caminho_do_banco(conn)
    if atual is None:
        return conn, None, False
    if conn_acesso is not None and conn_acesso is not conn:
        if _banco._mesmo_arquivo(atual, _banco.caminho_do_banco(conn_acesso) or Path()):
            return conn, None, False
        return conn_acesso, _banco.contrato_gravado(conn) or _banco.contrato_do_caminho(atual), False
    alvo = _banco.caminho_acesso()
    if _banco._mesmo_arquivo(atual, alvo):
        return conn, None, False
    contrato = _banco.contrato_gravado(conn) or _banco.contrato_do_caminho(atual)
    return _banco.conectar(alvo), contrato, True


def exigir(conn, email: str | None, acao: str, conn_acesso=None) -> None:
    """Levanta AcessoNegado se o usuário (ativo) não puder fazer a ação. A lista de pessoas é a do banco de acesso."""
    ac, _, propria = _conexao_de_acesso(conn, conn_acesso)
    try:
        u = usuario(ac, email)
    finally:
        if propria:
            ac.close()
    if not u or not u["ativo"] or not pode(u["papel"], acao):
        raise AcessoNegado("Você não tem permissão para esta ação.")


# ------------------------------------------------------------------ registro

def _identificacao(conn, contrato: str | None, competencia_id: int | None, atendimento_id: int | None) -> str:
    """'055052-2025 · 09/2026 · paciente nº 3 (A.B.C.)': o esquema está congelado, então o contrato, a competência
    e o paciente vão no texto do detalhe (os ids não valem no banco de acesso)."""
    partes = [contrato] if contrato else []
    if atendimento_id and competencia_id is None:
        r = linha(conn, "SELECT competencia_id FROM atendimento WHERE id=?", (atendimento_id,))
        competencia_id = r["competencia_id"] if r else None
    if competencia_id:
        r = linha(conn, "SELECT rotulo FROM competencia WHERE id=?", (competencia_id,))
        if r:
            partes.append(r["rotulo"])
    if atendimento_id:
        r = linha(conn, "SELECT ordem, nome FROM atendimento WHERE id=?", (atendimento_id,))
        if r:
            partes.append(f"paciente nº {r['ordem']} ({iniciais(r['nome'])})")
    return " · ".join(p for p in partes if p)


def registrar(conn, por: str | None, acao: str, competencia_id: int | None = None,
              atendimento_id: int | None = None, detalhe: str | None = None, conn_acesso=None) -> None:
    ac, contrato, propria = _conexao_de_acesso(conn, conn_acesso)
    try:
        if ac is not conn:   # ação num contrato: vai para o banco de acesso, identificada no texto
            ident = _identificacao(conn, contrato, competencia_id, atendimento_id)
            partes = [p for p in f"{ident} · {detalhe or ''}".split(" · ") if p]
            detalhe = " · ".join(p for i, p in enumerate(partes) if i == 0 or p != partes[i - 1]) or None
            competencia_id = atendimento_id = None
        with ac:
            ac.execute("INSERT INTO registro (em, por, acao, competencia_id, atendimento_id, detalhe)"
                       " VALUES (?,?,?,?,?,?)",
                       (agora(), normalizar_email(por) or None, acao, competencia_id, atendimento_id, detalhe))
    finally:
        if propria:
            ac.close()


def registros(conn, limite: int = 500, por: str | None = None, acao: str | None = None,
              contrato: str | None = None, conn_acesso=None) -> list[dict]:
    """Registro de ações (do banco de acesso). contrato: só as ações daquele contrato (pelo início do detalhe)."""
    ac, _, propria = _conexao_de_acesso(conn, conn_acesso)
    cond, args = [], []
    if por:
        cond.append("r.por=?")
        args.append(normalizar_email(por))
    if acao:
        cond.append("r.acao=?")
        args.append(acao)
    if contrato:
        cond.append("r.detalhe LIKE ?")
        args.append(f"{contrato}%")
    where = f"WHERE {' AND '.join(cond)}" if cond else ""
    try:
        return linhas(ac, "SELECT r.*, u.nome FROM registro r LEFT JOIN usuario u ON u.email=r.por"
                          f" {where} ORDER BY r.em DESC, r.id DESC LIMIT ?", (*args, int(limite)))
    finally:
        if propria:
            ac.close()
