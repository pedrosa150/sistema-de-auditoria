"""Regras de acesso (as mesmas do sistema atual, nucleo/acesso.py, agora sobre o PostgreSQL).

1. Só entra e-mail pré-cadastrado, ativo e confirmado pelo provedor (Google).
2. Os admins da configuração (FISCALIZACAO_ADMINS) são sempre admin ativo.
3. Nunca fica sem nenhum admin ativo.
4. Desativar corta o acesso na requisição seguinte (o usuário é relido do banco a cada requisição).
Toda escrita tem autor: `por` é obrigatório.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.contas.modelos import PAPEIS, Registro, Usuario, UsuarioContrato
from app.contratos.modelos import Contrato

ROTULO_PAPEL = {"admin": "Administrador", "auditor": "Auditor"}

# Ações restritas -> papéis que podem. Fora da lista: qualquer usuário ativo.
RESTRITAS: dict[str, set[str]] = {
    "excluir_competencia": {"admin"},
    "gerenciar_usuarios": {"admin"},
    "ver_registro": {"admin"},
    "gerenciar_contratos": {"admin"},
}

ACOES = {
    "entrou": "Entrou no sistema",
    "saiu": "Saiu do sistema",
    "acesso_negado": "Acesso negado",
    "importou_competencia": "Importou competência",
    "importou_sistema_anterior": "Importou o sistema anterior",
    "excluiu_competencia": "Excluiu competência",
    "fechou_competencia": "Fechou competência",
    "reabriu_competencia": "Reabriu competência",
    "salvou_conferencia": "Salvou conferência",
    "concluiu_conferencia": "Concluiu conferência",
    "decidiu_em_lote": "Decidiu em lote",
    "desfez_decisao": "Desfez decisão",
    "adicionou_usuario": "Adicionou usuário",
    "alterou_usuario": "Alterou usuário",
}

USUARIOS_LOCAIS = {   # modo local sem login: um por papel ("ver como")
    "admin": ("admin@modo.local", "Admin (modo local)"),
    "auditor": ("auditor@modo.local", "Auditor (modo local)"),
}

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AcessoNegado(PermissionError):
    pass


def normalizar_email(email: str | None) -> str:
    return (email or "").strip().lower()


def email_valido(email: str | None) -> bool:
    return bool(_EMAIL.match(normalizar_email(email)))


def pode(papel: str | None, acao: str) -> bool:
    return papel in PAPEIS and papel in RESTRITAS.get(acao, set(PAPEIS))


def agora() -> datetime:
    return datetime.now(timezone.utc)


def _exigir_autor(por: str | None) -> str:
    por = normalizar_email(por)
    if not por:
        raise ValueError("Toda escrita precisa de autor.")
    return por


def usuario(s: Session, email: str | None) -> Usuario | None:
    return s.scalar(select(Usuario).where(Usuario.email == normalizar_email(email)))


def registrar(s: Session, por: str, acao: str, *, contrato_id: int | None = None, competencia_id: int | None = None,
              atendimento_id: int | None = None, detalhe: str | None = None) -> None:
    s.add(Registro(por=_exigir_autor(por), acao=acao, contrato_id=contrato_id, competencia_id=competencia_id,
                   atendimento_id=atendimento_id, detalhe=detalhe))


def _admins_ativos(s: Session) -> set[str]:
    return set(s.scalars(select(Usuario.email).where(Usuario.papel == "admin", Usuario.ativo.is_(True))))


def adicionar(s: Session, email: str, papel: str, nome: str | None, por: str) -> Usuario:
    por = _exigir_autor(por)
    email = normalizar_email(email)
    if not email_valido(email):
        raise ValueError("Informe um e-mail válido (ex.: nome@gmail.com).")
    if papel not in PAPEIS:
        raise ValueError(f"Papel inválido: {papel}.")
    if usuario(s, email):
        raise ValueError(f"{email} já está cadastrado. Para mudar o papel ou reativar, altere o cadastro.")
    u = Usuario(email=email, nome=(nome or "").strip() or None, papel=papel, ativo=True, criado_por=por)
    s.add(u)
    registrar(s, por, "adicionou_usuario", detalhe=f"{email} como {ROTULO_PAPEL[papel].lower()}")
    s.flush()
    return u


def alterar(s: Session, email: str, *, por: str, papel: str | None = None, ativo: bool | None = None,
            protegidos: tuple[str, ...] = ()) -> Usuario:
    por = _exigir_autor(por)
    u = usuario(s, email)
    if not u:
        raise ValueError(f"{normalizar_email(email)} não está cadastrado.")
    novo_papel = u.papel if papel is None else papel
    novo_ativo = u.ativo if ativo is None else bool(ativo)
    if novo_papel not in PAPEIS:
        raise ValueError(f"Papel inválido: {novo_papel}.")
    if u.email in {normalizar_email(e) for e in protegidos} and (novo_papel != "admin" or not novo_ativo):
        raise ValueError(f"{u.email} é administrador definido na configuração do servidor; não muda pela tela.")
    if u.papel == "admin" and u.ativo and (novo_papel != "admin" or not novo_ativo) and not (_admins_ativos(s) - {u.email}):
        raise ValueError("É preciso manter ao menos um administrador ativo.")
    mudancas = []
    if novo_papel != u.papel:
        mudancas.append(f"papel {ROTULO_PAPEL[u.papel].lower()} → {ROTULO_PAPEL[novo_papel].lower()}")
    if novo_ativo != u.ativo:
        mudancas.append("reativado" if novo_ativo else "desativado")
    u.papel, u.ativo = novo_papel, novo_ativo
    if mudancas:
        registrar(s, por, "alterou_usuario", detalhe=f"{u.email}: {', '.join(mudancas)}")
    s.flush()
    return u


def garantir_admins(s: Session, emails) -> None:
    """Admins da configuração ficam sempre como admin ativo."""
    for e in {normalizar_email(x) for x in emails or []}:
        if not email_valido(e):
            continue
        u = usuario(s, e)
        if u:
            u.papel, u.ativo = "admin", True
        else:
            s.add(Usuario(email=e, papel="admin", ativo=True, criado_por="configuração"))
    s.flush()


def garantir_usuario_local(s: Session, papel: str) -> Usuario:
    """Usuário do modo local (domínio .local, que nenhuma conta Google tem)."""
    email, nome = USUARIOS_LOCAIS[papel]
    u = usuario(s, email)
    if u:
        u.papel, u.ativo = papel, True
    else:
        u = Usuario(email=email, nome=nome, papel=papel, ativo=True, criado_por="modo local")
        s.add(u)
    s.flush()
    return u


def autorizar(s: Session, email: str | None, verificado: bool) -> Usuario | None:
    """Usuário ativo dono do e-mail, ou None. E-mail não confirmado pelo provedor nunca entra."""
    if not verificado or not email_valido(email):
        return None
    u = usuario(s, email)
    return u if u and u.ativo else None


def marcar_entrada(s: Session, u: Usuario, nome: str | None = None) -> None:
    u.ultimo_acesso = agora()
    if not u.nome and nome:
        u.nome = nome.strip()
    registrar(s, u.email, "entrou")


def exigir(u: Usuario | None, acao: str) -> None:
    if not u or not u.ativo or not pode(u.papel, acao):
        raise AcessoNegado("Você não tem permissão para esta ação.")


def contratos_do_usuario(s: Session, u: Usuario) -> list[Contrato]:
    """Admin vê todos os contratos ativos; auditor, só os liberados para ele."""
    consulta = select(Contrato).where(Contrato.ativo.is_(True)).order_by(Contrato.numero)
    if u.papel != "admin":
        consulta = consulta.join(UsuarioContrato, UsuarioContrato.contrato_id == Contrato.id) \
            .where(UsuarioContrato.usuario_id == u.id)
    return list(s.scalars(consulta))


def exigir_contrato(s: Session, u: Usuario, contrato_id: int) -> None:
    if u.papel == "admin":
        return
    ok = s.scalar(select(func.count()).select_from(UsuarioContrato).where(
        UsuarioContrato.usuario_id == u.id, UsuarioContrato.contrato_id == contrato_id))
    if not ok:
        raise AcessoNegado("Você não tem acesso a este contrato.")
