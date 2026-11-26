"""Configuração do sistema web, lida só de variáveis de ambiente (nada de segredo em arquivo do repositório).

FISCALIZACAO_PG_URL        URL do PostgreSQL (postgresql+psycopg://...). Sem ela, usa o PostgreSQL local de
                           desenvolvimento (pgserver) em FISCALIZACAO_PG_DIR.
FISCALIZACAO_SESSAO        segredo que assina o cookie de sessão (obrigatório fora do modo local).
GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET   login Google (OIDC).
FISCALIZACAO_ADMINS        e-mails separados por vírgula: sempre administradores ativos.
FISCALIZACAO_SEM_LOGIN=1   modo local sem login; só vale com FISCALIZACAO_HOST em 127.0.0.1/localhost.
FISCALIZACAO_HOST          endereço em que a API escuta (padrão 127.0.0.1).
FISCALIZACAO_COOKIE_SEGURO cookie de sessão só por HTTPS: ligado por padrão (fora do modo local); 0 desliga.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ENDERECOS_LOCAIS = {"127.0.0.1", "localhost", "::1"}
TAMANHO_MINIMO_SEGREDO = 32
PG_DIR_PADRAO = Path.home() / "fiscalizacao-dados" / "pg-dev"


def sem_login_permitido(variavel: str | None, endereco: str | None) -> bool:
    """Mesma regra do sistema atual (plano geral 1.1): variável = "1" E servidor preso a este computador."""
    return variavel == "1" and (endereco or "").strip().lower() in ENDERECOS_LOCAIS


@dataclass(frozen=True)
class Config:
    pg_url: str | None
    pg_dir: Path
    segredo_sessao: str
    google_client_id: str | None
    google_client_secret: str | None
    admins: tuple[str, ...]
    host: str
    sem_login: bool
    cookie_seguro: bool
    origens_front: tuple[str, ...] = field(default=("http://localhost:5173", "http://127.0.0.1:5173"))

    @property
    def google_configurado(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)


def carregar() -> Config:
    host = os.environ.get("FISCALIZACAO_HOST", "127.0.0.1")
    sem_login = sem_login_permitido(os.environ.get("FISCALIZACAO_SEM_LOGIN"), host)
    segredo = os.environ.get("FISCALIZACAO_SESSAO", "")
    if not segredo:
        if not sem_login:
            raise RuntimeError("Defina FISCALIZACAO_SESSAO (texto aleatório longo) para assinar o cookie de sessão.")
        segredo = "segredo-de-desenvolvimento-local"   # só no modo local, preso a 127.0.0.1
    elif not sem_login and len(segredo) < TAMANHO_MINIMO_SEGREDO:
        # revisão v4, 0.1: segredo curto é fácil de adivinhar e de forjar sessão. O valor nunca é mostrado.
        raise RuntimeError(f"FISCALIZACAO_SESSAO curto demais (mínimo {TAMANHO_MINIMO_SEGREDO} caracteres). Gere um "
                           "com: python -c \"import secrets; print(secrets.token_hex(32))\"")
    return Config(
        pg_url=os.environ.get("FISCALIZACAO_PG_URL") or None,
        pg_dir=Path(os.environ.get("FISCALIZACAO_PG_DIR") or PG_DIR_PADRAO),
        segredo_sessao=segredo,
        google_client_id=os.environ.get("GOOGLE_CLIENT_ID") or None,
        google_client_secret=os.environ.get("GOOGLE_CLIENT_SECRET") or None,
        admins=tuple(e.strip().lower() for e in os.environ.get("FISCALIZACAO_ADMINS", "").split(",") if e.strip()),
        host=host,
        sem_login=sem_login,
        # Revisão v6, 0.6: explícito. Atrás de um proxy o host é local e o cookie sairia sem HTTPS em produção.
        # Padrão: ligado, exceto no modo local sem login; FISCALIZACAO_COOKIE_SEGURO=0 desliga (só desenvolvimento).
        cookie_seguro=os.environ.get("FISCALIZACAO_COOKIE_SEGURO", "0" if sem_login else "1") != "0",
    )
