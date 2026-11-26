"""Dependências comuns das rotas: sessão de banco, usuário atual e proteção contra CSRF."""
from __future__ import annotations

from collections.abc import Iterator

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.config import ENDERECOS_LOCAIS
from app.contas import acesso
from app.contas.modelos import Usuario

CABECALHO_CSRF = "X-Fiscalizacao"   # o front manda em toda escrita; formulário de outro site não consegue


def db(request: Request) -> Iterator[Session]:
    s = request.app.state.fabrica()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def usuario_atual(request: Request, s: Session = Depends(db)) -> Usuario:
    """Relê o usuário do banco a cada requisição: desativado perde o acesso na hora (regra 4)."""
    cfg = request.app.state.config
    if cfg.sem_login:
        # Revisão v6, 0.6: a variável FISCALIZACAO_HOST não garante onde o uvicorn escuta (--host 0.0.0.0).
        # No modo sem login (admin automático), só atende quem acessa deste computador.
        cliente = (request.client.host if request.client else "") or ""
        if cliente not in ENDERECOS_LOCAIS and not cliente.startswith("127."):
            raise HTTPException(403, "Modo local sem login: acesso só deste computador.")
        papel = request.session.get("papel_local", "admin")
        return acesso.garantir_usuario_local(s, papel)
    email = request.session.get("email")
    u = acesso.usuario(s, email) if email else None
    if not u or not u.ativo:
        request.session.clear()
        raise HTTPException(401, "Entre com a sua conta para continuar.")
    return u


def exigir_escrita(request: Request) -> None:
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.headers.get(CABECALHO_CSRF) != "1":
        raise HTTPException(403, "Requisição recusada (proteção contra CSRF).")


def permissao(acao: str):
    def verificar(u: Usuario = Depends(usuario_atual)) -> Usuario:
        try:
            acesso.exigir(u, acao)
        except acesso.AcessoNegado as e:
            raise HTTPException(403, str(e)) from e
        return u
    return verificar
