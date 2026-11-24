"""Contratos e tudo que hoje está em parametros/*.yaml (plano geral 3.2).

Cada contrato tem seus pacotes, itens, preços com vigência, documentos exigidos, frases, indicadores do IMR e a
configuração das regras do catálogo (quais ativas, com que parâmetros, a partir de quando).
Toda alteração gera uma VersaoParametros (retrato JSON + assinatura), usada na revalidação por assinatura (3.1).
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, Numeric, String, Text,
                        UniqueConstraint, func)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

DINHEIRO = Numeric(14, 2)
ESCOPOS_DOCUMENTO = ("item", "geral")
EFEITOS = ("glosa_total", "glosa_item", "alerta", "observacao", "bloqueio")


class Contrato(Base):
    __tablename__ = "contrato"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    numero: Mapped[str] = mapped_column(String(40), unique=True)
    hospital: Mapped[str] = mapped_column(String(200))
    especialidade: Mapped[str] = mapped_column(String(100))
    linha_edital: Mapped[str | None] = mapped_column(Text)
    valor_total_clausula: Mapped[Decimal | None] = mapped_column(DINHEIRO)
    # Dados do relatório analítico (SEI do contrato, aditivo, vigência, serviço, edital, plano de fiscalização)
    dados_relatorio: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Revisão v3, 3.2 (migração 0002): tipos de item extra aceitos (o gatilho confere) e a pasta dos parâmetros
    tipos_extras: Mapped[list] = mapped_column(JSONB, default=lambda: ["tc", "usg", "complicacao", "uti"],
                                               server_default='["tc", "usg", "complicacao", "uti"]')
    pasta_parametros: Mapped[str | None] = mapped_column(String(40))

    pacotes: Mapped[list[Pacote]] = relationship(back_populates="contrato", order_by="Pacote.ordem",
                                                 cascade="all, delete-orphan")
    documentos: Mapped[list[DocumentoTipo]] = relationship(back_populates="contrato", order_by="DocumentoTipo.ordem",
                                                           cascade="all, delete-orphan")


class Pacote(Base):
    __tablename__ = "pacote"
    __table_args__ = (UniqueConstraint("contrato_id", "sigtap_principal"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("contrato.id", ondelete="CASCADE"))
    ordem: Mapped[int] = mapped_column(Integer)
    codigo: Mapped[int] = mapped_column(Integer)          # id do pacote no contrato (1, 2, 3 no HUEB)
    nome: Mapped[str] = mapped_column(String(200))
    nome_curto: Mapped[str | None] = mapped_column(String(80))
    procedimento: Mapped[str] = mapped_column(String(300))
    titulo_gacac: Mapped[str] = mapped_column(String(400))
    palavra_chave_procedimento: Mapped[str] = mapped_column(String(80))
    sigtap_principal: Mapped[str] = mapped_column(String(20))
    valor_total: Mapped[Decimal] = mapped_column(DINHEIRO)
    qtd_anual: Mapped[int] = mapped_column(Integer)
    internacao_minima_h: Mapped[int] = mapped_column(Integer)
    clausula_internacao: Mapped[str | None] = mapped_column(String(80))
    tem_oci: Mapped[bool] = mapped_column(Boolean)

    contrato: Mapped[Contrato] = relationship(back_populates="pacotes")
    itens: Mapped[list[ItemPacote]] = relationship(back_populates="pacote", order_by="ItemPacote.ordem",
                                                   cascade="all, delete-orphan")


class ItemPacote(Base):
    __tablename__ = "item_pacote"
    __table_args__ = (UniqueConstraint("pacote_id", "sigtap"),
                      CheckConstraint("qtd_prevista >= 0", name="qtd_prevista"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pacote_id: Mapped[int] = mapped_column(ForeignKey("pacote.id", ondelete="CASCADE"))
    ordem: Mapped[int] = mapped_column(Integer)
    sigtap: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str] = mapped_column(String(300))
    qtd_prevista: Mapped[int] = mapped_column(Integer)
    base: Mapped[str | None] = mapped_column(String(200))
    documentos: Mapped[list] = mapped_column(JSONB, default=list)   # ids de DocumentoTipo, na ordem

    pacote: Mapped[Pacote] = relationship(back_populates="itens")
    precos: Mapped[list[PrecoItem]] = relationship(back_populates="item", order_by="PrecoItem.inicio",
                                                   cascade="all, delete-orphan")


class PrecoItem(Base):
    """Preço com vigência. Reajuste = fechar o 'fim' do atual e acrescentar outro."""
    __tablename__ = "preco_item"
    __table_args__ = (CheckConstraint("fim IS NULL OR fim >= inicio", name="vigencia"),
                      CheckConstraint("valor >= 0", name="valor"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("item_pacote.id", ondelete="CASCADE"))
    valor: Mapped[Decimal] = mapped_column(DINHEIRO)
    inicio: Mapped[date] = mapped_column(Date)
    fim: Mapped[date | None] = mapped_column(Date)

    item: Mapped[ItemPacote] = relationship(back_populates="precos")


class ItemForaDoPacote(Base):
    """Itens que podem aparecer cobrados sem fazer parte do pacote (ex.: OCI na vasectomia, R09)."""
    __tablename__ = "item_fora_do_pacote"
    __table_args__ = (UniqueConstraint("contrato_id", "sigtap"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("contrato.id", ondelete="CASCADE"))
    sigtap: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str] = mapped_column(String(300))
    valor: Mapped[Decimal] = mapped_column(DINHEIRO)


class DocumentoTipo(Base):
    __tablename__ = "documento_tipo"
    __table_args__ = (UniqueConstraint("contrato_id", "codigo"),
                      CheckConstraint(f"escopo IN {ESCOPOS_DOCUMENTO}", name="escopo"),
                      CheckConstraint(f"efeito IS NULL OR efeito IN {EFEITOS}", name="efeito"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("contrato.id", ondelete="CASCADE"))
    codigo: Mapped[str] = mapped_column(String(60))     # "anamnese_pre", "sisreg"...
    ordem: Mapped[int] = mapped_column(Integer)
    nome: Mapped[str] = mapped_column(String(300))
    escopo: Mapped[str] = mapped_column(String(10))
    pacotes: Mapped[list] = mapped_column(JSONB, default=list)        # códigos dos pacotes que exigem
    clausula: Mapped[str | None] = mapped_column(String(120))
    efeito: Mapped[str | None] = mapped_column(String(20))           # documento geral ausente
    fonte: Mapped[str | None] = mapped_column(String(200))
    pede_data: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    padrao: Mapped[str | None] = mapped_column(String(20))           # status inicial (ex.: nao_se_aplica)
    extra: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")   # campos sem coluna própria

    contrato: Mapped[Contrato] = relationship(back_populates="documentos")


class Frase(Base):
    """Frases-padrão da coluna OBSERVAÇÕES. Valor pode ser texto ou estrutura (ex.: nomes_documentos)."""
    __tablename__ = "frase"
    __table_args__ = (UniqueConstraint("contrato_id", "chave"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("contrato.id", ondelete="CASCADE"))
    chave: Mapped[str] = mapped_column(String(80))
    valor: Mapped[object] = mapped_column(JSONB)


class IndicadorContrato(Base):
    """Indicador do IMR configurado no contrato: o cálculo vem do catálogo do código, faixas e metas daqui."""
    __tablename__ = "indicador_contrato"
    __table_args__ = (UniqueConstraint("contrato_id", "indicador", "inicio"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("contrato.id", ondelete="CASCADE"))
    indicador: Mapped[str] = mapped_column(String(40))     # id no catálogo: "imr1_tempo_medio"...
    ordem: Mapped[int] = mapped_column(Integer)
    nome: Mapped[str] = mapped_column(String(300))
    meta: Mapped[str] = mapped_column(String(60))
    parametros: Mapped[dict] = mapped_column(JSONB, default=dict)   # limite, desconto, faixas
    inicio: Mapped[date] = mapped_column(Date)
    fim: Mapped[date | None] = mapped_column(Date)


class RegraContrato(Base):
    """Regra do catálogo ativa no contrato, com parâmetros próprios e vigência (plano geral 3.2).

    Regra igual em dois contratos = mesma função do catálogo, parâmetros diferentes.
    Ativar, desativar e parametrizar não exige código; regra nova exige.
    """
    __tablename__ = "regra_contrato"
    __table_args__ = (UniqueConstraint("contrato_id", "regra", "inicio"),
                      CheckConstraint("fim IS NULL OR fim >= inicio", name="vigencia"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("contrato.id", ondelete="CASCADE"))
    regra: Mapped[str] = mapped_column(String(10))           # "R01".."R24"
    ativa: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    parametros: Mapped[dict] = mapped_column(JSONB, default=dict)   # prazos, limites
    clausula: Mapped[str | None] = mapped_column(String(200))
    inicio: Mapped[date] = mapped_column(Date)
    fim: Mapped[date | None] = mapped_column(Date)


class VersaoParametros(Base):
    """Retrato dos parâmetros do contrato a cada alteração. A assinatura entra na revalidação (3.1)."""
    __tablename__ = "versao_parametros"
    __table_args__ = (UniqueConstraint("contrato_id", "numero"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("contrato.id", ondelete="CASCADE"))
    numero: Mapped[int] = mapped_column(Integer)
    assinatura: Mapped[str] = mapped_column(String(64))
    retrato: Mapped[dict] = mapped_column(JSONB)
    motivo: Mapped[str] = mapped_column(Text)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    criado_por: Mapped[str] = mapped_column(String(254))
