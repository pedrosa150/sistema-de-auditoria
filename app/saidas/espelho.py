"""Ponte temporária para o cálculo: competência do PostgreSQL → SQLite em memória no esquema do sistema atual.

Até o domínio ser portado para Decimal e para regras por contrato (etapa 3.5), as contas (totais, IMR, saídas)
são as do núcleo atual, chamadas sobre esta cópia em memória. Assim os números do sistema web são exatamente os
do Streamlit (base do teste de equivalência, 2.1). Vale para qualquer contrato carregado de parametros/contratos/
(revisão v3, 3.2: o contrato guarda a pasta dos parâmetros; o lado operado volta para o JSON de correções).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auditoria.modelos import (Apontamento, Atendimento, Decisao, ItemCobrado, ItemExtra,
                                   VerificacaoDocumento)
from app.competencias.modelos import Competencia
from app.contratos.modelos import Contrato, Pacote
from nucleo import banco as banco_antigo
from nucleo.parametros import carregar

COLUNAS_ATENDIMENTO = [
    "ordem", "nome", "chave_sisreg", "data_nascimento", "aih_planilha", "valor_aih", "sigtap_importado",
    "procedimento_importado", "valor_cobrado", "data_autorizacao", "data_encaminhamento", "data_consulta_pre",
    "data_admissao", "data_alta", "data_resultado_ap", "data_consulta_pos_1", "data_consulta_pos_2",
    "houve_complicacao", "houve_obito", "risco_cardiologista", "risco_indicou_uti", "justificativa_alta_precoce",
    "itens_declarados", "correcoes", "observacao_base", "observacao_rascunho", "observacao_final", "status",
]


class ContratoSemNucleo(NotImplementedError):
    """O contrato não tem pasta de parâmetros em parametros/contratos/: o núcleo não sabe calculá-lo."""


def _v(x):
    """Valor do PostgreSQL para o formato do SQLite antigo."""
    if isinstance(x, Decimal):
        return float(x)
    if isinstance(x, bool):
        return int(x)
    if isinstance(x, (dict, list)):
        return json.dumps(x, ensure_ascii=False)
    if hasattr(x, "isoformat"):
        return x.isoformat()
    return x


def parametros_do_nucleo(s: Session, contrato_id: int):
    from nucleo.parametros import contratos_disponiveis
    numero, pasta = s.execute(select(Contrato.numero, Contrato.pasta_parametros)
                              .where(Contrato.id == contrato_id)).one()
    if pasta not in contratos_disponiveis():
        raise ContratoSemNucleo(f"Contrato {numero}: sem parâmetros em parametros/contratos/{pasta}.")
    p = carregar(pasta)
    if str(p.contrato["numero"]) != numero:
        raise ContratoSemNucleo(f"Contrato {numero}: a pasta {pasta} é do contrato {p.contrato['numero']}.")
    return p


def espelhar(s: Session, competencia_id: int):
    """Devolve (conexão SQLite em memória, id da competência nela, Parametros do núcleo)."""
    comp = s.get(Competencia, competencia_id)
    p = parametros_do_nucleo(s, comp.contrato_id)
    conn = banco_antigo.conectar(":memory:")
    banco_antigo.sincronizar_parametros(conn, p)
    codigo = dict(s.execute(select(Pacote.id, Pacote.codigo).where(Pacote.contrato_id == comp.contrato_id)).all())
    with conn:
        conn.execute("INSERT INTO competencia (id, mes, ano, rotulo, reclamacoes_ouvidoria, status, criado_em, validada_em)"
                     " VALUES (?,?,?,?,?,?,?,?)",
                     (comp.id, comp.mes, comp.ano, comp.rotulo, comp.reclamacoes_ouvidoria,
                      # o espelho fica sempre aberto: só leitura, e o núcleo recusa gravar em fechada
                      "em_analise" if comp.status == "fechada" else comp.status,
                      _v(comp.criado_em), _v(comp.validada_em)))
        ats = list(s.scalars(select(Atendimento).where(Atendimento.competencia_id == comp.id)))
        ids = [a.id for a in ats]
        for a in ats:
            cols = ["id", "competencia_id", "pacote_id"] + COLUNAS_ATENDIMENTO
            vals = [a.id, comp.id, codigo[a.pacote_id]] + [_v(getattr(a, c)) for c in COLUNAS_ATENDIMENTO]
            if a.lateralidade:   # no núcleo o lado operado mora no JSON de correções
                i = 3 + COLUNAS_ATENDIMENTO.index("correcoes")
                vals[i] = _v({**(a.correcoes or {}), "lateralidade": a.lateralidade})
            conn.execute(f"INSERT INTO atendimento ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", vals)
        if ids:
            for x in s.scalars(select(ItemCobrado).where(ItemCobrado.atendimento_id.in_(ids))):
                conn.execute("INSERT INTO item_cobrado (atendimento_id, sigtap, qtd_cobrada, valor_cobrado, documentos)"
                             " VALUES (?,?,?,?,?)", (x.atendimento_id, x.sigtap, x.qtd_cobrada, _v(x.valor_cobrado),
                                                     _v(x.documentos) if x.documentos is not None else None))
            for x in s.scalars(select(ItemExtra).where(ItemExtra.atendimento_id.in_(ids))):
                conn.execute("INSERT INTO item_extra (id, atendimento_id, tipo, sigtap, qtd, valor_cobrado,"
                             " tem_justificativa, data_exame_previo, data_exame) VALUES (?,?,?,?,?,?,?,?,?)",
                             (x.id, x.atendimento_id, x.tipo, x.sigtap, x.qtd, _v(x.valor_cobrado),
                              _v(x.tem_justificativa), _v(x.data_exame_previo), _v(x.data_exame)))
            for x in s.scalars(select(VerificacaoDocumento).where(VerificacaoDocumento.atendimento_id.in_(ids))):
                conn.execute("INSERT INTO verificacao_documento (atendimento_id, documento_id, status, data_documento,"
                             " motivo_irregularidade, observacao) VALUES (?,?,?,?,?,?)",
                             (x.atendimento_id, x.documento_codigo, x.status, _v(x.data_documento),
                              x.motivo_irregularidade, x.observacao))
            for x in s.scalars(select(Apontamento).where(Apontamento.atendimento_id.in_(ids))):
                conn.execute("INSERT INTO apontamento (atendimento_id, chave, regra, efeito, item_sigtap, qtd,"
                             " valor_em_risco, mensagem, clausula, docs, criado_em) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                             (x.atendimento_id, x.chave, x.regra, x.efeito, x.item_sigtap, x.qtd, _v(x.valor_em_risco),
                              x.mensagem, x.clausula, _v(x.docs), _v(x.criado_em)))
            for x in s.scalars(select(Decisao).where(Decisao.atendimento_id.in_(ids))):
                conn.execute("INSERT INTO decisao (atendimento_id, chave_apontamento, regra, decisao, item_sigtap, qtd,"
                             " valor_final, justificativa, decidido_em, orfa, valor_proposto, qtd_proposta,"
                             " desatualizada, decidido_por) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                             (x.atendimento_id, x.chave_apontamento, x.regra, x.decisao, x.item_sigtap, x.qtd,
                              _v(x.valor_final), x.justificativa, _v(x.decidido_em), _v(x.orfa),
                              _v(x.valor_proposto), x.qtd_proposta, _v(x.desatualizada), x.decidido_por))
    return conn, comp.id, p


def centavos(x: float) -> Decimal:
    """Valor já em centavos vindo do núcleo (float) para Decimal, pelo texto (sem o binário)."""
    return Decimal(repr(round(x, 2)))


@dataclass
class Fechamento:
    totais: dict
    imr: dict
    pacientes: list[dict]
    pendencias: list[str]


def fechamento(s: Session, competencia_id: int) -> Fechamento:
    from nucleo import saida_gacac, servico

    conn, cid, p = espelhar(s, competencia_id)
    try:
        linhas = servico.analise(conn, cid, p)
        t = servico.totais(linhas)
        imr = servico.calcular_imr(conn, cid, p, linhas)
        aprov_gacac = saida_gacac.total_aprovado(saida_gacac.montar(linhas, p, servico.data_ref(
            servico.competencia(conn, cid))))
    finally:
        conn.close()
    comp = s.get(Competencia, competencia_id)
    pend = []
    if not comp.validada_em:
        pend.append("A competência ainda não foi validada.")
    if t.bloqueios:
        pend.append(f"{t.bloqueios} bloqueio(s): paciente não conferido ou datas impossíveis.")
    if t.pendentes:
        pend.append(f"{t.pendentes} apontamento(s) sem decisão.")
    if t.orfas:
        pend.append(f"{t.orfas} decisão(ões) órfã(s) para revisar.")
    if abs(aprov_gacac - t.aprovado) >= 0.005:
        pend.append("Conferência cruzada falhou: a saída 1 e a GACAC aprovam valores diferentes.")
    return Fechamento(
        totais={"pacientes": t.n, "cobrado": centavos(t.cobrado), "glosado": centavos(t.glosado),
                "glosa_pendente": centavos(t.glosa_pendente), "aprovado": centavos(t.aprovado),
                "pendentes": t.pendentes, "bloqueios": t.bloqueios, "orfas": t.orfas},
        imr={"percentual": Decimal(repr(imr.percentual)), "desconto": centavos(imr.desconto),
             "a_pagar": centavos(imr.a_pagar),
             "indicadores": [{"id": i.id, "nome": i.nome, "meta": i.meta, "resultado": Decimal(repr(i.resultado)),
                              "unidade": i.unidade, "conforme": i.conforme, "desconto": Decimal(repr(i.desconto)),
                              "memoria": i.memoria} for i in imr.indicadores]},
        pacientes=[{"id": l.at["id"], "ordem": l.at["ordem"], "nome": l.caso.at.get("nome") or l.at["nome"],
                    "pacote": l.caso.pacote.nome, "status": l.at["status"],
                    "cobrado": centavos(l.resultado.total_cobrado), "glosa": centavos(l.resultado.glosa),
                    "aprovado": centavos(l.resultado.aprovado), "pendentes": l.pendentes,
                    "itens": f"{l.realizados}/{l.previstos}", "observacao": l.observacao} for l in linhas],
        pendencias=pend,
    )
