"""Login (Google OIDC ou modo local), usuário atual, usuários e registro de ações."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.contas import acesso
from app.contas.modelos import Registro, Usuario
from app.dependencias import db, exigir_escrita, permissao, usuario_atual

rotas = APIRouter(prefix="/api", dependencies=[Depends(exigir_escrita)])


class UsuarioSaida(BaseModel):
    email: str
    nome: str | None
    papel: str
    rotulo_papel: str
    ativo: bool
    ultimo_acesso: datetime | None
    protegido: bool = False


def _saida(u: Usuario, protegidos=()) -> UsuarioSaida:
    return UsuarioSaida(email=u.email, nome=u.nome, papel=u.papel, rotulo_papel=acesso.ROTULO_PAPEL[u.papel],
                        ativo=u.ativo, ultimo_acesso=u.ultimo_acesso, protegido=u.email in protegidos)


# ------------------------------------------------------------------ sessão

@rotas.get("/sessao")
def sessao_atual(request: Request, s: Session = Depends(db)):
    """Diz ao front como entrar: modo local, Google configurado ou login indisponível; e quem está logado."""
    cfg = request.app.state.config
    u = None
    try:
        u = usuario_atual(request, s)
    except HTTPException:
        pass
    return {"modo_local": cfg.sem_login, "google": cfg.google_configurado,
            "usuario": _saida(u).model_dump() if u else None,
            "permissoes": {a: acesso.pode(u.papel, a) for a in acesso.RESTRITAS} if u else {}}


@rotas.get("/auth/entrar")
async def entrar(request: Request):
    oauth = request.app.state.oauth
    if oauth is None:
        raise HTTPException(503, "Login com Google não configurado (GOOGLE_CLIENT_ID e GOOGLE_CLIENT_SECRET).")
    return await oauth.google.authorize_redirect(request, str(request.url_for("retorno_google")))


@rotas.get("/auth/retorno", name="retorno_google")
async def retorno(request: Request, s: Session = Depends(db)):
    token = await request.app.state.oauth.google.authorize_access_token(request)
    info = token.get("userinfo") or {}
    email, verificado = acesso.normalizar_email(info.get("email")), bool(info.get("email_verified"))
    acesso.garantir_admins(s, request.app.state.config.admins)
    u = acesso.autorizar(s, email, verificado)
    if not u:
        acesso.registrar(s, email or "sem-email", "acesso_negado",
                         detalhe="e-mail não confirmado" if not verificado else "não cadastrado ou inativo")
        request.session.clear()
        return RedirectResponse("/?acesso=negado", status_code=303)
    acesso.marcar_entrada(s, u, info.get("name"))
    request.session.clear()
    request.session["email"] = u.email
    return RedirectResponse("/", status_code=303)


class PapelLocal(BaseModel):
    papel: str


@rotas.post("/auth/local")
def ver_como(dados: PapelLocal, request: Request):
    """Modo local: troca o papel ("ver como"). Só existe com FISCALIZACAO_SEM_LOGIN=1 em 127.0.0.1."""
    if not request.app.state.config.sem_login:
        raise HTTPException(404)
    if dados.papel not in acesso.USUARIOS_LOCAIS:
        raise HTTPException(422, "Papel inválido.")
    request.session["papel_local"] = dados.papel
    return {"ok": True}


@rotas.post("/auth/sair")
def sair(request: Request, s: Session = Depends(db)):
    email = request.session.get("email")
    if email:
        acesso.registrar(s, email, "saiu")
    request.session.clear()
    return {"ok": True}


# ------------------------------------------------------------------ usuários (admin)

class NovoUsuario(BaseModel):
    email: str
    papel: str
    nome: str | None = None


class AlteracaoUsuario(BaseModel):
    papel: str | None = None
    ativo: bool | None = None


@rotas.get("/usuarios")
def listar_usuarios(request: Request, s: Session = Depends(db), u=Depends(permissao("gerenciar_usuarios"))):
    prot = request.app.state.config.admins
    us = s.scalars(select(Usuario).where(~Usuario.email.like("%@modo.local"))
                   .order_by(Usuario.ativo.desc(), Usuario.papel, Usuario.email))
    return [_saida(x, prot) for x in us]


@rotas.post("/usuarios", status_code=201)
def adicionar_usuario(dados: NovoUsuario, s: Session = Depends(db), u=Depends(permissao("gerenciar_usuarios"))):
    try:
        return _saida(acesso.adicionar(s, dados.email, dados.papel, dados.nome, por=u.email))
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@rotas.patch("/usuarios/{email}")
def alterar_usuario(email: str, dados: AlteracaoUsuario, request: Request, s: Session = Depends(db),
                    u=Depends(permissao("gerenciar_usuarios"))):
    try:
        return _saida(acesso.alterar(s, email, por=u.email, papel=dados.papel, ativo=dados.ativo,
                                     protegidos=request.app.state.config.admins))
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@rotas.get("/registro")
def registro(limite: int = 200, s: Session = Depends(db), u=Depends(permissao("ver_registro"))):
    rs = s.scalars(select(Registro).order_by(Registro.id.desc()).limit(min(max(limite, 1), 1000)))
    return [{"em": r.em, "por": r.por, "acao": acesso.ACOES.get(r.acao, r.acao), "detalhe": r.detalhe,
             "competencia_id": r.competencia_id} for r in rs]
