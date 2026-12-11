"""Importação do banco do sistema atual (SQLite, esquema da migração 10 ou 11) para o PostgreSQL (plano geral 3.3).

- Dinheiro: Decimal(str(valor)), nunca Decimal(float). Valor com mais de 2 casas não é cortado: a importação
  para, lista cada um e nada é gravado (a coluna tem 2 casas; o banco arredondaria em silêncio).
- Documento que não existe mais no contrato (ex.: e-mail do CRDF) não é copiado: é listado.
- Totais conferidos por competência antes e depois; qualquer diferença desfaz a importação inteira.
- Competência fechada é gravada aberta, recebe os pacientes e só no fim volta a fechada (a trava do banco).
- Revisão v3, 1.3: o banco tem de ser do contrato pedido (meta.contrato_id); competência já importada (mesmo
  contrato, mês e arquivo) é recusada, salvo permitir_repetida; usuários e registro podem vir do acesso.db.
O SQLite é aberto só para leitura.
"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auditoria.modelos import (Apontamento, Atendimento, Decisao, DecisaoHistorico, ItemCobrado, ItemExtra,
                                   VerificacaoDocumento)
from app.competencias.modelos import Competencia, EventoCompetencia, PrecoAplicado
from app.contas.modelos import Registro, Usuario
from app.contratos import servico as contratos
from app.contratos.modelos import Contrato, PrecoItem

SEM_AUTOR = "importação do sistema anterior"   # autor de registros antigos sem e-mail
CAMPOS_SEI = ("processo_sei", "memorando_numero", "memorando_sei", "sei_planilha_faturamento", "sei_planilha_analise")


class ImportacaoDivergente(RuntimeError):
    """Totais diferentes entre o SQLite e o PostgreSQL: nada é gravado."""


class ValoresComMaisDeDuasCasas(RuntimeError):
    """Há valores que não cabem em centavos: corrigir no banco antigo (ou decidir com o Pedro) antes de importar."""

    def __init__(self, valores: list[str]):
        self.valores = valores
        linhas = "\n".join(f"  - {v}" for v in valores)
        super().__init__(f"Valores com mais de 2 casas (nada foi gravado):\n{linhas}")


@dataclass
class Relatorio:
    competencias: list[dict] = field(default_factory=list)       # totais antes/depois por competência
    mais_de_duas_casas: list[str] = field(default_factory=list)
    documentos_fora_do_contrato: dict[str, int] = field(default_factory=dict)
    usuarios: int = 0
    avisos: list[str] = field(default_factory=list)

    def texto(self) -> str:
        out = ["Importação do SQLite", ""]
        for c in self.competencias:
            out.append(f"Competência {c['rotulo']} ({c['status']}): {c['pacientes']} pacientes · "
                       f"cobrado {c['cobrado']} · itens {c['itens']} · glosa decidida {c['glosa']} · "
                       f"{c['decisoes']} decisões · {c['apontamentos']} apontamentos — conferido")
        out.append(f"Usuários: {self.usuarios}")
        if self.documentos_fora_do_contrato:
            out.append("Marcações de documentos que não existem mais no contrato (não copiadas): " +
                       ", ".join(f"{k} ({v})" for k, v in self.documentos_fora_do_contrato.items()))
        if self.mais_de_duas_casas:
            out.append("Valores com mais de 2 casas (copiados sem cortar, conferir):")
            out += [f"  - {x}" for x in self.mais_de_duas_casas]
        out += [f"Aviso: {a}" for a in self.avisos]
        return "\n".join(out)


def _ler(caminho: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{Path(caminho).as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _linhas(conn, sql, args=()) -> list[dict]:
    return [dict(r) for r in conn.execute(sql, args).fetchall()]


def _data(v) -> date | None:
    if v in (None, "", "-"):
        return None
    return date.fromisoformat(str(v)[:10])


def _momento(v) -> datetime | None:
    if not v:
        return None
    d = datetime.fromisoformat(str(v))
    return d if d.tzinfo else d.astimezone()   # o SQLite guarda o horário local, sem fuso


def _json(v, padrao):
    if v in (None, ""):
        return padrao
    return json.loads(v) if isinstance(v, str) else v


class _Dinheiro:
    def __init__(self, rel: Relatorio):
        self.rel = rel

    def __call__(self, v, onde: str) -> Decimal | None:
        if v is None:
            return None
        d = Decimal(str(v))
        if d.as_tuple().exponent < -2:
            self.rel.mais_de_duas_casas.append(f"{onde}: {d}")
        return d


def _totais_sqlite(conn, comp_id: int) -> dict:
    um = lambda sql: conn.execute(sql, (comp_id,)).fetchone()[0]   # noqa: E731
    base = "FROM {t} x JOIN atendimento a ON a.id = x.atendimento_id WHERE a.competencia_id = ?"
    return {
        "pacientes": um("SELECT COUNT(*) FROM atendimento WHERE competencia_id = ?"),
        "cobrado": sum((Decimal(str(r[0])) for r in conn.execute(
            "SELECT valor_cobrado FROM atendimento WHERE competencia_id = ? AND valor_cobrado IS NOT NULL",
            (comp_id,))), Decimal("0")),
        "itens": sum((Decimal(str(r[0])) for r in conn.execute(
            "SELECT x.valor_cobrado " + base.format(t="item_cobrado"), (comp_id,))), Decimal("0")),
        "glosa": sum((Decimal(str(r[0])) for r in conn.execute(
            "SELECT x.valor_final " + base.format(t="decisao") + " AND x.decisao = 'glosar' AND x.orfa = 0",
            (comp_id,))), Decimal("0")),
        "decisoes": um("SELECT COUNT(*) " + base.format(t="decisao")),
        "apontamentos": um("SELECT COUNT(*) " + base.format(t="apontamento")),
        "extras": um("SELECT COUNT(*) " + base.format(t="item_extra")),
    }


def _totais_pg(s: Session, comp_id: int) -> dict:
    ids = select(Atendimento.id).where(Atendimento.competencia_id == comp_id)
    soma = lambda col, *cond: s.scalar(select(func.coalesce(func.sum(col), 0)).where(*cond))   # noqa: E731
    conta = lambda mod: s.scalar(select(func.count()).select_from(mod).where(mod.atendimento_id.in_(ids)))   # noqa: E731
    return {
        "pacientes": s.scalar(select(func.count()).select_from(Atendimento).where(Atendimento.competencia_id == comp_id)),
        "cobrado": Decimal(soma(Atendimento.valor_cobrado, Atendimento.competencia_id == comp_id)),
        "itens": Decimal(soma(ItemCobrado.valor_cobrado, ItemCobrado.atendimento_id.in_(ids))),
        "glosa": Decimal(soma(Decisao.valor_final, Decisao.atendimento_id.in_(ids), Decisao.decisao == "glosar",
                              Decisao.orfa.is_(False))),
        "decisoes": conta(Decisao),
        "apontamentos": conta(Apontamento),
        "extras": conta(ItemExtra),
    }


def importar(s: Session, caminho_sqlite: Path, por: str, contrato_id: str = "055041-2025",
             acesso_sqlite: Path | None = None, permitir_repetida: bool = False) -> Relatorio:
    """Importa tudo do SQLite de UM contrato (cadastrado a partir dos YAML se ainda não existir).
    contrato_id: pasta em parametros/contratos; o SQLite tem de dizer o mesmo em meta.contrato_id.
    acesso_sqlite: o acesso.db da organização nova; dele vêm os usuários e o registro (uma vez só).
    Não confirma a transação: quem chama faz commit (o script) ou rollback (testes)."""
    rel = Relatorio()
    din = _Dinheiro(rel)
    old = _ler(caminho_sqlite)
    try:
        versao_banco = old.execute("PRAGMA user_version").fetchone()[0]
        # 11 = 10 + recurso de glosa e % do IMR no fechamento (só acréscimos; Pedro, 11/12/2026). O web ainda não tem o
        # recurso: banco com recurso é recusado, para o recurso não sumir calado na passagem.
        if versao_banco not in (10, 11):
            raise ValueError(f"Esperava o esquema da migração 10 ou 11 e o banco está na {versao_banco}.")
        if versao_banco >= 11 and old.execute("SELECT COUNT(*) FROM recurso").fetchone()[0]:
            raise ValueError("O banco tem recurso de glosa, que o sistema web ainda não recebe. "
                             "A passagem deste contrato espera o recurso de glosa no sistema web.")

        meta = {r["chave"]: r["valor"] for r in _linhas(old, "SELECT chave, valor FROM meta")}
        gravado = meta.get("contrato_id")
        if gravado != contrato_id:
            raise ValueError(
                f"O banco {Path(caminho_sqlite).name} é do contrato {gravado}, não do {contrato_id}."
                if gravado else
                f"O banco {Path(caminho_sqlite).name} não diz de qual contrato é (meta.contrato_id). "
                "Rode antes scripts/organizar_bancos.py.")
        from nucleo.parametros import carregar as carregar_parametros, pasta_contrato
        numero = str(carregar_parametros(contrato_id).contrato["numero"])
        contrato = s.scalar(select(Contrato).where(Contrato.numero == numero)) \
            or contratos.carregar_de_yaml(s, por, pasta_contrato(contrato_id))
        versao_param = contratos.versao_atual(s, contrato.id)
        pacote_por_codigo = {p.codigo: p for p in contrato.pacotes}
        docs_contrato = {d.codigo for d in contrato.documentos}
        versao_regras_antiga = int(meta.get("versao_regras") or 0) or None

        # Dados do relatório do contrato (gravados no meta do SQLite)
        rel_contrato = {k.split(".", 1)[1]: v for k, v in meta.items() if k.startswith("relatorio.")}
        if rel_contrato:
            contrato.dados_relatorio = {**(contrato.dados_relatorio or {}), **rel_contrato}

        # Usuários (os do modo local, @modo.local, ficam de fora: só existem para desenvolvimento)
        fonte_acesso = _ler(acesso_sqlite) if acesso_sqlite else old
        for u in _linhas(fonte_acesso, "SELECT * FROM usuario ORDER BY email"):
            if u["email"].endswith("@modo.local") or s.scalar(select(Usuario).where(Usuario.email == u["email"])):
                continue
            s.add(Usuario(email=u["email"], nome=u["nome"], papel=u["papel"], ativo=bool(u["ativo"]),
                          criado_em=_momento(u["criado_em"]), criado_por=u["criado_por"] or SEM_AUTOR,
                          ultimo_acesso=_momento(u["ultimo_acesso"])))
            rel.usuarios += 1

        mapa_comp, mapa_at = {}, {}
        for c in _linhas(old, "SELECT * FROM competencia ORDER BY ano, mes, id"):
            ja = s.scalar(select(Competencia).where(
                Competencia.contrato_id == contrato.id, Competencia.mes == c["mes"], Competencia.ano == c["ano"],
                Competencia.arquivo_importado.is_not_distinct_from(c["arquivo_importado"])))
            if ja and not permitir_repetida:
                raise ValueError(f"A competência {c['rotulo']} ({c['arquivo_importado']}) já foi importada no contrato "
                                 f"{numero}. Para importar de novo de propósito, use --permitir-repetida.")
            antes = _totais_sqlite(old, c["id"])
            comp = Competencia(
                contrato_id=contrato.id, mes=c["mes"], ano=c["ano"], rotulo=c["rotulo"], status="aberta",
                reclamacoes_ouvidoria=c["reclamacoes_ouvidoria"] or 0, data_recebimento=_data(c["data_recebimento"]),
                arquivo_importado=c["arquivo_importado"],
                total_declarado=din(c["total_declarado"], f"{c['rotulo']} total declarado"),
                dados_sei={k: c[k] for k in CAMPOS_SEI if c.get(k)},
                criado_em=_momento(c["criado_em"]), criado_por=c.get("importada_por") or SEM_AUTOR,
                validada_em=_momento(c.get("validada_em")))
            s.add(comp)
            s.flush()
            mapa_comp[c["id"]] = comp
            data_ref = date(c["ano"], c["mes"], 1)
            for p in contrato.pacotes:   # preço aplicado na competência (3.1)
                for it in p.itens:
                    preco = _preco_vigente(it.precos, data_ref)
                    s.add(PrecoAplicado(competencia_id=comp.id, pacote_codigo=p.codigo, sigtap=it.sigtap, valor=preco))

            for a in _linhas(old, "SELECT * FROM atendimento WHERE competencia_id=? ORDER BY ordem, id", (c["id"],)):
                onde = f"{c['rotulo']} nº {a['ordem']}"
                at = Atendimento(
                    competencia_id=comp.id, pacote_id=pacote_por_codigo[a["pacote_id"]].id, ordem=a["ordem"],
                    nome=a["nome"], chave_sisreg=a["chave_sisreg"], aih_planilha=a["aih_planilha"],
                    data_nascimento=_data(a["data_nascimento"]), valor_aih=din(a["valor_aih"], f"{onde} valor AIH"),
                    sigtap_importado=a["sigtap_importado"], procedimento_importado=a["procedimento_importado"],
                    valor_cobrado=din(a["valor_cobrado"], f"{onde} valor cobrado"),
                    data_autorizacao=_data(a["data_autorizacao"]), data_encaminhamento=_data(a["data_encaminhamento"]),
                    data_consulta_pre=_data(a["data_consulta_pre"]), data_admissao=_data(a["data_admissao"]),
                    data_alta=_data(a["data_alta"]), data_resultado_ap=_data(a["data_resultado_ap"]),
                    data_consulta_pos_1=_data(a["data_consulta_pos_1"]),
                    data_consulta_pos_2=_data(a["data_consulta_pos_2"]),
                    houve_complicacao=bool(a["houve_complicacao"]), houve_obito=bool(a["houve_obito"]),
                    risco_cardiologista=bool(a["risco_cardiologista"]), risco_indicou_uti=bool(a["risco_indicou_uti"]),
                    justificativa_alta_precoce=a["justificativa_alta_precoce"], itens_declarados=a["itens_declarados"],
                    correcoes={k: v for k, v in _json(a["correcoes"], {}).items() if k != "lateralidade"},
                    # o lado operado sai do JSON de correções (SQLite congelado) para a coluna própria (v3, 3.2)
                    lateralidade=(_json(a["correcoes"], {}) or {}).get("lateralidade"),
                    observacao_base=a.get("observacao_base"),
                    observacao_rascunho=a["observacao_rascunho"], observacao_final=a["observacao_final"],
                    status=a["status"], versao_regras=versao_regras_antiga,
                    versao_parametros_id=versao_param.id if versao_param else None)
                s.add(at)
                s.flush()
                mapa_at[a["id"]] = at
                _filhos(s, old, a["id"], at.id, onde, din, docs_contrato, rel)

            for e in _linhas(old, "SELECT * FROM evento_competencia WHERE competencia_id=? ORDER BY id", (c["id"],)):
                s.add(EventoCompetencia(competencia_id=comp.id, tipo=e["tipo"], justificativa=e["justificativa"],
                                        em=_momento(e["em"]), por=e.get("por") or SEM_AUTOR))
            s.add(EventoCompetencia(competencia_id=comp.id, tipo="importacao", por=por,
                                    justificativa=f"Importada do sistema anterior ({Path(caminho_sqlite).name})"))
            s.flush()
            if rel.mais_de_duas_casas:
                continue   # vai parar no fim com a lista completa; os totais não batem por causa do corte
            depois = _totais_pg(s, comp.id)
            if antes != depois:
                raise ImportacaoDivergente(f"Competência {c['rotulo']}: SQLite {antes} × PostgreSQL {depois}")
            if c["status"] != "aberta":
                comp.status = c["status"]   # fechada só depois dos pacientes gravados
                s.flush()
            rel.competencias.append({"rotulo": c["rotulo"], "status": c["status"], **depois})

        if rel.mais_de_duas_casas:
            raise ValoresComMaisDeDuasCasas(rel.mais_de_duas_casas)
        if acesso_sqlite:
            _registro_do_acesso(s, fonte_acesso, contrato, contrato_id)
        else:
            for r in _linhas(old, "SELECT * FROM registro ORDER BY id"):
                s.add(Registro(em=_momento(r["em"]), por=r["por"] or SEM_AUTOR, acao=r["acao"],
                               contrato_id=contrato.id,
                               competencia_id=mapa_comp[r["competencia_id"]].id if r["competencia_id"] in mapa_comp
                               else None,
                               atendimento_id=mapa_at[r["atendimento_id"]].id if r["atendimento_id"] in mapa_at
                               else None,
                               detalhe=r["detalhe"]))
        s.add(Registro(por=por, acao="importou_sistema_anterior", contrato_id=contrato.id,
                       detalhe=f"{len(rel.competencias)} competência(s) de {Path(caminho_sqlite).name}"))
        s.flush()
        return rel
    finally:
        old.close()
        if acesso_sqlite and "fonte_acesso" in locals() and fonte_acesso is not old:
            fonte_acesso.close()


def _registro_do_acesso(s: Session, ac, contrato: Contrato, contrato_id: str) -> None:
    """Registro do acesso.db: as ações deste contrato (o detalhe começa com o contrato) e as gerais (entradas,
    usuários), estas uma vez só: importar o segundo contrato não as repete."""
    for r in _linhas(ac, "SELECT * FROM registro ORDER BY em, id"):
        detalhe = r["detalhe"] or ""
        do_contrato = detalhe.startswith(contrato_id)
        if not do_contrato and r["acao"] not in ("entrou", "acesso_negado", "adicionou_usuario", "alterou_usuario"):
            continue   # ação de outro contrato: entra na importação dele
        em = _momento(r["em"])
        if not do_contrato and s.scalar(select(Registro).where(
                Registro.em == em, Registro.acao == r["acao"], Registro.por == (r["por"] or SEM_AUTOR),
                Registro.detalhe.is_not_distinct_from(r["detalhe"]))):
            continue
        s.add(Registro(em=em, por=r["por"] or SEM_AUTOR, acao=r["acao"],
                       contrato_id=contrato.id if do_contrato else None, detalhe=r["detalhe"]))


def _preco_vigente(precos: list[PrecoItem], data_ref: date) -> Decimal:
    vigentes = [p for p in precos if p.inicio <= data_ref and (p.fim is None or data_ref <= p.fim)]
    if vigentes:
        return max(vigentes, key=lambda p: p.inicio).valor
    return min(precos, key=lambda p: p.inicio).valor   # competência anterior ao 1º preço (como no sistema atual)


def _filhos(s: Session, old, id_antigo: int, at_id: int, onde: str, din, docs_contrato: set, rel: Relatorio) -> None:
    for x in _linhas(old, "SELECT * FROM item_cobrado WHERE atendimento_id=? ORDER BY sigtap", (id_antigo,)):
        s.add(ItemCobrado(atendimento_id=at_id, sigtap=x["sigtap"], qtd_cobrada=x["qtd_cobrada"],
                          valor_cobrado=din(x["valor_cobrado"], f"{onde} item {x['sigtap']}"),
                          documentos=_json(x.get("documentos"), None)))
    for x in _linhas(old, "SELECT * FROM item_extra WHERE atendimento_id=? ORDER BY id", (id_antigo,)):
        s.add(ItemExtra(atendimento_id=at_id, tipo=x["tipo"], sigtap=x["sigtap"], qtd=x["qtd"],
                        valor_cobrado=din(x["valor_cobrado"], f"{onde} extra {x['tipo']}"),
                        tem_justificativa=bool(x["tem_justificativa"]), data_exame_previo=_data(x["data_exame_previo"]),
                        data_exame=_data(x["data_exame"])))
    for x in _linhas(old, "SELECT * FROM verificacao_documento WHERE atendimento_id=? ORDER BY documento_id",
                     (id_antigo,)):
        if x["documento_id"] not in docs_contrato:
            rel.documentos_fora_do_contrato[x["documento_id"]] = rel.documentos_fora_do_contrato.get(x["documento_id"], 0) + 1
            continue
        s.add(VerificacaoDocumento(atendimento_id=at_id, documento_codigo=x["documento_id"], status=x["status"],
                                   data_documento=_data(x["data_documento"]),
                                   motivo_irregularidade=x["motivo_irregularidade"], observacao=x["observacao"]))
    for x in _linhas(old, "SELECT * FROM apontamento WHERE atendimento_id=? ORDER BY id", (id_antigo,)):
        s.add(Apontamento(atendimento_id=at_id, chave=x["chave"], regra=x["regra"], efeito=x["efeito"],
                          item_sigtap=x["item_sigtap"], qtd=x["qtd"] or 0,
                          valor_em_risco=din(x["valor_em_risco"] or 0, f"{onde} apontamento {x['chave']}"),
                          mensagem=x["mensagem"], clausula=x["clausula"], docs=_json(x["docs"], []),
                          criado_em=_momento(x["criado_em"])))
    for x in _linhas(old, "SELECT * FROM decisao WHERE atendimento_id=? ORDER BY id", (id_antigo,)):
        if x["decisao"] not in ("glosar", "aceitar"):
            raise ValueError(f"{onde}: decisão '{x['decisao']}' não existe mais no sistema (dúvida 23).")
        autor = x.get("decidido_por") or SEM_AUTOR
        valor = din(x["valor_final"] or 0, f"{onde} decisão {x['chave_apontamento']}")
        s.add(Decisao(atendimento_id=at_id, chave_apontamento=x["chave_apontamento"], regra=x["regra"],
                      decisao=x["decisao"], item_sigtap=x["item_sigtap"], qtd=x["qtd"] or 0, valor_final=valor,
                      valor_proposto=din(x.get("valor_proposto"), f"{onde} proposta {x['chave_apontamento']}"),
                      qtd_proposta=x.get("qtd_proposta"), justificativa=x["justificativa"], orfa=bool(x["orfa"]),
                      desatualizada=bool(x.get("desatualizada")), decidido_em=_momento(x["decidido_em"]),
                      decidido_por=autor))
        s.add(DecisaoHistorico(atendimento_id=at_id, chave_apontamento=x["chave_apontamento"], acao="importada",
                               decisao=x["decisao"], valor_final=valor, justificativa=x["justificativa"],
                               em=_momento(x["decidido_em"]), por=autor))
