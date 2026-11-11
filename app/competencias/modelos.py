"""Competência, eventos de fechamento/reabertura e preços aplicados."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (CheckConstraint, Date, DateTime, ForeignKey, Integer, Numeric, String, Text,
                        UniqueConstraint, func)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

DINHEIRO = Numeric(14, 2)
STATUS_COMPETENCIA = ("aberta", "em_analise", "fechada")
TIPOS_EVENTO = ("importacao", "validacao", "fechamento", "reabertura")


class Competencia(Base):
    __tablename__ = "competencia"
    __table_args__ = (
        CheckConstraint(f"status IN {STATUS_COMPETENCIA}", name="status"),
        CheckConstraint("mes BETWEEN 1 AND 12", name="mes"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("contrato.id", ondelete="RESTRICT"))
    mes: Mapped[int] = mapped_column(Integer)
    ano: Mapped[int] = mapped_column(Integer)
    rotulo: Mapped[str] = mapped_column(String(10))          # "08/2026", como veio no cabeçalho
    status: Mapped[str] = mapped_column(String(20), default="aberta", server_default="aberta")
    reclamacoes_ouvidoria: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    data_recebimento: Mapped[date | None] = mapped_column(Date)
    arquivo_importado: Mapped[str | None] = mapped_column(String(300))
    total_declarado: Mapped[Decimal | None] = mapped_column(DINHEIRO)
    # Números SEI do relatório analítico (processo, memorando, planilhas)
    dados_sei: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    criado_por: Mapped[str] = mapped_column(String(254))
    validada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    versao: Mapped[int] = mapped_column(Integer, default=1, server_default="1")   # edição simultânea (3.1)

    __mapper_args__ = {"version_id_col": versao}


class EventoCompetencia(Base):
    """Importação, validação, fechamento e reabertura: só acrescenta. Reabertura exige justificativa."""
    __tablename__ = "evento_competencia"
    __table_args__ = (
        CheckConstraint(f"tipo IN {TIPOS_EVENTO}", name="tipo"),
        CheckConstraint("tipo <> 'reabertura' OR length(trim(coalesce(justificativa, ''))) > 0",
                        name="reabertura_justificada"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    competencia_id: Mapped[int] = mapped_column(ForeignKey("competencia.id", ondelete="CASCADE"))
    tipo: Mapped[str] = mapped_column(String(20))
    justificativa: Mapped[str | None] = mapped_column(Text)
    em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    por: Mapped[str] = mapped_column(String(254))


class PrecoAplicado(Base):
    """Preço de cada item gravado na competência (3.1): reajuste depois não muda competência antiga."""
    __tablename__ = "preco_aplicado"
    __table_args__ = (UniqueConstraint("competencia_id", "pacote_codigo", "sigtap"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    competencia_id: Mapped[int] = mapped_column(ForeignKey("competencia.id", ondelete="CASCADE"))
    pacote_codigo: Mapped[int] = mapped_column(Integer)
    sigtap: Mapped[str] = mapped_column(String(20))
    valor: Mapped[Decimal] = mapped_column(DINHEIRO)
