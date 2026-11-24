"""Leitura: contratos do usuário, competências de um contrato e fechamento de uma competência (plano 3.4)."""
from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auditoria.modelos import Atendimento, Decisao, ItemExtra
from nucleo.calculo import REGRAS_GLOSA_TOTAL
from app.competencias.modelos import Competencia, EventoCompetencia
from app.contas import acesso
from app.contas.modelos import Usuario
from app.contratos.modelos import Contrato
from app.dependencias import db, exigir_escrita, usuario_atual
from app.saidas import espelho

rotas = APIRouter(prefix="/api", dependencies=[Depends(exigir_escrita)])


def _contrato_permitido(s: Session, u: Usuario, contrato_id: int) -> Contrato:
    c = s.get(Contrato, contrato_id)
    if not c:
        raise HTTPException(404, "Contrato não encontrado.")
    try:
        acesso.exigir_contrato(s, u, contrato_id)
    except acesso.AcessoNegado as e:
        raise HTTPException(403, str(e)) from e
    return c


def _competencia_permitida(s: Session, u: Usuario, competencia_id: int) -> Competencia:
    comp = s.get(Competencia, competencia_id)
    if not comp:
        raise HTTPException(404, "Competência não encontrada.")
    _contrato_permitido(s, u, comp.contrato_id)
    return comp


@rotas.get("/contratos")
def contratos(s: Session = Depends(db), u: Usuario = Depends(usuario_atual)):
    return [{"id": c.id, "numero": c.numero, "hospital": c.hospital, "especialidade": c.especialidade}
            for c in acesso.contratos_do_usuario(s, u)]


@rotas.get("/contratos/{contrato_id}/competencias")
def competencias(contrato_id: int, s: Session = Depends(db), u: Usuario = Depends(usuario_atual)):
    """Lista com contagens, sem recalcular as regras a cada visita. Cobrado e glosa pela MESMA conta do
    Fechamento (revisão v3, 3.1): cobrado com os extras; glosa por paciente como o consolidar do núcleo
    (decisão de glosa total = o total cobrado do paciente; senão a soma das decisões, limitada ao cobrado)."""
    _contrato_permitido(s, u, contrato_id)
    comps = s.scalars(select(Competencia).where(Competencia.contrato_id == contrato_id)
                      .order_by(Competencia.ano.desc(), Competencia.mes.desc(), Competencia.id.desc())).all()
    por_comp = {c.id: {"pacientes": 0, "conferidos": 0, "cobrado": Decimal("0"), "glosa": Decimal("0")} for c in comps}
    extras = (select(ItemExtra.atendimento_id, func.sum(ItemExtra.valor_cobrado).label("v"))
              .group_by(ItemExtra.atendimento_id).subquery())
    decisoes = (select(Decisao.atendimento_id, func.sum(Decisao.valor_final).label("soma"),
                       func.bool_or(Decisao.regra.in_(REGRAS_GLOSA_TOTAL)).label("total"))
                .where(Decisao.decisao == "glosar", Decisao.orfa.is_(False), Decisao.desatualizada.is_(False))
                .group_by(Decisao.atendimento_id).subquery())
    linhas = s.execute(
        select(Atendimento.competencia_id, Atendimento.status, Atendimento.valor_cobrado, extras.c.v,
               decisoes.c.soma, decisoes.c.total)
        .outerjoin(extras, extras.c.atendimento_id == Atendimento.id)
        .outerjoin(decisoes, decisoes.c.atendimento_id == Atendimento.id)
        .where(Atendimento.competencia_id.in_(list(por_comp)))).all()
    for comp_id, status, cobrado, extra, soma, total in linhas:
        t = por_comp[comp_id]
        cobrado_paciente = (cobrado or Decimal("0")) + (extra or Decimal("0"))
        t["pacientes"] += 1
        t["conferidos"] += status in ("conferido", "com_pendencia")
        t["cobrado"] += cobrado_paciente
        t["glosa"] += cobrado_paciente if total else min(cobrado_paciente, soma or Decimal("0"))
    return [{"id": c.id, "rotulo": c.rotulo, "status": c.status, "pacientes": por_comp[c.id]["pacientes"],
             "conferidos": por_comp[c.id]["conferidos"], "cobrado": por_comp[c.id]["cobrado"],
             "glosa_decidida": por_comp[c.id]["glosa"], "validada_em": c.validada_em, "arquivo": c.arquivo_importado}
            for c in comps]


@rotas.get("/competencias/{competencia_id}/fechamento")
def fechamento(competencia_id: int, s: Session = Depends(db), u: Usuario = Depends(usuario_atual)):
    comp = _competencia_permitida(s, u, competencia_id)
    try:
        f = espelho.fechamento(s, competencia_id)
    except espelho.ContratoSemNucleo as e:
        raise HTTPException(501, str(e)) from e
    eventos = s.scalars(select(EventoCompetencia).where(EventoCompetencia.competencia_id == comp.id)
                        .order_by(EventoCompetencia.id))
    return {"competencia": {"id": comp.id, "rotulo": comp.rotulo, "status": comp.status,
                            "validada_em": comp.validada_em, "reclamacoes_ouvidoria": comp.reclamacoes_ouvidoria},
            "totais": f.totais, "imr": f.imr, "pacientes": f.pacientes, "pendencias": f.pendencias,
            "eventos": [{"tipo": e.tipo, "em": e.em, "por": e.por, "justificativa": e.justificativa} for e in eventos]}
