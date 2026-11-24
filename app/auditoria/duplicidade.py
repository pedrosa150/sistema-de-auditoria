"""Histórico para a regra de duplicidade (R04) no sistema web (revisão v3, 3.4; decisão 7 do Pedro, 13/11/2026).

A R04 procura a mesma chave SISREG ou AIH em outros atendimentos, mas SÓ DENTRO DO MESMO CONTRATO: o mesmo
paciente pode ser operado em contratos diferentes. No Streamlit isso já acontece porque cada contrato tem o
seu banco; no PostgreSQL (um banco só) o filtro é este. O formato é o do núcleo (nucleo.regras.Contexto.historico),
com as correções do auditor aplicadas, como em nucleo.servico._historico_efetivo.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auditoria.modelos import Atendimento
from app.competencias.modelos import Competencia


def historico_do_contrato(s: Session, contrato_id: int) -> list[dict]:
    linhas = s.execute(
        select(Atendimento.id, Atendimento.nome, Atendimento.chave_sisreg, Atendimento.aih_planilha,
               Atendimento.correcoes, Competencia.rotulo)
        .join(Competencia, Competencia.id == Atendimento.competencia_id)
        .where(Competencia.contrato_id == contrato_id)
        .order_by(Atendimento.id)).all()
    out = []
    for at_id, nome, chave, aih, corr, rotulo in linhas:
        corr = corr or {}
        out.append({"id": at_id, "nome": corr.get("nome") or nome, "rotulo": rotulo,
                    "chave_sisreg": corr.get("chave_sisreg") or chave, "aih_planilha": corr.get("aih_planilha") or aih})
    return out
