"""Usuário, acesso a contratos e registro de ações."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

PAPEIS = ("admin", "auditor")


class Usuario(Base):
    __tablename__ = "usuario"
    __table_args__ = (
        CheckConstraint(f"papel IN {PAPEIS}", name="papel"),
        CheckConstraint("email = lower(email)", name="email_minusculo"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    nome: Mapped[str | None] = mapped_column(String(200))
    papel: Mapped[str] = mapped_column(String(20))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    criado_por: Mapped[str] = mapped_column(String(254))      # e-mail de quem cadastrou, ou "configuração"
    ultimo_acesso: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    contratos: Mapped[list[UsuarioContrato]] = relationship(back_populates="usuario", cascade="all, delete-orphan")


class UsuarioContrato(Base):
    """A quais contratos o usuário tem acesso (admin vê todos)."""
    __tablename__ = "usuario_contrato"

    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuario.id", ondelete="CASCADE"), primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("contrato.id", ondelete="CASCADE"), primary_key=True)

    usuario: Mapped[Usuario] = relationship(back_populates="contratos")


class Registro(Base):
    """Registro de ações: só acrescenta."""
    __tablename__ = "registro"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    por: Mapped[str] = mapped_column(String(254))   # e-mail (também de quem teve o acesso negado)
    acao: Mapped[str] = mapped_column(String(60))
    contrato_id: Mapped[int | None] = mapped_column(ForeignKey("contrato.id", ondelete="SET NULL"))
    competencia_id: Mapped[int | None] = mapped_column(ForeignKey("competencia.id", ondelete="SET NULL"))
    atendimento_id: Mapped[int | None] = mapped_column(ForeignKey("atendimento.id", ondelete="SET NULL"))
    detalhe: Mapped[str | None] = mapped_column(Text)
