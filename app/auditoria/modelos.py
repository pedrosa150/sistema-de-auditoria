"""Atendimento (paciente), conferência, apontamentos e decisões.

- Versão por atendimento: salvar com versão antiga é recusado (dois usuários não se sobrescrevem).
- Decisão vigente + histórico que só acrescenta; autor obrigatório.
- A validação grava a assinatura (versão do código de regras + versão dos parâmetros do contrato).
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, Numeric, String, Text,
                        UniqueConstraint, func)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

DINHEIRO = Numeric(14, 2)
STATUS_ATENDIMENTO = ("nao_iniciado", "em_conferencia", "conferido", "com_pendencia")
STATUS_DOCUMENTO = ("presente", "ausente", "irregular", "nao_se_aplica")
EFEITOS = ("glosa_total", "glosa_item", "alerta", "observacao", "bloqueio")
DECISOES = ("glosar", "aceitar")   # sobrestar saiu do sistema (dúvida 23)
LADOS = ("bilateral", "direita", "esquerda", "nenhuma")   # lado operado (R26/R28; migração 0002)


class Atendimento(Base):
    __tablename__ = "atendimento"
    __table_args__ = (CheckConstraint(f"status IN {STATUS_ATENDIMENTO}", name="status"),
                      CheckConstraint(f"lateralidade IS NULL OR lateralidade IN {LADOS}", name="lateralidade"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    competencia_id: Mapped[int] = mapped_column(ForeignKey("competencia.id", ondelete="CASCADE"), index=True)
    pacote_id: Mapped[int] = mapped_column(ForeignKey("pacote.id", ondelete="RESTRICT"))
    ordem: Mapped[int | None] = mapped_column(Integer)
    nome: Mapped[str] = mapped_column(String(300))
    chave_sisreg: Mapped[str | None] = mapped_column(String(40), index=True)
    aih_planilha: Mapped[str | None] = mapped_column(String(40), index=True)
    data_nascimento: Mapped[date | None] = mapped_column(Date)
    valor_aih: Mapped[Decimal | None] = mapped_column(DINHEIRO)
    sigtap_importado: Mapped[str | None] = mapped_column(String(20))
    procedimento_importado: Mapped[str | None] = mapped_column(String(300))
    valor_cobrado: Mapped[Decimal | None] = mapped_column(DINHEIRO)
    data_autorizacao: Mapped[date | None] = mapped_column(Date)
    data_encaminhamento: Mapped[date | None] = mapped_column(Date)
    data_consulta_pre: Mapped[date | None] = mapped_column(Date)
    data_admissao: Mapped[date | None] = mapped_column(Date)
    data_alta: Mapped[date | None] = mapped_column(Date)
    data_resultado_ap: Mapped[date | None] = mapped_column(Date)
    data_consulta_pos_1: Mapped[date | None] = mapped_column(Date)
    data_consulta_pos_2: Mapped[date | None] = mapped_column(Date)
    houve_complicacao: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    houve_obito: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    risco_cardiologista: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    risco_indicou_uti: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    justificativa_alta_precoce: Mapped[str | None] = mapped_column(Text)
    itens_declarados: Mapped[str | None] = mapped_column(Text)        # coluna OBSERVAÇÃO da planilha
    correcoes: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")   # conforme prontuário (R17)
    observacao_base: Mapped[str | None] = mapped_column(Text)
    observacao_rascunho: Mapped[str | None] = mapped_column(Text)
    observacao_final: Mapped[str | None] = mapped_column(Text)        # NULL = usa o rascunho
    status: Mapped[str] = mapped_column(String(20), default="nao_iniciado", server_default="nao_iniciado")
    # Lado operado conforme a descrição cirúrgica (só pacote com variante unilateral). NULL = bilateral.
    lateralidade: Mapped[str | None] = mapped_column(String(10))
    # Assinatura da última validação: versão do código de regras + versão dos parâmetros do contrato
    validado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    versao_regras: Mapped[int | None] = mapped_column(Integer)
    versao_parametros_id: Mapped[int | None] = mapped_column(ForeignKey("versao_parametros.id"))
    alterado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    alterado_por: Mapped[str | None] = mapped_column(String(254))
    versao: Mapped[int] = mapped_column(Integer, default=1, server_default="1")

    __mapper_args__ = {"version_id_col": versao}


class ItemCobrado(Base):
    __tablename__ = "item_cobrado"
    __table_args__ = (UniqueConstraint("atendimento_id", "sigtap"),
                      CheckConstraint("qtd_cobrada >= 0", name="qtd"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    atendimento_id: Mapped[int] = mapped_column(ForeignKey("atendimento.id", ondelete="CASCADE"), index=True)
    sigtap: Mapped[str] = mapped_column(String(20))
    qtd_cobrada: Mapped[int] = mapped_column(Integer)
    valor_cobrado: Mapped[Decimal] = mapped_column(DINHEIRO)
    documentos: Mapped[list | None] = mapped_column(JSONB)   # que documentos as unidades cobradas representam


class ItemExtra(Base):
    __tablename__ = "item_extra"
    # O tipo aceito depende do contrato (contrato.tipos_extras): quem confere é o gatilho da migração 0002.
    __table_args__ = (CheckConstraint("tipo ~ '^[a-z_]{1,20}$'", name="tipo"),
                      CheckConstraint("qtd >= 1", name="qtd"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    atendimento_id: Mapped[int] = mapped_column(ForeignKey("atendimento.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(20))
    sigtap: Mapped[str | None] = mapped_column(String(20))
    qtd: Mapped[int] = mapped_column(Integer, default=1)
    valor_cobrado: Mapped[Decimal] = mapped_column(DINHEIRO, default=Decimal("0"))
    tem_justificativa: Mapped[bool] = mapped_column(Boolean, default=False)
    data_exame_previo: Mapped[date | None] = mapped_column(Date)
    data_exame: Mapped[date | None] = mapped_column(Date)


class VerificacaoDocumento(Base):
    __tablename__ = "verificacao_documento"
    __table_args__ = (UniqueConstraint("atendimento_id", "documento_codigo"),
                      CheckConstraint(f"status IS NULL OR status IN {STATUS_DOCUMENTO}", name="status"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    atendimento_id: Mapped[int] = mapped_column(ForeignKey("atendimento.id", ondelete="CASCADE"), index=True)
    documento_codigo: Mapped[str] = mapped_column(String(60))   # DocumentoTipo.codigo do contrato
    status: Mapped[str | None] = mapped_column(String(20))       # NULL = ainda não conferido
    data_documento: Mapped[date | None] = mapped_column(Date)
    motivo_irregularidade: Mapped[str | None] = mapped_column(Text)
    observacao: Mapped[str | None] = mapped_column(Text)


class Apontamento(Base):
    """Resultado da validação: refeito a cada validação (a decisão é que fica)."""
    __tablename__ = "apontamento"
    __table_args__ = (UniqueConstraint("atendimento_id", "chave"),
                      CheckConstraint(f"efeito IN {EFEITOS}", name="efeito"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    atendimento_id: Mapped[int] = mapped_column(ForeignKey("atendimento.id", ondelete="CASCADE"), index=True)
    chave: Mapped[str] = mapped_column(String(200))     # regra|item|detalhe, estável entre validações
    regra: Mapped[str] = mapped_column(String(10))
    efeito: Mapped[str] = mapped_column(String(20))
    item_sigtap: Mapped[str | None] = mapped_column(String(30))
    qtd: Mapped[int] = mapped_column(Integer, default=0)
    valor_em_risco: Mapped[Decimal] = mapped_column(DINHEIRO, default=Decimal("0"))
    mensagem: Mapped[str] = mapped_column(Text)
    clausula: Mapped[str | None] = mapped_column(String(200))
    docs: Mapped[list] = mapped_column(JSONB, default=list)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Decisao(Base):
    """Decisão vigente por apontamento. Toda mudança também vai para DecisaoHistorico."""
    __tablename__ = "decisao"
    __table_args__ = (UniqueConstraint("atendimento_id", "chave_apontamento"),
                      CheckConstraint(f"decisao IN {DECISOES}", name="decisao"),
                      CheckConstraint("valor_final >= 0", name="valor_final"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    atendimento_id: Mapped[int] = mapped_column(ForeignKey("atendimento.id", ondelete="CASCADE"), index=True)
    chave_apontamento: Mapped[str] = mapped_column(String(200))
    regra: Mapped[str] = mapped_column(String(10))
    decisao: Mapped[str] = mapped_column(String(10))
    item_sigtap: Mapped[str | None] = mapped_column(String(30))
    qtd: Mapped[int] = mapped_column(Integer, default=0)
    valor_final: Mapped[Decimal] = mapped_column(DINHEIRO, default=Decimal("0"))
    valor_proposto: Mapped[Decimal | None] = mapped_column(DINHEIRO)   # valor em risco quando foi decidida
    qtd_proposta: Mapped[int | None] = mapped_column(Integer)
    justificativa: Mapped[str | None] = mapped_column(Text)
    orfa: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    desatualizada: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    decidido_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decidido_por: Mapped[str] = mapped_column(String(254))


class DecisaoHistorico(Base):
    """Cada decisão tomada, alterada ou desfeita: só acrescenta."""
    __tablename__ = "decisao_historico"
    __table_args__ = (CheckConstraint("acao IN ('decidiu', 'alterou', 'desfez', 'importada')", name="acao"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    atendimento_id: Mapped[int] = mapped_column(ForeignKey("atendimento.id", ondelete="CASCADE"), index=True)
    chave_apontamento: Mapped[str] = mapped_column(String(200))
    acao: Mapped[str] = mapped_column(String(10))
    decisao: Mapped[str | None] = mapped_column(String(10))
    valor_final: Mapped[Decimal | None] = mapped_column(DINHEIRO)
    justificativa: Mapped[str | None] = mapped_column(Text)
    em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    por: Mapped[str] = mapped_column(String(254))
