"""Orquestração entre banco, regras, decisões e saídas.

As telas chamam só estas funções; assim a regra de negócio não fica
espalhada no Streamlit.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from . import acesso
from . import imr as imr_mod
from . import observacao
from . import banco
from .banco import agora, linha, linhas
from .calculo import Caso, Resultado, consolidar, itens_previstos, itens_realizados, montar_caso
from .parametros import Parametros
from .regras import DECISAO_PROPOSTA, Apontamento, Contexto, aplicar_regras

STATUS_ATEND = {
    "nao_iniciado": "Não iniciado",
    "em_conferencia": "Em conferência",
    "conferido": "Conferido",
    "com_pendencia": "Com pendência",
}


def data_ref(comp: dict) -> date:
    return date(int(comp["ano"]), int(comp["mes"]), 1)


# ------------------------------------------------------------------ leitura

def competencia(conn, comp_id: int) -> dict | None:
    return linha(conn, "SELECT * FROM competencia WHERE id=?", (comp_id,))


def atendimentos(conn, comp_id: int) -> list[dict]:
    return linhas(conn, "SELECT * FROM atendimento WHERE competencia_id=? ORDER BY ordem", (comp_id,))


def carregar_caso(conn, at_id: int, p: Parametros, at_row: dict | None = None, comp: dict | None = None) -> Caso:
    at = at_row or linha(conn, "SELECT * FROM atendimento WHERE id=?", (at_id,))
    comp = comp or competencia(conn, at["competencia_id"])
    docs = linhas(conn, "SELECT * FROM verificacao_documento WHERE atendimento_id=?", (at_id,))
    cob = linhas(conn, "SELECT * FROM item_cobrado WHERE atendimento_id=?", (at_id,))
    extras = linhas(conn, "SELECT * FROM item_extra WHERE atendimento_id=?", (at_id,))
    return montar_caso(at, p.pacotes[at["pacote_id"]], docs, cob, extras, data_ref(comp))


def casos(conn, comp_id: int, p: Parametros) -> list[Caso]:
    comp = competencia(conn, comp_id)
    return [carregar_caso(conn, a["id"], p, a, comp) for a in atendimentos(conn, comp_id)]


def historico(conn) -> list[dict]:
    return linhas(conn, "SELECT a.id, a.nome, a.chave_sisreg, a.aih_planilha, a.correcoes, c.rotulo"
                        " FROM atendimento a JOIN competencia c ON c.id=a.competencia_id")


def _historico_efetivo(conn) -> list[dict]:
    out = []
    for h in historico(conn):
        corr = json.loads(h.get("correcoes") or "{}")
        h["chave_sisreg"] = corr.get("chave_sisreg") or h["chave_sisreg"]
        h["aih_planilha"] = corr.get("aih_planilha") or h["aih_planilha"]
        out.append(h)
    return out


def apontamentos(conn, at_id: int) -> list[dict]:
    return linhas(conn, "SELECT * FROM apontamento WHERE atendimento_id=? ORDER BY regra, id", (at_id,))


def decisoes(conn, at_id: int) -> dict[str, dict]:
    return {d["chave_apontamento"]: d
            for d in linhas(conn, "SELECT * FROM decisao WHERE atendimento_id=?", (at_id,))}


def _ap_de_linha(r: dict) -> Apontamento:
    det = r["chave"].split("|", 2)[2] if r["chave"].count("|") >= 2 else ""
    return Apontamento(regra=r["regra"], efeito=r["efeito"], mensagem=r["mensagem"], clausula=r["clausula"] or "",
                       item_sigtap=r["item_sigtap"], qtd=r["qtd"] or 0, valor_em_risco=r["valor_em_risco"] or 0,
                       detalhe=det, docs=json.loads(r["docs"] or "[]"))


# ------------------------------------------------------------------ trava de competência fechada

class CompetenciaFechada(ValueError):
    """Tentativa de alterar uma competência fechada (plano C4)."""


def exigir_aberta(conn, comp_id: int) -> None:
    c = competencia(conn, comp_id)
    if c and c["status"] == "fechada":
        raise CompetenciaFechada(f"A competência {c['rotulo']} está fechada. Reabra-a para alterar.")


def _exigir_aberta_do_atendimento(conn, at_id: int) -> None:
    r = linha(conn, "SELECT competencia_id FROM atendimento WHERE id=?", (at_id,))
    if r:
        exigir_aberta(conn, r["competencia_id"])


def esta_fechada(comp: dict | None) -> bool:
    return bool(comp) and comp["status"] == "fechada"


def eventos_competencia(conn, comp_id: int) -> list[dict]:
    return linhas(conn, "SELECT * FROM evento_competencia WHERE competencia_id=? ORDER BY id", (comp_id,))


def fechar_competencia(conn, comp_id: int, por: str | None = None, p: Parametros | None = None):
    """Fecha a competência, registra o evento e faz backup. Devolve o caminho do backup (ou None).
    por: e-mail de quem fez (None = rotina interna/testes).
    p: com os parâmetros, grava o % do IMR e o aprovado aplicados (base do recurso de glosa; Pedro, 11/12/2026)."""
    exigir_aberta(conn, comp_id)
    imr_pct = aprovado = None
    if p is not None:
        ls = analise(conn, comp_id, p)
        r = calcular_imr(conn, comp_id, p, ls)
        imr_pct, aprovado = r.percentual, round(r.aprovado, 2)
    with conn:
        conn.execute("UPDATE competencia SET status='fechada', imr_percentual_fechamento=?, aprovado_fechamento=?"
                     " WHERE id=?", (imr_pct, aprovado, comp_id))
        conn.execute("INSERT INTO evento_competencia (competencia_id, tipo, justificativa, em, por) VALUES (?,?,?,?,?)",
                     (comp_id, "fechamento", None, agora(), acesso.normalizar_email(por) or None))
    acesso.registrar(conn, por, "fechou_competencia", competencia_id=comp_id)
    c = competencia(conn, comp_id)
    return banco.backup(conn, sufixo=f"_{c['rotulo'].replace('/', '-')}_fechada")


def reabrir_competencia(conn, comp_id: int, justificativa: str, por: str | None = None) -> None:
    if not (justificativa or "").strip():
        raise ValueError("Informe por que a competência está sendo reaberta.")
    if linha(conn, "SELECT id FROM recurso WHERE competencia_id=?", (comp_id,)):
        # o recurso parte da conta regular fechada: reabrir mudaria a base dele por baixo
        raise ValueError("A competência tem recurso de glosa e não pode ser reaberta.")
    with conn:
        cur = conn.execute("UPDATE competencia SET status='em_analise' WHERE id=? AND status='fechada'", (comp_id,))
        if cur.rowcount == 0:   # não estava fechada: nada a reabrir, sem evento (revisão v6, 3.5)
            raise ValueError("A competência não está fechada.")
        conn.execute("INSERT INTO evento_competencia (competencia_id, tipo, justificativa, em, por) VALUES (?,?,?,?,?)",
                     (comp_id, "reabertura", justificativa.strip(), agora(), acesso.normalizar_email(por) or None))
    acesso.registrar(conn, por, "reabriu_competencia", competencia_id=comp_id, detalhe=justificativa.strip())


def salvar_dados_competencia(conn, comp_id: int, processo_sei: str | None, data_recebimento: str | None,
                             reclamacoes: int) -> None:
    exigir_aberta(conn, comp_id)
    with conn:
        conn.execute("UPDATE competencia SET processo_sei=?, data_recebimento=?, reclamacoes_ouvidoria=? WHERE id=?",
                     (processo_sei, data_recebimento, int(reclamacoes or 0), comp_id))


# ------------------------------------------------------------------ relatório analítico

def dados_relatorio_contrato(conn, p: Parametros) -> dict:
    """Dados do contrato para o relatório: o que o auditor cadastrou, senão o que dá para tirar do contrato."""
    from .relatorio import CAMPOS_CONTRATO, padroes_contrato
    out = {k: v for k, v in padroes_contrato(p).items() if k in CAMPOS_CONTRATO}
    for chave, valor in conn.execute("SELECT chave, valor FROM meta WHERE chave LIKE 'relatorio.%'").fetchall():
        out[chave.split(".", 1)[1]] = valor
    return out


def salvar_dados_relatorio_contrato(conn, valores: dict) -> None:
    from .relatorio import CAMPOS_CONTRATO
    with conn:
        for k, v in valores.items():
            if k in CAMPOS_CONTRATO:
                conn.execute("INSERT INTO meta (chave, valor) VALUES (?, ?) "
                             "ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor", (f"relatorio.{k}", (v or "").strip()))


def salvar_dados_relatorio_competencia(conn, comp_id: int, valores: dict) -> None:
    """Números SEI do relatório. Não mexe na auditoria, então vale até com a competência fechada."""
    from .relatorio import CAMPOS_COMPETENCIA
    campos = {k: (v or "").strip() or None for k, v in valores.items() if k in CAMPOS_COMPETENCIA}
    if not campos:
        return
    with conn:
        conn.execute(f"UPDATE competencia SET {', '.join(f'{k}=?' for k in campos)} WHERE id=?",
                     (*campos.values(), comp_id))


# Pontos para esclarecimento do item 5 (Otorrino; Pedro, 14/12/2026): texto livre por competência, na tabela meta
# (sem migração: o banco dos auditores não muda). Prefixo próprio, fora do "relatorio.%" dos dados do contrato.
PREFIXO_PONTOS = "pontos_esclarecimento."


def pontos_esclarecimento(conn, comp_id: int) -> str:
    r = conn.execute("SELECT valor FROM meta WHERE chave=?", (f"{PREFIXO_PONTOS}{int(comp_id)}",)).fetchone()
    return (r[0] if r else "") or ""


def salvar_pontos_esclarecimento(conn, comp_id: int, texto: str | None) -> None:
    """Texto do relatório, não da auditoria: vale até com a competência fechada (como os números SEI)."""
    with conn:
        conn.execute("INSERT INTO meta (chave, valor) VALUES (?, ?) "
                     "ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor",
                     (f"{PREFIXO_PONTOS}{int(comp_id)}", (texto or "").strip()))


def pontos_da_competencia_anterior(conn, comp_id: int) -> tuple[str, str] | None:
    """(rótulo, texto) da competência anterior mais recente com pontos escritos, para o botão "Copiar da
    competência anterior"; None se não houver."""
    atual = competencia(conn, comp_id)
    for c in linhas(conn, "SELECT id, mes, ano, rotulo FROM competencia WHERE (ano * 12 + mes) < ? "
                          "ORDER BY ano DESC, mes DESC, id DESC", (int(atual["ano"]) * 12 + int(atual["mes"]),)):
        texto = pontos_esclarecimento(conn, c["id"])
        if texto.strip():
            return c["rotulo"] or f"{int(c['mes']):02d}/{c['ano']}", texto
    return None


# ------------------------------------------------------------------ escrita

def salvar_atendimento(conn, at_id: int, campos: dict) -> None:
    _exigir_aberta_do_atendimento(conn, at_id)
    if not campos:
        return
    sets = ", ".join(f"{k}=?" for k in campos)
    with conn:
        conn.execute(f"UPDATE atendimento SET {sets} WHERE id=?", (*campos.values(), at_id))


def consultas_justificaveis(p: Parametros) -> list[str]:
    """Consultas que podem ser marcadas "não compareceu ou recusou, com justificativa" (IMR 3 por consultas pós,
    058167/2026, nota ** da cl. 7.1.3)."""
    cfg = p.imr.get(3) or {}
    return (cfg.get("documentos") or ["consulta_pos_1", "consulta_pos_2"]) if cfg.get("base") == "consultas_pos" else []


def justificativas_faltando(p: Parametros, docs: dict[str, dict]) -> list[str]:
    """Consultas marcadas "não compareceu" sem o texto da justificativa (Pedro, 26/11/2026; revisão v6, 1.5): a
    consulta sai do IMR 3, então o motivo precisa ficar registrado."""
    return [p.documentos[d].nome if d in p.documentos else d for d in consultas_justificaveis(p)
            if (docs.get(d) or {}).get("status") == "nao_se_aplica" and not ((docs[d].get("observacao") or "").strip())]


def salvar_documentos(conn, at_id: int, docs: dict[str, dict]) -> None:
    _exigir_aberta_do_atendimento(conn, at_id)
    with conn:
        for doc_id, d in docs.items():
            conn.execute(
                "INSERT INTO verificacao_documento (atendimento_id, documento_id, status, data_documento,"
                " motivo_irregularidade, observacao) VALUES (?,?,?,?,?,?)"
                " ON CONFLICT(atendimento_id, documento_id) DO UPDATE SET status=excluded.status,"
                " data_documento=excluded.data_documento, motivo_irregularidade=excluded.motivo_irregularidade,"
                " observacao=excluded.observacao",
                (at_id, doc_id, d.get("status"), d.get("data_documento"), d.get("motivo_irregularidade"),
                 d.get("observacao")),
            )


def salvar_cobrados(conn, at_id: int, cobrados: dict[str, int], valores: dict[str, float],
                    documentos: dict[str, list[str]] | None = None) -> None:
    """documentos: sigtap -> documentos cobrados (ex.: quais consultas). Ausente = deduzir da planilha."""
    _exigir_aberta_do_atendimento(conn, at_id)
    with conn:
        conn.execute("DELETE FROM item_cobrado WHERE atendimento_id=?", (at_id,))
        for sig, q in cobrados.items():
            if q:
                docs = (documentos or {}).get(sig)
                conn.execute("INSERT INTO item_cobrado (atendimento_id, sigtap, qtd_cobrada, valor_cobrado, documentos)"
                             " VALUES (?,?,?,?,?)", (at_id, sig, int(q), round(int(q) * valores.get(sig, 0), 2),
                                                    json.dumps(docs) if docs is not None else None))


def salvar_extras(conn, at_id: int, extras: list[dict]) -> None:
    """Grava os extras mantendo o id de cada um (plano C2).

    O id entra na chave dos apontamentos dos extras; apagar e reinserir trocava
    o id e deixava órfãs as decisões a cada "Salvar". Agora: extra com id
    conhecido é atualizado, sem id é inserido, e só os que saíram da lista são apagados.
    """
    _exigir_aberta_do_atendimento(conn, at_id)
    existentes = {r["id"] for r in linhas(conn, "SELECT id FROM item_extra WHERE atendimento_id=?", (at_id,))}
    mantidos = set()
    with conn:
        for e in extras:
            if not e.get("tipo"):
                continue
            valores = (e["tipo"], e.get("sigtap"), int(e.get("qtd") or 1), float(e.get("valor_cobrado") or 0),
                       int(bool(e.get("tem_justificativa"))), e.get("data_exame_previo"), e.get("data_exame"))
            if e.get("id") in existentes:
                conn.execute("UPDATE item_extra SET tipo=?, sigtap=?, qtd=?, valor_cobrado=?, tem_justificativa=?,"
                             " data_exame_previo=?, data_exame=? WHERE id=?", (*valores, e["id"]))
                mantidos.add(e["id"])
            else:
                conn.execute("INSERT INTO item_extra (atendimento_id, tipo, sigtap, qtd, valor_cobrado,"
                             " tem_justificativa, data_exame_previo, data_exame) VALUES (?,?,?,?,?,?,?,?)",
                             (at_id, *valores))
        for removido in existentes - mantidos:
            conn.execute("DELETE FROM item_extra WHERE id=?", (removido,))


def validar_atendimento(conn, at_id: int, p: Parametros, hist: list[dict] | None = None,
                        hoje: date | None = None) -> list[Apontamento]:
    """Roda as regras, recria os apontamentos e marca decisões órfãs."""
    _exigir_aberta_do_atendimento(conn, at_id)
    caso = carregar_caso(conn, at_id, p)
    ctx = Contexto(p=p, hoje=hoje or date.today(), historico=hist if hist is not None else _historico_efetivo(conn))
    aps = aplicar_regras(caso, ctx)
    chaves = {a.chave for a in aps}
    with conn:
        conn.execute("DELETE FROM apontamento WHERE atendimento_id=?", (at_id,))
        for a in aps:
            conn.execute(
                "INSERT OR REPLACE INTO apontamento (atendimento_id, chave, regra, efeito, item_sigtap, qtd,"
                " valor_em_risco, mensagem, clausula, docs, criado_em) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (at_id, a.chave, a.regra, a.efeito, a.item_sigtap, a.qtd, a.valor_em_risco, a.mensagem,
                 a.clausula, json.dumps(a.docs), agora()),
            )
        # Decisões nunca são apagadas em silêncio: as que perderam o apontamento viram "órfãs",
        # e as cujo apontamento mudou de valor ou quantidade viram "desatualizadas" (voltam a ser pendentes).
        por_chave = {a.chave: a for a in aps}
        for d in linhas(conn, "SELECT id, chave_apontamento, valor_proposto, qtd_proposta FROM decisao"
                              " WHERE atendimento_id=?", (at_id,)):
            a = por_chave.get(d["chave_apontamento"])
            if a is None:
                conn.execute("UPDATE decisao SET orfa=1 WHERE id=?", (d["id"],))
            elif d["valor_proposto"] is None:
                # decisão anterior à migração: adota o valor atual como referência
                conn.execute("UPDATE decisao SET orfa=0, desatualizada=0, valor_proposto=?, qtd_proposta=?"
                             " WHERE id=?", (a.valor_em_risco, a.qtd, d["id"]))
            else:
                mudou = abs(float(d["valor_proposto"]) - float(a.valor_em_risco or 0)) > 0.005 \
                    or int(d["qtd_proposta"] or 0) != int(a.qtd or 0)
                conn.execute("UPDATE decisao SET orfa=0, desatualizada=? WHERE id=?", (int(mudou), d["id"]))
        decs = decisoes(conn, at_id)
        rascunho = observacao.gerar(caso, aps, decs, p)
        conn.execute("UPDATE atendimento SET observacao_rascunho=? WHERE id=?", (rascunho, at_id))
    return aps


# Suba este número sempre que uma mudança nas regras, no cálculo ou nas frases alterar o resultado
# de pacientes já conferidos. 2 = consultas comparadas com o próprio documento (09/11/2026).
# 3 = R12/R14 só glosam consulta cobrada; alerta R08 "soma_itens" sem falso positivo; decisão
#     desatualizada não soma (plano geral 1.2 a 1.4, 11/11/2026).
# 4 = vários contratos: regras lidas dos parâmetros de cada contrato; R27 (cirurgia fora da competência, todos os
#     contratos), R26/R28 (unilateral / nenhum lado, vascular); R15 com prazo dos exames (13/11/2026).
# 5 = revisão v3: R22 bloqueia data da descrição cirúrgica impossível ou ausente (a R27 não glosa com ela);
#     cláusulas de cada contrato (sem texto do HUEB no vascular); SIGTAP da consulta/OCI por pacote (16/11/2026).
# 6 = admissão vazia: as datas impossíveis (R22) e os prazos R13/R15 usam a autorização do SISREG (16/11/2026).
# 7 = R22 volta a não olhar a data da descrição cirúrgica (como antes da v3); a R27 continua sem glosar descrição
#     incoerente com admissão/alta (Pedro, 16/11/2026).
# 8 = contrato 058167/2026 (ginecologia): R13 com um prazo por consulta pós, prazos em dias úteis
#     (parametros/feriados.yaml), R15 com a cirurgia contada da liberação do risco, IMR 3 por consultas pós
#     (24/11/2026). Os outros contratos não mudam de resultado (gabaritos).
# 9 = revisão v4 (24/11/2026): R14 compara a consulta pré com a data da cirurgia da descrição cirúrgica (sem ela, a
#     admissão; nunca a autorização); feriados.yaml na assinatura dos parâmetros.
# 10 = R29 (consulta pré antes da autorização do SISREG, só alerta, todos os contratos); R03 sem idade mínima não
#     avalia; importador do São Mateus (TSH e T4 como exame extra). Pedro, 26/11/2026.
# 11 = revisão v6 (26/11/2026): R30 (extra acima do teto do contrato: telas do São Mateus Cirurgia Geral, TSH/T4
#     do São Mateus Cabeça e Pescoço até R$ 20,56); a importação deixa no pacote o que passa do teto (R08). Data da
#     cirurgia única (descrição cirúrgica → admissão) em R02, R03 (idade), R13, R15 e IMR 1; sem as duas, os prazos
#     contam da autorização e dizem isso no texto (v6, 1.1 e 1.4). R27 com data da descrição incoerente vira
#     alerta, sem glosa (v6, 1.7).
# 12 = AIH ausente ou irregular sem glosa total (R23 vira observação; entendimento institucional, Documento SEI
#     nº 206112288; Pedro, 04/12/2026) e entra no item 4 do relatório analítico.
# 13 = descrição cirúrgica irregular não define a data da cirurgia: glosa só o item da cirurgia (R06), sem glosa
#     total pela R27, e os prazos contam da admissão (Pedro, 11/12/2026).
# 14 = AIH ausente volta a dar glosa total (R23); a irregular (inconsistente) segue sem glosa, na observação e no
#     item 4 do relatório analítico (Pedro, 14/12/2026).
VERSAO_REGRAS = 14


def assinatura_regras(p: Parametros) -> str:
    """Versão do código de regras + conteúdo dos parâmetros (YAML). Mudou qualquer um, revalida (plano geral 1.10)."""
    # getattr: um Streamlit já aberto pode ter em cache Parametros de antes deste campo existir
    return f"{VERSAO_REGRAS}:{getattr(p, 'assinatura', '')}"


def atualizar_regras(conn, p: Parametros) -> int:
    """Se as regras ou os parâmetros mudaram desde a última gravação, refaz apontamentos e rascunhos dos
    pacientes já conferidos nas competências não fechadas. Decisões ficam; as que perderem o apontamento
    viram órfãs e as que mudarem de valor ficam desatualizadas, para o auditor revisar.
    Devolve quantos pacientes foram refeitos."""
    versao = linha(conn, "SELECT valor FROM meta WHERE chave='versao_regras'")
    assinatura = linha(conn, "SELECT valor FROM meta WHERE chave='assinatura_regras'")
    if versao and int(versao["valor"]) > VERSAO_REGRAS:
        return 0   # banco já gravado por código mais novo: não rebaixa
    if versao and int(versao["valor"]) == VERSAO_REGRAS and assinatura and assinatura["valor"] == assinatura_regras(p):
        return 0
    hist = _historico_efetivo(conn)
    alvos = linhas(conn, "SELECT a.id FROM atendimento a JOIN competencia c ON c.id=a.competencia_id"
                         " WHERE c.status <> 'fechada' AND a.status <> 'nao_iniciado'")
    for a in alvos:
        validar_atendimento(conn, a["id"], p, hist)
    with conn:
        conn.execute("INSERT OR REPLACE INTO meta (chave, valor) VALUES ('versao_regras', ?)", (str(VERSAO_REGRAS),))
        conn.execute("INSERT OR REPLACE INTO meta (chave, valor) VALUES ('assinatura_regras', ?)",
                     (assinatura_regras(p),))
    return len(alvos)


def validar_competencia(conn, comp_id: int, p: Parametros, hoje: date | None = None) -> int:
    exigir_aberta(conn, comp_id)
    hist = _historico_efetivo(conn)
    total = 0
    for a in atendimentos(conn, comp_id):
        total += len(validar_atendimento(conn, a["id"], p, hist, hoje))
    with conn:
        conn.execute("UPDATE competencia SET status='em_analise' WHERE id=? AND status='aberta'", (comp_id,))
        conn.execute("UPDATE competencia SET validada_em=? WHERE id=?", (agora(), comp_id))   # plano M8
    return total


def decisao_vigente(d: dict | None) -> bool:
    """Decisão que resolve o apontamento: existe, não é órfã e não ficou desatualizada."""
    return bool(d) and not d.get("orfa") and not d.get("desatualizada")


def revalidar_duplicados(conn, at_id: int, valores_antes: set, p: Parametros, hoje: date | None = None) -> list[int]:
    """Revalida os outros pacientes com a mesma chave SISREG ou AIH deste, antes ou depois da correção
    (plano M5), para o alerta de duplicidade aparecer ou sumir dos dois lados. Competências fechadas ficam como estão."""
    hist = _historico_efetivo(conn)
    atual = next((h for h in hist if h["id"] == at_id), None)
    valores = {v for v in valores_antes if v}
    if atual:
        valores |= {v for v in (atual["chave_sisreg"], atual["aih_planilha"]) if v}
    revalidados = []
    for h in hist:
        if h["id"] == at_id or not ({h["chave_sisreg"], h["aih_planilha"]} & valores):
            continue
        try:
            validar_atendimento(conn, h["id"], p, hist, hoje)
            revalidados.append(h["id"])
        except CompetenciaFechada:
            pass
    return revalidados


def total_cobrado_atendimento(conn, at_id: int) -> float:
    r = linha(conn, "SELECT a.valor_cobrado + COALESCE((SELECT SUM(valor_cobrado) FROM item_extra e"
                    " WHERE e.atendimento_id = a.id), 0) AS t FROM atendimento a WHERE a.id=?", (at_id,))
    return round(float(r["t"] or 0), 2) if r else 0.0


def limite_da_decisao(conn, at_id: int, ap: dict) -> float:
    """Maior valor que se pode glosar num apontamento (plano M2): o valor em risco;
    em alertas, que não têm valor próprio, o total cobrado do paciente."""
    return float(ap["valor_em_risco"]) if ap["valor_em_risco"] else total_cobrado_atendimento(conn, at_id)


def precisa_justificativa(efeito: str, decisao: str) -> bool:
    return DECISAO_PROPOSTA.get(efeito) != decisao


# Decisões possíveis. "sobrestar" saiu do sistema (dúvida 23, Pedro 11/11/2026); o banco ainda aceita o valor
# porque o esquema do SQLite está congelado na migração 10, mas o serviço recusa.
DECISOES = ("glosar", "aceitar")


def _preparar_decisao(conn, at_id: int, ap: dict, decisao: str, valor_final: float | None,
                      justificativa: str | None, por: str | None) -> tuple:
    """Confere a decisão sem gravar nada e devolve os valores do INSERT. Levanta ValueError se for inválida."""
    if decisao not in DECISOES:
        raise ValueError(f"Decisão inválida: {decisao!r}. Use glosar ou aceitar.")
    if ap["efeito"] == "bloqueio":
        raise ValueError("Bloqueios não são decididos: corrija o dado.")
    if precisa_justificativa(ap["efeito"], decisao) and not (justificativa or "").strip():
        raise ValueError("Justificativa obrigatória quando a decisão contraria o efeito proposto.")
    if decisao == "aceitar":
        valor_final = 0.0
    elif ap["efeito"] == "glosa_total" or valor_final is None:
        valor_final = ap["valor_em_risco"]           # glosa total fica travada no total cobrado (plano M2)
    else:
        teto = limite_da_decisao(conn, at_id, ap)
        if float(valor_final) > teto + 0.005:
            raise ValueError(f"O valor ({valor_final:.2f}) passa do limite deste apontamento ({teto:.2f}).")
    return (at_id, ap["chave"], ap["regra"], decisao, ap["item_sigtap"],
            ap["qtd"] if decisao != "aceitar" else 0, valor_final, justificativa, agora(),
            ap["valor_em_risco"], ap["qtd"], acesso.normalizar_email(por) or None)


def _gravar_decisao(conn, valores: tuple) -> None:
    conn.execute(
        "INSERT INTO decisao (atendimento_id, chave_apontamento, regra, decisao, item_sigtap, qtd, valor_final,"
        " justificativa, decidido_em, orfa, valor_proposto, qtd_proposta, desatualizada, decidido_por)"
        " VALUES (?,?,?,?,?,?,?,?,?,0,?,?,0,?)"
        " ON CONFLICT(atendimento_id, chave_apontamento) DO UPDATE SET decisao=excluded.decisao,"
        " regra=excluded.regra, item_sigtap=excluded.item_sigtap, qtd=excluded.qtd,"
        " valor_final=excluded.valor_final, justificativa=excluded.justificativa,"
        " decidido_em=excluded.decidido_em, orfa=0, valor_proposto=excluded.valor_proposto,"
        " qtd_proposta=excluded.qtd_proposta, desatualizada=0, decidido_por=excluded.decidido_por",
        valores,
    )


def decidir(conn, at_id: int, ap: dict, decisao: str, valor_final: float | None = None,
            justificativa: str | None = None, p: Parametros | None = None, por: str | None = None) -> None:
    _exigir_aberta_do_atendimento(conn, at_id)
    valores = _preparar_decisao(conn, at_id, ap, decisao, valor_final, justificativa, por)
    with conn:
        _gravar_decisao(conn, valores)
    if p is not None:
        atualizar_rascunho(conn, at_id, p)


def decidir_varias(conn, at_id: int, entradas: list[tuple], p: Parametros | None = None,
                   por: str | None = None) -> tuple[list[str], int]:
    """Decisões de um paciente de uma vez (revisão v6, 1.3). entradas = [(apontamento, decisão, valor, justificativa)].

    Confere todas antes de gravar: com qualquer erro, nada é gravado e volta a lista de erros. Sem erro, grava numa
    transação só e apenas o que mudou em relação à decisão vigente (decisão, valor ou justificativa), mantendo autor e
    data das demais; o rascunho da observação é refeito uma vez. Devolve (erros, quantas foram gravadas)."""
    from .regras import nome_regra
    _exigir_aberta_do_atendimento(conn, at_id)
    vigentes = decisoes(conn, at_id)
    preparadas, erros = [], []
    for ap, decisao, valor, just in entradas:
        try:
            v = _preparar_decisao(conn, at_id, ap, decisao, valor, just, por)
        except ValueError as e:
            erros.append(f"{nome_regra(ap['regra'], p)}: {e}")
            continue
        d = vigentes.get(ap["chave"])
        igual = (decisao_vigente(d) and d["decisao"] == decisao
                 and abs(float(d["valor_final"] or 0) - float(v[6] or 0)) < 0.005
                 and (d["justificativa"] or "").strip() == (just or "").strip())
        if not igual:
            preparadas.append(v)
    if erros:
        return erros, 0
    if preparadas:
        with conn:
            for v in preparadas:
                _gravar_decisao(conn, v)
        if p is not None:
            atualizar_rascunho(conn, at_id, p)
    return [], len(preparadas)


def desfazer_decisao(conn, at_id: int, chave: str, p: Parametros | None = None, por: str | None = None) -> None:
    _exigir_aberta_do_atendimento(conn, at_id)
    with conn:
        conn.execute("DELETE FROM decisao WHERE atendimento_id=? AND chave_apontamento=?", (at_id, chave))
    acesso.registrar(conn, por, "desfez_decisao", atendimento_id=at_id, detalhe=chave)
    if p is not None:
        atualizar_rascunho(conn, at_id, p)


def atualizar_rascunho(conn, at_id: int, p: Parametros) -> str:
    caso = carregar_caso(conn, at_id, p)
    aps = [_ap_de_linha(r) for r in apontamentos(conn, at_id)]
    texto = observacao.gerar(caso, aps, decisoes(conn, at_id), p)
    with conn:
        conn.execute("UPDATE atendimento SET observacao_rascunho=? WHERE id=?", (texto, at_id))
    return texto


def decisoes_propostas(aps: list[dict]) -> list[dict]:
    """Cada apontamento decidido pelo efeito proposto (o que o sistema sugere, antes do auditor)."""
    out = []
    for a in aps:
        dec = DECISAO_PROPOSTA.get(a["efeito"])
        if dec is None:
            continue   # bloqueio
        out.append({"regra": a["regra"], "decisao": dec, "item_sigtap": a["item_sigtap"], "qtd": a["qtd"],
                    "valor_final": 0.0 if dec == "aceitar" else float(a["valor_em_risco"] or 0)})
    return out


def resultado_proposto(conn, at_id: int, p: Parametros) -> Resultado:
    """Glosa e aprovado propostos para o paciente, pela mesma conta do fechamento (plano A6)."""
    return consolidar(carregar_caso(conn, at_id, p), decisoes_propostas(apontamentos(conn, at_id)))


# ------------------------------------------------------------------ resumo

@dataclass
class LinhaAnalise:
    at: dict
    caso: Caso
    resultado: Resultado
    realizados: int
    previstos: int
    observacao: str
    pendentes: int
    bloqueios: int
    orfas: int
    glosa_pendente: float = 0.0   # glosa proposta dos apontamentos ainda sem decisão


def analise(conn, comp_id: int, p: Parametros) -> list[LinhaAnalise]:
    comp = competencia(conn, comp_id)
    out = []
    for at in atendimentos(conn, comp_id):
        caso = carregar_caso(conn, at["id"], p, at, comp)
        decs = list(decisoes(conn, at["id"]).values())
        aps = apontamentos(conn, at["id"])
        chaves_dec = {d["chave_apontamento"] for d in decs if decisao_vigente(d)}
        pend = sum(1 for a in aps if a["efeito"] != "bloqueio" and a["chave"] not in chaves_dec)
        bloq = sum(1 for a in aps if a["efeito"] == "bloqueio")
        resultado = consolidar(caso, decs)
        sem_decisao = [a for a in aps if a["chave"] not in chaves_dec]
        glosa_pend = 0.0
        if sem_decisao:   # só mostra o tamanho do pendente; não grava nada
            com_propostas = consolidar(caso, [d for d in decs if decisao_vigente(d)] + decisoes_propostas(sem_decisao))
            glosa_pend = max(0.0, round(com_propostas.glosa - resultado.glosa, 2))
        out.append(LinhaAnalise(
            at=at, caso=caso, resultado=resultado, realizados=itens_realizados(caso),
            previstos=itens_previstos(caso),
            observacao=at["observacao_final"] if at["observacao_final"] is not None else (at["observacao_rascunho"] or ""),
            pendentes=pend, bloqueios=bloq, orfas=sum(1 for d in decs if d["orfa"]),
            glosa_pendente=glosa_pend,
        ))
    return out


@dataclass
class Totais:
    n: int
    cobrado: float
    glosado: float
    aprovado: float
    pendentes: int
    bloqueios: int
    orfas: int
    validada: bool
    glosa_pendente: float = 0.0


def totais(linhas_: list[LinhaAnalise], conn=None, comp_id=None) -> Totais:
    validada = True
    if conn is not None and comp_id is not None:
        validada = bool((competencia(conn, comp_id) or {}).get("validada_em"))   # plano M8
    return Totais(
        n=len(linhas_),
        cobrado=round(sum(l.resultado.total_cobrado for l in linhas_), 2),
        glosado=round(sum(l.resultado.glosa for l in linhas_), 2),
        aprovado=round(sum(l.resultado.aprovado for l in linhas_), 2),
        pendentes=sum(l.pendentes for l in linhas_),
        bloqueios=sum(l.bloqueios for l in linhas_),
        orfas=sum(l.orfas for l in linhas_),
        validada=validada,
        glosa_pendente=round(sum(l.glosa_pendente for l in linhas_), 2),
    )


def calcular_imr(conn, comp_id: int, p: Parametros, linhas_: list[LinhaAnalise] | None = None):
    linhas_ = linhas_ if linhas_ is not None else analise(conn, comp_id, p)
    comp = competencia(conn, comp_id)
    aprovado = round(sum(l.resultado.aprovado for l in linhas_), 2)
    return _imr(linhas_, aprovado, int(comp["reclamacoes_ouvidoria"] or 0), p)


def _imr(linhas_: list[LinhaAnalise], aprovado: float, reclamacoes: int, p: Parametros):
    """Paciente com glosa total decidida não entra em nenhum dos 4 indicadores (Pedro, 08/12/2026). Glosa total só
    proposta, ainda sem decisão, não tira o paciente. O desconto continua sobre o aprovado de todos (o de quem tem
    glosa total já é zero)."""
    if (p.imr_pacientes or {}).get("com_glosa_total"):
        # Otorrino (057933/2026, cl. 7.1.3: "pacientes listados na prestação de contas"): glosa total não tira o
        # paciente do IMR (Pedro, 14/12/2026)
        return imr_mod.calcular([l.caso for l in linhas_], aprovado, reclamacoes, p)
    casos = [l.caso for l in linhas_ if not l.resultado.glosa_total]
    return imr_mod.calcular(casos, aprovado, reclamacoes, p, fora=len(linhas_) - len(casos))


def lista_competencias(conn, p: Parametros) -> list[dict]:
    out = []
    for c in linhas(conn, "SELECT * FROM competencia ORDER BY ano DESC, mes DESC, id DESC"):
        ls = analise(conn, c["id"], p)
        t = totais(ls)
        imr = _imr(ls, t.aprovado, int(c["reclamacoes_ouvidoria"] or 0), p) if ls else None
        out.append({**c, "pacientes": t.n, "cobrado": t.cobrado, "glosa": t.glosado,
                    "a_pagar": imr.a_pagar if imr else 0.0})
    return out


def excluir_competencia(conn, comp_id: int, por: str | None = None):
    """Exclui a competência (só aberta) depois de um backup automático. Devolve o caminho do backup.
    Só administrador: com 'por', confere o papel (None = rotina interna/testes)."""
    if por is not None:
        acesso.exigir(conn, por, "excluir_competencia")
    exigir_aberta(conn, comp_id)
    c = competencia(conn, comp_id)
    destino = banco.backup(conn, sufixo=f"_{c['rotulo'].replace('/', '-')}_antes_de_excluir") if c else None
    with conn:
        conn.execute("DELETE FROM competencia WHERE id=?", (comp_id,))
    if c:
        # revisão v4, 1.4: só depois do backup e do DELETE (backup que falha não deixa registro de exclusão).
        # A competência já não existe: o rótulo e o backup vão no detalhe.
        acesso.registrar(conn, por, "excluiu_competencia",
                         detalhe=f"Competência {c['rotulo']} · backup {Path(destino).name if destino else '-'}")
    return destino
