"""API do sistema web.

Desenvolvimento:  $env:FISCALIZACAO_SEM_LOGIN="1"; uvicorn app.main:criar --factory --port 8000
O front (web/) em desenvolvimento roda no Vite e encaminha /api para cá; em produção a API serve o front pronto
(web/dist), no mesmo endereço, então não há CORS.
"""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from fastapi import FastAPI
from fastapi.encoders import ENCODERS_BY_TYPE
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app import config as config_mod
from app.db import fabrica

# Dinheiro sai como texto ("1213.11"): JSON com número perderia a exatidão no navegador.
ENCODERS_BY_TYPE[Decimal] = lambda d: format(d, "f")

PASTA_FRONT = Path(__file__).resolve().parent.parent / "web" / "dist"


def criar(cfg: config_mod.Config | None = None, url_banco: str | None = None, com_front: bool = True) -> FastAPI:
    """com_front=False: só a API (testes). Com o front pronto (web/dist), a rota "/{caminho}" do SPA pegaria
    rotas criadas depois pelo teste (revisão v3, 4.2)."""
    cfg = cfg or config_mod.carregar()
    app = FastAPI(title="Fiscalização de contratos", docs_url="/api/docs" if cfg.sem_login else None,
                  redoc_url=None, openapi_url="/api/openapi.json" if cfg.sem_login else None)
    app.state.config = cfg
    app.state.fabrica = fabrica(url_banco)
    app.state.oauth = None
    if cfg.google_configurado:
        from authlib.integrations.starlette_client import OAuth
        oauth = OAuth()
        oauth.register("google", client_id=cfg.google_client_id, client_secret=cfg.google_client_secret,
                       server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
                       client_kwargs={"scope": "openid email profile"})
        app.state.oauth = oauth
    app.add_middleware(SessionMiddleware, secret_key=cfg.segredo_sessao, session_cookie="fiscalizacao",
                       same_site="lax", https_only=cfg.cookie_seguro, max_age=12 * 3600)

    from app.competencias.rotas import rotas as competencias
    from app.contas.rotas import rotas as contas
    app.include_router(contas)
    app.include_router(competencias)

    @app.get("/api/saude")
    def saude():
        return {"ok": True}

    if com_front and PASTA_FRONT.exists():   # front pronto: qualquer caminho que não é /api devolve o index.html
        app.mount("/assets", StaticFiles(directory=PASTA_FRONT / "assets"), name="assets")

        @app.get("/{caminho:path}", include_in_schema=False)
        def front(caminho: str):
            arquivo = (PASTA_FRONT / caminho).resolve()
            dentro = arquivo.is_relative_to(PASTA_FRONT.resolve())   # nada de "../" para fora da pasta
            return FileResponse(arquivo if caminho and dentro and arquivo.is_file() else PASTA_FRONT / "index.html")

    return app
