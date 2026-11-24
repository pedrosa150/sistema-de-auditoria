"""Exportação (cópia de segurança) dos dados de UM contrato do PostgreSQL (revisão v3, 3.4; decisão 8).

Um PostgreSQL só guarda todos os contratos (isolamento lógico). Esta exportação é o equivalente da "pasta de um
contrato" do Streamlit: tudo o que pertence ao contrato (competências, pacientes, documentos, itens, extras,
apontamentos, decisões e histórico, eventos, preços aplicados e registro de ações), e nada de outro contrato.
Cada linha sai com todas as colunas do banco (datas e valores como texto).
"""
from __future__ import annotations

from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app.auditoria.modelos import (Apontamento, Atendimento, Decisao, DecisaoHistorico, ItemCobrado, ItemExtra,
                                   VerificacaoDocumento)
from app.competencias.modelos import Competencia, EventoCompetencia, PrecoAplicado
from app.contas.modelos import Registro
from app.contratos.modelos import Contrato

FILHOS_DO_ATENDIMENTO = {"itens_cobrados": ItemCobrado, "extras": ItemExtra, "documentos": VerificacaoDocumento,
                         "apontamentos": Apontamento, "decisoes": Decisao, "historico_decisoes": DecisaoHistorico}


def _linha(obj) -> dict:
    return {c.key: getattr(obj, c.key) for c in inspect(obj).mapper.column_attrs}


def exportar_contrato(s: Session, contrato_id: int) -> dict:
    contrato = s.get(Contrato, contrato_id)
    if contrato is None:
        raise ValueError(f"Contrato {contrato_id} não encontrado.")
    comps = []
    for comp in s.scalars(select(Competencia).where(Competencia.contrato_id == contrato_id).order_by(Competencia.id)):
        ats = []
        for at in s.scalars(select(Atendimento).where(Atendimento.competencia_id == comp.id).order_by(Atendimento.id)):
            filhos = {nome: [_linha(x) for x in s.scalars(select(m).where(m.atendimento_id == at.id).order_by(m.id))]
                      for nome, m in FILHOS_DO_ATENDIMENTO.items()}
            ats.append({**_linha(at), **filhos})
        comps.append({**_linha(comp), "atendimentos": ats,
                      "eventos": [_linha(e) for e in s.scalars(select(EventoCompetencia)
                                                                .where(EventoCompetencia.competencia_id == comp.id)
                                                                .order_by(EventoCompetencia.id))],
                      "precos_aplicados": [_linha(p) for p in s.scalars(select(PrecoAplicado)
                                                                        .where(PrecoAplicado.competencia_id == comp.id))]})
    registro = [_linha(r) for r in s.scalars(select(Registro).where(Registro.contrato_id == contrato_id)
                                             .order_by(Registro.id))]
    return {"contrato": _linha(contrato), "competencias": comps, "registro": registro}
