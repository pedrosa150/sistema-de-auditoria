"""Leitura: contratos do usuário, competências de um contrato e fechamento de uma competência (plano 3.4)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.auditoria.modelos import Atendimento, Decisao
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
    """Lista com contagens numa consulta só (sem recalcular as competências a cada visita)."""
    _contrato_permitido(s, u, contrato_id)
    conferidos = func.count(case((Atendimento.status.in_(("conferido", "com_pendencia")), 1)))
    ats = (select(Atendimento.competencia_id, func.count(Atendimento.id).label("pacientes"),
                  conferidos.label("conferidos"), func.coalesce(func.sum(Atendimento.valor_cobrado), 0).label("cobrado"))
           .group_by(Atendimento.competencia_id).subquery())
    glosa = (select(Atendimento.competencia_id, func.coalesce(func.sum(Decisao.valor_final), 0).label("glosa"))
             .join(Decisao, Decisao.atendimento_id == Atendimento.id)
             .where(Decisao.decisao == "glosar", Decisao.orfa.is_(False), Decisao.desatualizada.is_(False))
             .group_by(Atendimento.competencia_id).subquery())
    linhas = s.execute(
        select(Competencia, ats.c.pacientes, ats.c.conferidos, ats.c.cobrado, glosa.c.glosa)
        .outerjoin(ats, ats.c.competencia_id == Competencia.id)
        .outerjoin(glosa, glosa.c.competencia_id == Competencia.id)
        .where(Competencia.contrato_id == contrato_id)
        .order_by(Competencia.ano.desc(), Competencia.mes.desc(), Competencia.id.desc())).all()
    return [{"id": c.id, "rotulo": c.rotulo, "status": c.status, "pacientes": pac or 0, "conferidos": conf or 0,
             "cobrado": cob or 0, "glosa_decidida": gl or 0, "validada_em": c.validada_em,
             "arquivo": c.arquivo_importado}
            for c, pac, conf, cob, gl in linhas]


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
