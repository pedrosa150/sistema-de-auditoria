"""Recurso de glosa de uma competência fechada (Pedro, 11/12/2026; plano generic-wiggling-sprout).

O hospital reapresenta documentos de alguns pacientes e pede de volta o valor glosado. A conta regular fica como foi
fechada; o recurso guarda só o que muda (documentos e decisões do recurso) e refaz tudo na memória:

- os documentos do recurso vão por cima dos da conferência regular e as MESMAS regras rodam de novo;
- a decisão regular continua valendo quando o apontamento é o mesmo; apontamento novo ou com outro valor sai pela
  proposta até o auditor decidir no recurso;
- glosa mantida nunca passa da glosa original; o aprovado do recurso nunca passa do valor recursado;
- o IMR é refeito para a competência inteira com os documentos do recurso (quem tinha glosa total revertida volta
  à conta, regra de 08/12/2026); desconto = % do recurso × aprovado do recurso;
- valor ressarcido de IMR = (% regular − % do recurso) × aprovado regular, só quando o % cai.

Entrada: a planilha de recurso do hospital, nos dois formatos conhecidos (São Mateus - Cirurgia Geral jun/26, com a
coluna "Valor do recurso"; Lago Sul - Cirurgia Geral jul/26, a lista dos glosados com "VALOR GLOSADO" e a
justificativa, em que "Glosa aceita..." quer dizer que o hospital não recorre).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from types import SimpleNamespace

from . import acesso, banco, servico
from . import imr as imr_mod
from .banco import agora, linha, linhas
from .calculo import Caso, Resultado, consolidar, iniciais, montar_caso
from .importar import normalizar, para_data, para_valor
from .observacao import _nome, assinatura
from .parametros import Parametros, brl
from .regras import DECISAO_PROPOSTA, Apontamento, Contexto, aplicar_regras, nome_regra

CENTAVO = Decimal("0.01")
STATUS_PACIENTE = {"nao_iniciado": "Não iniciado", "em_conferencia": "Em conferência", "conferido": "Conferido"}
STATUS_DOC = ("presente", "ausente", "irregular", "nao_se_aplica")


class RecursoFechado(ValueError):
    """Tentativa de alterar um recurso já fechado."""


# ------------------------------------------------------------------ leitura do banco

def do_competencia(conn, comp_id: int) -> dict | None:
    return linha(conn, "SELECT * FROM recurso WHERE competencia_id=?", (comp_id,))


def recurso(conn, rec_id: int) -> dict | None:
    return linha(conn, "SELECT * FROM recurso WHERE id=?", (rec_id,))


def pacientes(conn, rec_id: int) -> list[dict]:
    """Pacientes do recurso na ordem da competência (com os campos do atendimento em at_*)."""
    return linhas(conn, "SELECT rp.*, a.ordem AS at_ordem, a.nome AS at_nome FROM recurso_paciente rp"
                        " JOIN atendimento a ON a.id = rp.atendimento_id WHERE rp.recurso_id=?"
                        " ORDER BY a.ordem, a.id", (rec_id,))


def paciente(conn, rp_id: int) -> dict | None:
    return linha(conn, "SELECT * FROM recurso_paciente WHERE id=?", (rp_id,))


def documentos(conn, rp_id: int) -> dict[str, dict]:
    return {d["documento_id"]: d for d in linhas(conn, "SELECT * FROM recurso_documento WHERE recurso_paciente_id=?",
                                                 (rp_id,))}


def decisoes(conn, rp_id: int) -> dict[str, dict]:
    return {d["chave_apontamento"]: d
            for d in linhas(conn, "SELECT * FROM recurso_decisao WHERE recurso_paciente_id=?", (rp_id,))}


def dados_relatorio(rec: dict) -> dict:
    return json.loads(rec.get("dados_relatorio") or "{}")


def esta_fechado(rec: dict | None) -> bool:
    return bool(rec) and rec["situacao"] == "fechado"


def exigir_aberto(conn, rec_id: int) -> dict:
    rec = recurso(conn, rec_id)
    if rec is None:
        raise ValueError("Recurso não encontrado.")
    if esta_fechado(rec):
        raise RecursoFechado("O recurso de glosa está fechado. Reabra-o para alterar.")
    return rec


def _exigir_aberto_do_paciente(conn, rp_id: int) -> dict:
    rp = paciente(conn, rp_id)
    if rp is None:
        raise ValueError("Paciente do recurso não encontrado.")
    exigir_aberto(conn, rp["recurso_id"])
    return rp


# ------------------------------------------------------------------ abrir

def base_regular(conn, comp_id: int, p: Parametros) -> tuple[float, float, bool]:
    """(% do IMR, aprovado, gravado no fechamento?) da conta regular. Competência fechada antes da migração 11 não tem o
    % gravado: devolve o recalculado hoje e o auditor confere com o ofício da GACAC ao abrir o recurso."""
    comp = servico.competencia(conn, comp_id)
    if comp.get("imr_percentual_fechamento") is not None and comp.get("aprovado_fechamento") is not None:
        return float(comp["imr_percentual_fechamento"]), float(comp["aprovado_fechamento"]), True
    r = servico.calcular_imr(conn, comp_id, p)
    return r.percentual, round(r.aprovado, 2), False


def abrir(conn, comp_id: int, p: Parametros, numero: str | None = None, sei: str | None = None,
          imr_percentual_regular: float | None = None, aprovado_regular: float | None = None,
          por: str | None = None) -> int:
    """Abre o recurso da competência (só fechada; um por competência). Devolve o id."""
    comp = servico.competencia(conn, comp_id)
    if comp is None:
        raise ValueError("Competência não encontrada.")
    if comp["status"] != "fechada":
        raise ValueError("O recurso de glosa só é aberto em competência fechada.")
    if do_competencia(conn, comp_id):
        raise ValueError(f"A competência {comp['rotulo']} já tem recurso de glosa.")
    pct, aprov, _ = base_regular(conn, comp_id, p)
    pct = pct if imr_percentual_regular is None else float(imr_percentual_regular)
    aprov = aprov if aprovado_regular is None else float(aprovado_regular)
    if not 0 <= pct < 1:
        raise ValueError("Informe o desconto do IMR como fração (ex.: 0,01 para 1%).")
    with conn:
        cur = conn.execute("INSERT INTO recurso (competencia_id, numero, sei, situacao, imr_percentual_regular,"
                           " aprovado_regular, criado_em, criado_por) VALUES (?,?,?,?,?,?,?,?)",
                           (comp_id, (numero or "").strip() or None, (sei or "").strip() or None, "aberto",
                            round(pct, 4), round(aprov, 2), agora(), acesso.normalizar_email(por) or None))
    acesso.registrar(conn, por, "abriu_recurso", competencia_id=comp_id,
                     detalhe=f"IMR regular {pct * 100:.2f}% sobre {brl(aprov)}")
    return cur.lastrowid


def salvar_dados(conn, rec_id: int, numero: str | None = None, sei: str | None = None,
                 relatorio: dict | None = None) -> None:
    """Número/SEI do recurso e os campos do relatório (despacho, processo sigiloso, planilhas, parágrafo opcional)."""
    rec = exigir_aberto(conn, rec_id)
    dados = {**dados_relatorio(rec), **{k: (v or "").strip() for k, v in (relatorio or {}).items()}}
    with conn:
        conn.execute("UPDATE recurso SET numero=?, sei=?, dados_relatorio=? WHERE id=?",
                     ((numero if numero is not None else rec["numero"]) or None,
                      (sei if sei is not None else rec["sei"]) or None, json.dumps(dados, ensure_ascii=False), rec_id))


# ------------------------------------------------------------------ planilha do hospital

COLUNAS = {   # campo → nomes de coluna aceitos (já normalizados); o primeiro que casar vale
    "numero": ("N", "NO", "Nº", "N°", "N."),
    "nota_fiscal": ("NOTA FISCAL", "NF"),
    "nome": ("NOME DO PACIENTE", "NOME", "PACIENTE"),
    "iniciais": ("INICIAIS",),
    "sigtap": ("CODIGO SIGTAP", "SIGTAP", "COD SIGTAP"),
    "chave": ("N CHAVE", "NO CHAVE", "CHAVE SISREG", "N CHAVE SISREG", "CHAVE"),
    "aih": ("N DA AIH", "NUMERO AIH", "NUMERO DA AIH", "AIH", "N AIH"),
    "procedimento": ("PROCEDIMENTO",),
    "data_admissao": ("DATA DE ADMISSAO", "DATA DA ADMISSAO", "ADMISSAO"),
    "data_alta": ("DATA DA ALTA", "DATA ALTA", "ALTA"),
    "valor_empresa": ("VALOR EMPRESA", "VALOR COBRADO", "VALOR APRESENTADO"),
    "valor_glosado": ("VALOR GLOSADO", "VALOR DE GLOSA", "VALOR DA GLOSA", "GLOSA"),
    "valor_recurso": ("VALOR DO RECURSO", "VALOR RECURSO", "VALOR RECURSADO", "VALOR RECURSO EMPRESA"),
    "justificativa": ("JUSTIFICATIVAS", "JUSTIFICATIVA", "OBSERVACAO", "OBSERVACOES", "MOTIVO"),
}


def _titulo(v) -> str:
    t = normalizar(v).replace("º", "").replace("°", "")
    return re.sub(r"[^A-Z0-9 ]", "", t).strip()


def _mapear(titulos: list) -> dict[str, int]:
    nomes = [_titulo(t) for t in titulos]
    out: dict[str, int] = {}
    for campo, aceitos in COLUNAS.items():
        aceitos_n = [_titulo(a) for a in aceitos]
        for i, n in enumerate(nomes):
            if n and n in aceitos_n and i not in out.values():
                out[campo] = i
                break
        if campo not in out and campo in ("valor_recurso", "valor_glosado", "justificativa", "aih", "chave"):
            for i, n in enumerate(nomes):   # "DATA CONSULTA MEDICA PRE-OPERATORIA" não casa com nada disso
                if n and any(n.startswith(a) for a in aceitos_n) and i not in out.values():
                    out[campo] = i
                    break
    return out


@dataclass
class LinhaHospital:
    linha: int                      # linha da planilha (1 = primeira)
    numero: str | None
    nome: str | None
    iniciais: str | None
    chave: str | None
    aih: str | None
    sigtap: str | None
    procedimento: str | None
    data_admissao: date | None
    data_alta: date | None
    valor_empresa: float | None
    valor_glosado: float | None
    valor_recurso: float | None
    justificativa: str | None
    nota_fiscal: str | None = None

    @property
    def aceita_glosa(self) -> bool:
        """"Glosa aceita, paciente não retornou..." (Lago Sul jul/26): o hospital não recorre deste paciente."""
        return normalizar(self.justificativa).startswith("GLOSA ACEITA")

    @property
    def valor_pedido(self) -> float | None:
        return self.valor_recurso if self.valor_recurso is not None else self.valor_glosado

    def como_dict(self) -> dict:
        d = dict(self.__dict__)
        for k in ("data_admissao", "data_alta"):
            d[k] = d[k].isoformat() if d[k] else None
        return d


@dataclass
class LeituraRecurso:
    linhas: list[LinhaHospital]
    formato: str                     # "valor do recurso" ou "lista de glosados"
    avisos: list[str] = field(default_factory=list)


def _texto(v) -> str | None:
    if v is None:
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = str(v).strip()
    return s or None


def ler_planilha(arquivo, nome_arquivo: str | None = None) -> LeituraRecurso:
    """Lê a planilha de recurso do hospital: acha a linha de títulos (com chave ou AIH e uma coluna de valor) nas 15
    primeiras linhas de cada aba e pega as linhas com chave ou AIH. Rodapés ("TOTAL", "Valor do recurso") ficam fora."""
    import openpyxl
    wb = openpyxl.load_workbook(arquivo, data_only=True, read_only=True)
    try:
        for ws in wb.worksheets:
            todas = list(ws.iter_rows(values_only=True))
            for i, valores in enumerate(todas[:15]):
                m = _mapear(list(valores))
                if ("chave" in m or "aih" in m) and ("valor_recurso" in m or "valor_glosado" in m):
                    return _ler_linhas(todas, i, m, nome_arquivo or getattr(arquivo, "name", str(arquivo)))
    finally:
        wb.close()
    raise ValueError("Não achei a linha de títulos da planilha de recurso: ela precisa ter a chave SISREG ou a AIH e "
                     "a coluna \"Valor do recurso\" (ou \"Valor glosado\").")


def _ler_linhas(todas: list, i_tit: int, m: dict[str, int], nome: str) -> LeituraRecurso:
    formato = "valor do recurso" if "valor_recurso" in m else "lista de glosados"
    out, avisos = [], []

    def pega(valores, campo):
        j = m.get(campo)
        return valores[j] if j is not None and j < len(valores) else None

    for n, valores in enumerate(todas[i_tit + 1:], start=i_tit + 2):
        chave, aih = _texto(pega(valores, "chave")), _texto(pega(valores, "aih"))
        if not chave and not aih:
            continue
        datas = {}
        for c in ("data_admissao", "data_alta"):
            try:
                datas[c] = para_data(pega(valores, c))
            except ValueError:
                datas[c] = None
                avisos.append(f"Linha {n}: data inválida em {c.replace('data_', '')} ({pega(valores, c)!r}).")
        vals = {}
        for c in ("valor_empresa", "valor_glosado", "valor_recurso"):
            try:
                vals[c] = para_valor(pega(valores, c))
            except (ValueError, TypeError):
                vals[c] = None
                if pega(valores, c) not in (None, ""):
                    avisos.append(f"Linha {n}: valor inválido em {c.replace('_', ' ')} ({pega(valores, c)!r}).")
        out.append(LinhaHospital(
            linha=n, numero=_texto(pega(valores, "numero")), nome=_texto(pega(valores, "nome")),
            iniciais=_texto(pega(valores, "iniciais")), chave=chave, aih=aih, sigtap=_texto(pega(valores, "sigtap")),
            procedimento=_texto(pega(valores, "procedimento")), justificativa=_texto(pega(valores, "justificativa")),
            nota_fiscal=_texto(pega(valores, "nota_fiscal")), **datas, **vals))
    if not out:
        raise ValueError(f"A planilha {nome} não tem nenhum paciente com chave SISREG ou AIH.")
    return LeituraRecurso(out, formato, avisos)


# ------------------------------------------------------------------ casamento com a competência

def _digitos(v) -> str:
    return re.sub(r"\D", "", str(v or "")).lstrip("0")


def _iniciais_norm(v) -> str:
    return re.sub(r"[^A-Z]", "", normalizar(v))


@dataclass
class Casamento:
    linha: LinhaHospital
    atendimento_id: int | None
    como: str                       # chave, AIH, iniciais, nome ou "" (não achou)
    erros: list[str] = field(default_factory=list)
    alertas: list[str] = field(default_factory=list)
    glosa_regular: float = 0.0
    rotulo: str = ""


def casar(conn, comp_id: int, p: Parametros, leitura: LeituraRecurso) -> list[Casamento]:
    """Acha cada linha do hospital na competência: chave SISREG (com a correção do auditor) → AIH (só dígitos) →
    iniciais → nome. Erro: paciente que não está na competência ou que casa com mais de um. Alertas: valor pedido
    maior que a glosa, glosado do hospital diferente do sistema, paciente sem glosa na conta regular."""
    linhas_reg = {l.at["id"]: l for l in servico.analise(conn, comp_id, p)}
    ats = []
    for l in linhas_reg.values():
        corr = json.loads(l.at.get("correcoes") or "{}")
        ats.append({"id": l.at["id"], "ordem": l.at["ordem"], "nome": l.at["nome"],
                    "chaves": {_digitos(l.at["chave_sisreg"]), _digitos(corr.get("chave_sisreg"))} - {""},
                    "aihs": {_digitos(l.at["aih_planilha"]), _digitos(corr.get("aih_planilha"))} - {""},
                    "iniciais": _iniciais_norm(iniciais(corr.get("nome") or l.at["nome"]))})
    out, usados = [], {}
    for lh in leitura.linhas:
        achados, como = [], ""
        for criterio, cond in (
                ("chave", lambda a: _digitos(lh.chave) and _digitos(lh.chave) in a["chaves"]),
                ("AIH", lambda a: _digitos(lh.aih) and _digitos(lh.aih) in a["aihs"]),
                ("iniciais", lambda a: lh.iniciais and _iniciais_norm(lh.iniciais) == a["iniciais"]),
                ("nome", lambda a: lh.nome and normalizar(lh.nome) == normalizar(a["nome"]))):
            achados = [a for a in ats if cond(a)]
            if achados:
                como = criterio
                break
        c = Casamento(lh, None, como)
        ident = lh.iniciais or lh.nome or f"chave {lh.chave}"
        if not achados:
            c.erros.append(f"Linha {lh.linha} ({ident}): paciente não está na competência.")
        elif len(achados) > 1:
            c.erros.append(f"Linha {lh.linha} ({ident}): casa com mais de um paciente pela {como}.")
        else:
            a = achados[0]
            c.atendimento_id = a["id"]
            l = linhas_reg[a["id"]]
            c.glosa_regular = round(l.resultado.glosa, 2)
            c.rotulo = f"nº {a['ordem']} – {iniciais(a['nome'])}"
            if a["id"] in usados:
                c.erros.append(f"Linha {lh.linha} ({ident}): o mesmo paciente já está na linha {usados[a['id']]}.")
            usados.setdefault(a["id"], lh.linha)
            if como in ("iniciais", "nome"):
                c.alertas.append(f"Linha {lh.linha} ({ident}): achado pelas {como} (chave e AIH não bateram).")
            if c.glosa_regular <= 0.005:
                c.alertas.append(f"Linha {lh.linha} ({ident}): paciente sem glosa na conta regular.")
            if lh.valor_glosado is not None and abs(lh.valor_glosado - c.glosa_regular) > 0.005:
                c.alertas.append(f"Linha {lh.linha} ({ident}): o hospital informa glosa de {brl(lh.valor_glosado)} e o "
                                 f"sistema tem {brl(c.glosa_regular)}.")
            pedido = lh.valor_pedido
            if pedido is not None and pedido > c.glosa_regular + 0.005 and not lh.aceita_glosa:
                c.alertas.append(f"Linha {lh.linha} ({ident}): valor do recurso ({brl(pedido)}) maior que a glosa "
                                 f"({brl(c.glosa_regular)}); o aprovado fica limitado à glosa.")
        out.append(c)
    return out


def _congelar(l, p: Parametros, conn) -> dict:
    """Glosa e "Análise Técnica Inicial" da conta regular, congeladas ao entrar no recurso: a competência fechada não é
    revalidada, mas o cálculo e o texto usam o código atual (plano, revisão contra o código)."""
    from .relatorio import separar_observacao
    decs = servico.decisoes(conn, l.at["id"])
    glosas = [(nome_regra(d["regra"], p), float(d["valor_final"] or 0)) for d in decs.values()
              if d["decisao"] == "glosar" and servico.decisao_vigente(d)]
    analise, motivo = separar_observacao(l.observacao, l.resultado.glosa, glosas)
    texto = " ".join(motivo) if motivo else " ".join(analise)
    return {"glosa_regular": round(l.resultado.glosa, 2), "glosa_total_regular": int(l.resultado.glosa_total),
            "analise_inicial": texto}


def importar(conn, rec_id: int, p: Parametros, casamentos: list[Casamento], arquivo: str,
             por: str | None = None) -> int:
    """Grava os pacientes casados (sem erro). Linha "Glosa aceita" entra como não recorre. Paciente que já estava no
    recurso tem os dados do hospital atualizados; o que o auditor fez (documentos, decisões, texto) fica.
    Devolve quantos pacientes recorrem."""
    rec = exigir_aberto(conn, rec_id)
    if any(c.erros for c in casamentos):
        raise ValueError("Corrija os erros da planilha antes de importar.")
    linhas_reg = {l.at["id"]: l for l in servico.analise(conn, rec["competencia_id"], p)}
    with conn:
        for c in casamentos:
            l = linhas_reg[c.atendimento_id]
            base = _congelar(l, p, conn)
            recorre = 0 if c.linha.aceita_glosa else 1
            pedido = c.linha.valor_pedido
            valor = base["glosa_regular"] if pedido is None else pedido
            conn.execute(
                "INSERT INTO recurso_paciente (recurso_id, atendimento_id, recorre, valor_recursado, glosa_regular,"
                " glosa_total_regular, analise_inicial, justificativa_hospital, linha_importada)"
                " VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(recurso_id, atendimento_id) DO UPDATE SET"
                " recorre=excluded.recorre, valor_recursado=excluded.valor_recursado,"
                " justificativa_hospital=excluded.justificativa_hospital, linha_importada=excluded.linha_importada",
                (rec_id, c.atendimento_id, recorre, round(valor, 2), base["glosa_regular"],
                 base["glosa_total_regular"], base["analise_inicial"], c.linha.justificativa,
                 json.dumps(c.linha.como_dict(), ensure_ascii=False)))
        conn.execute("UPDATE recurso SET arquivo=? WHERE id=?", (arquivo, rec_id))
    n = sum(1 for c in casamentos if not c.linha.aceita_glosa)
    acesso.registrar(conn, por, "importou_recurso", competencia_id=rec["competencia_id"],
                     detalhe=f"{arquivo} · {len(casamentos)} linhas · {n} recorrem")
    return n


def acrescentar(conn, rec_id: int, at_id: int, p: Parametros, valor_recursado: float | None = None,
                justificativa: str | None = None, por: str | None = None) -> int:
    """Paciente recursado acrescentado à mão (fora da planilha). Devolve o id em recurso_paciente."""
    rec = exigir_aberto(conn, rec_id)
    l = next((x for x in servico.analise(conn, rec["competencia_id"], p) if x.at["id"] == at_id), None)
    if l is None:
        raise ValueError("Paciente não está na competência.")
    if linha(conn, "SELECT id FROM recurso_paciente WHERE recurso_id=? AND atendimento_id=?", (rec_id, at_id)):
        raise ValueError("Paciente já está no recurso.")
    base = _congelar(l, p, conn)
    with conn:
        cur = conn.execute(
            "INSERT INTO recurso_paciente (recurso_id, atendimento_id, recorre, valor_recursado, glosa_regular,"
            " glosa_total_regular, analise_inicial, justificativa_hospital) VALUES (?,?,?,?,?,?,?,?)",
            (rec_id, at_id, 1, round(base["glosa_regular"] if valor_recursado is None else valor_recursado, 2),
             base["glosa_regular"], base["glosa_total_regular"], base["analise_inicial"], justificativa))
    acesso.registrar(conn, por, "salvou_recurso", competencia_id=rec["competencia_id"], atendimento_id=at_id,
                     detalhe="acrescentado à mão")
    return cur.lastrowid


# ------------------------------------------------------------------ edição pelo auditor

CAMPOS_EDITAVEIS = ("recorre", "valor_recursado", "analise_inicial", "justificativa_hospital", "status")


def salvar_paciente(conn, rp_id: int, campos: dict, por: str | None = None) -> None:
    rp = _exigir_aberto_do_paciente(conn, rp_id)
    sets = {k: v for k, v in campos.items() if k in CAMPOS_EDITAVEIS}
    if "valor_recursado" in sets and (sets["valor_recursado"] is None or float(sets["valor_recursado"]) < 0):
        raise ValueError("Valor recursado inválido.")
    if "status" in sets and sets["status"] not in STATUS_PACIENTE:
        raise ValueError("Situação inválida.")
    if sets:
        with conn:
            conn.execute(f"UPDATE recurso_paciente SET {', '.join(f'{k}=?' for k in sets)} WHERE id=?",
                         (*sets.values(), rp_id))
        acesso.registrar(conn, por, "salvou_recurso", atendimento_id=rp["atendimento_id"],
                         detalhe=", ".join(sets))


def salvar_texto(conn, rp_id: int, texto: str | None, rascunho_atual: str, por: str | None = None) -> None:
    """"Análise Técnica do Recurso de Glosa" editada à mão (None = volta ao rascunho automático)."""
    rp = _exigir_aberto_do_paciente(conn, rp_id)
    texto = (texto or "").strip() or None
    with conn:
        conn.execute("UPDATE recurso_paciente SET observacao_final=?, observacao_base=? WHERE id=?",
                     (texto, assinatura(rascunho_atual) if texto else None, rp_id))
    acesso.registrar(conn, por, "salvou_recurso", atendimento_id=rp["atendimento_id"], detalhe="texto do recurso")


def salvar_documentos(conn, rp_id: int, docs: dict[str, dict], por: str | None = None) -> None:
    """Documentos como ficaram no recurso. Só grava o que difere da conferência regular; documento igual ao regular
    sai da tabela (assim o recurso guarda só o que o hospital mudou)."""
    rp = _exigir_aberto_do_paciente(conn, rp_id)
    regulares = {d["documento_id"]: d for d in linhas(
        conn, "SELECT * FROM verificacao_documento WHERE atendimento_id=?", (rp["atendimento_id"],))}
    campos = ("status", "data_documento", "motivo_irregularidade", "observacao")
    with conn:
        for doc_id, v in docs.items():
            if v.get("status") not in (None, *STATUS_DOC):
                raise ValueError(f"Situação inválida no documento {doc_id}.")
            novo = {c: (v.get(c) or None) for c in campos}
            if isinstance(novo["data_documento"], date):
                novo["data_documento"] = novo["data_documento"].isoformat()
            reg = regulares.get(doc_id) or {}
            if all((reg.get(c) or None) == novo[c] for c in campos):
                conn.execute("DELETE FROM recurso_documento WHERE recurso_paciente_id=? AND documento_id=?",
                             (rp_id, doc_id))
                continue
            conn.execute("INSERT INTO recurso_documento (recurso_paciente_id, documento_id, status, data_documento,"
                         " motivo_irregularidade, observacao) VALUES (?,?,?,?,?,?)"
                         " ON CONFLICT(recurso_paciente_id, documento_id) DO UPDATE SET status=excluded.status,"
                         " data_documento=excluded.data_documento,"
                         " motivo_irregularidade=excluded.motivo_irregularidade, observacao=excluded.observacao",
                         (rp_id, doc_id, *novo.values()))
        conn.execute("UPDATE recurso_paciente SET status='em_conferencia' WHERE id=? AND status='nao_iniciado'",
                     (rp_id,))
    acesso.registrar(conn, por, "salvou_recurso", atendimento_id=rp["atendimento_id"], detalhe="documentos")


def decidir(conn, rp_id: int, ap: Apontamento, decisao: str, valor_final: float | None = None,
            justificativa: str | None = None, total_cobrado: float | None = None, por: str | None = None) -> None:
    """Decisão do auditor num apontamento do recurso (mesmas travas da decisão regular)."""
    rp = _exigir_aberto_do_paciente(conn, rp_id)
    if decisao not in servico.DECISOES:
        raise ValueError(f"Decisão inválida: {decisao!r}. Use glosar ou aceitar.")
    if ap.efeito == "bloqueio":
        raise ValueError("Bloqueios não são decididos: corrija o dado.")
    if servico.precisa_justificativa(ap.efeito, decisao) and not (justificativa or "").strip():
        raise ValueError("Justificativa obrigatória quando a decisão contraria o efeito proposto.")
    if decisao == "aceitar":
        valor_final = 0.0
    elif ap.efeito == "glosa_total" or valor_final is None:
        valor_final = ap.valor_em_risco or (total_cobrado or 0.0)
    else:
        teto = ap.valor_em_risco or (total_cobrado or 0.0)
        if float(valor_final) > teto + 0.005:
            raise ValueError(f"O valor ({valor_final:.2f}) passa do limite deste apontamento ({teto:.2f}).")
    with conn:
        conn.execute(
            "INSERT INTO recurso_decisao (recurso_paciente_id, chave_apontamento, regra, decisao, item_sigtap, qtd,"
            " valor_final, valor_proposto, qtd_proposta, justificativa, decidido_em, decidido_por)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(recurso_paciente_id, chave_apontamento) DO UPDATE SET"
            " regra=excluded.regra, decisao=excluded.decisao, item_sigtap=excluded.item_sigtap, qtd=excluded.qtd,"
            " valor_final=excluded.valor_final, valor_proposto=excluded.valor_proposto,"
            " qtd_proposta=excluded.qtd_proposta, justificativa=excluded.justificativa,"
            " decidido_em=excluded.decidido_em, decidido_por=excluded.decidido_por",
            (rp_id, ap.chave, ap.regra, decisao, ap.item_sigtap, ap.qtd if decisao != "aceitar" else 0,
             round(float(valor_final), 2), ap.valor_em_risco, ap.qtd, (justificativa or "").strip() or None, agora(),
             acesso.normalizar_email(por) or None))
    acesso.registrar(conn, por, "decidiu_recurso", atendimento_id=rp["atendimento_id"],
                     detalhe=f"{ap.chave}: {decisao}")


def desfazer_decisao(conn, rp_id: int, chave: str, por: str | None = None) -> None:
    rp = _exigir_aberto_do_paciente(conn, rp_id)
    with conn:
        conn.execute("DELETE FROM recurso_decisao WHERE recurso_paciente_id=? AND chave_apontamento=?", (rp_id, chave))
    acesso.registrar(conn, por, "decidiu_recurso", atendimento_id=rp["atendimento_id"], detalhe=f"{chave}: desfeita")


# ------------------------------------------------------------------ análise (na memória)

@dataclass
class DecisaoRecurso:
    ap: Apontamento
    decisao: str | None             # None = pendente (bloqueio)
    valor_final: float
    origem: str                     # recurso, regular, proposta, pendente
    justificativa: str | None = None

    def como_dict(self) -> dict:
        return {"chave_apontamento": self.ap.chave, "regra": self.ap.regra, "decisao": self.decisao,
                "item_sigtap": self.ap.item_sigtap, "qtd": self.ap.qtd if self.decisao == "glosar" else 0,
                "valor_final": self.valor_final, "orfa": 0, "desatualizada": 0}


@dataclass
class LinhaRecurso:
    rp: dict
    at: dict
    caso_regular: Caso
    caso: Caso                      # com os documentos do recurso por cima
    aps_regulares: list[Apontamento]
    decs_regulares: dict[str, dict]
    aps: list[Apontamento]
    decisoes: list[DecisaoRecurso]
    resultado: Resultado            # do recurso (antes do teto da glosa original)
    glosa_regular: float
    valor_recursado: float
    glosa_recalculada: float        # glosa do recurso limitada à original
    revertido: float                # aprovado no recurso
    mantida: float                  # valor recursado − revertido
    avisos: list[str]
    rascunho: str

    @property
    def recorre(self) -> bool:
        return bool(self.rp["recorre"])

    @property
    def numero(self) -> int:
        return self.at["ordem"] if self.at["ordem"] is not None else self.at["id"]

    @property
    def iniciais(self) -> str:
        return iniciais(self.caso.at.get("nome") or self.at["nome"])

    @property
    def texto_recurso(self) -> str:
        """"Análise Técnica do Recurso de Glosa": o texto do auditor, ou o rascunho automático."""
        return self.rp["observacao_final"] if self.rp.get("observacao_final") is not None else self.rascunho

    @property
    def texto_desatualizado(self) -> bool:
        return self.rp.get("observacao_final") is not None and bool(self.rp.get("observacao_base")) \
            and self.rp["observacao_base"] != assinatura(self.rascunho)

    @property
    def pendentes(self) -> int:
        return sum(1 for d in self.decisoes if d.decisao is None)

    @property
    def observacao(self) -> str:
        """Coluna OBSERVAÇÕES da planilha do recurso: as três partes numa coluna só (modelo Lago Sul jul/26)."""
        return (f"Análise Técnica Inicial: {(self.rp.get('analise_inicial') or '').strip()}\n"
                f"Recurso de Glosa: {(self.rp.get('justificativa_hospital') or '').strip()}\n"
                f"Análise Técnica do Recurso de Glosa: {self.texto_recurso.strip()}")


def _decisoes_do_recurso(aps: list[Apontamento], aps_reg: list[Apontamento], decs_reg: dict[str, dict],
                         decs_rec: dict[str, dict]) -> list[DecisaoRecurso]:
    reg_por_chave = {a.chave: a for a in aps_reg}
    out = []
    for a in aps:
        d = decs_rec.get(a.chave)
        if d and abs(float(d["valor_proposto"] or 0) - float(a.valor_em_risco or 0)) < 0.005 \
                and int(d["qtd_proposta"] or 0) == int(a.qtd or 0):
            out.append(DecisaoRecurso(a, d["decisao"], float(d["valor_final"] or 0), "recurso", d["justificativa"]))
            continue
        r, ar = decs_reg.get(a.chave), reg_por_chave.get(a.chave)
        if r and servico.decisao_vigente(r) and ar is not None \
                and abs(float(ar.valor_em_risco or 0) - float(a.valor_em_risco or 0)) < 0.005 \
                and int(ar.qtd or 0) == int(a.qtd or 0):
            out.append(DecisaoRecurso(a, r["decisao"], float(r["valor_final"] or 0), "regular", r["justificativa"]))
            continue
        prop = DECISAO_PROPOSTA.get(a.efeito)
        if prop is None:
            out.append(DecisaoRecurso(a, None, 0.0, "pendente"))
        else:
            out.append(DecisaoRecurso(a, prop, float(a.valor_em_risco or 0) if prop == "glosar" else 0.0, "proposta"))
    return out


def _docs_com_recurso(docs_reg: list[dict], docs_rec: dict[str, dict]) -> dict[str, dict]:
    docs = {d["documento_id"]: dict(d) for d in docs_reg}
    for doc_id, d in docs_rec.items():
        docs[doc_id] = {**docs.get(doc_id, {"documento_id": doc_id}),
                        **{k: d[k] for k in ("status", "data_documento", "motivo_irregularidade", "observacao")}}
    return docs


def analisar_paciente(conn, rp: dict, p: Parametros, comp: dict | None = None, hist: list[dict] | None = None,
                      hoje: date | None = None) -> LinhaRecurso:
    at = linha(conn, "SELECT * FROM atendimento WHERE id=?", (rp["atendimento_id"],))
    comp = comp or servico.competencia(conn, at["competencia_id"])
    caso_reg = servico.carregar_caso(conn, at["id"], p, at, comp)
    docs_reg = linhas(conn, "SELECT * FROM verificacao_documento WHERE atendimento_id=?", (at["id"],))
    cob = linhas(conn, "SELECT * FROM item_cobrado WHERE atendimento_id=?", (at["id"],))
    extras = linhas(conn, "SELECT * FROM item_extra WHERE atendimento_id=?", (at["id"],))
    caso = montar_caso(at, p.pacotes[at["pacote_id"]], _docs_com_recurso(docs_reg, documentos(conn, rp["id"])),
                       cob, extras, servico.data_ref(comp))
    hist = hist if hist is not None else servico._historico_efetivo(conn)
    aps = aplicar_regras(caso, Contexto(p=p, hoje=hoje or date.today(), historico=hist))
    aps_reg = [servico._ap_de_linha(r) for r in servico.apontamentos(conn, at["id"])]
    decs_reg = servico.decisoes(conn, at["id"])
    decs = _decisoes_do_recurso(aps, aps_reg, decs_reg, decisoes(conn, rp["id"]))
    resultado = consolidar(caso, [d.como_dict() for d in decs if d.decisao])

    glosa_reg = round(float(rp["glosa_regular"] or 0), 2)
    recursado = round(float(rp["valor_recursado"] or 0), 2)
    avisos = []
    glosa_rec = round(resultado.glosa, 2)
    if glosa_rec > glosa_reg + 0.005:
        avisos.append(f"Com os documentos do recurso a glosa daria {brl(glosa_rec)}, mais que a glosa original "
                      f"({brl(glosa_reg)}). O recurso não aumenta glosa: fica a original.")
        glosa_rec = glosa_reg
    revertido = round(min(max(0.0, glosa_reg - glosa_rec), recursado), 2)
    mantida = round(recursado - revertido, 2)
    if recursado > glosa_reg + 0.005:
        avisos.append(f"Valor recursado ({brl(recursado)}) maior que a glosa original ({brl(glosa_reg)}).")
    if any(d.decisao is None for d in decs):
        avisos.append("Há bloqueio no recurso: confira os dados e documentos do paciente.")
    linha_rec = LinhaRecurso(rp=rp, at=at, caso_regular=caso_reg, caso=caso, aps_regulares=aps_reg,
                             decs_regulares=decs_reg, aps=aps, decisoes=decs, resultado=resultado,
                             glosa_regular=glosa_reg, valor_recursado=recursado, glosa_recalculada=glosa_rec,
                             revertido=revertido, mantida=mantida, avisos=avisos, rascunho="")
    linha_rec.rascunho = rascunho(linha_rec, p)
    return linha_rec


# ------------------------------------------------------------------ rascunho do texto do recurso

def _data_br(v) -> str:
    d = para_data(v) if v else None
    return f" ({d:%d/%m/%Y})" if d else ""


def _enviado(p: Parametros, docs: list[str]) -> str:
    """"enviada a pré-anestésica", "enviado o laudo do anatomopatológico", "enviados a ... e o ..."."""
    nomes = [_nome(p, d) for d in docs]
    if len(nomes) == 1:
        return f"enviad{'o' if nomes[0][1] == 'm' else 'a'} {nomes[0][0]}"
    lista = ", ".join(n for n, _ in nomes[:-1]) + " e " + nomes[-1][0]
    return f"enviad{'os' if any(g == 'm' for _, g in nomes) else 'as'} {lista}"


def rascunho(l: LinhaRecurso, p: Parametros) -> str:
    """Rascunho da "Análise Técnica do Recurso de Glosa": o que chegou no recurso e, para cada glosa da conta regular,
    se foi revertida ou mantida (com o valor). Editável pelo auditor, como a observação final."""
    frases = []
    enviados: dict[str, int] = {}   # documento que chegou certo no recurso → posição da frase dele
    # 1) documentos que mudaram no recurso
    for doc_id, d in l.caso.docs.items():
        antes = (l.caso_regular.docs.get(doc_id) or {})
        if d.get("status") == antes.get("status") and d.get("data_documento") == antes.get("data_documento") \
                and d.get("motivo_irregularidade") == antes.get("motivo_irregularidade"):
            continue
        env = _enviado(p, [doc_id])
        if d.get("status") == "presente":
            enviados[doc_id] = len(frases)
            frases.append(f"{env[0].upper()}{env[1:]} no recurso de glosa{_data_br(d.get('data_documento'))}.")
        elif d.get("status") == "irregular":
            motivo = d.get("motivo_irregularidade") or "sem assinatura, carimbo ou data"
            frases.append(f"{env[0].upper()}{env[1:]} no recurso de glosa, mas irregular ({motivo}).")
        elif d.get("status") == "ausente" and antes.get("status") != "ausente":
            frases.append(f"Não {env}.")
    # 2) cada glosa da conta regular: revertida ou mantida
    dec_rec = {d.ap.chave: d for d in l.decisoes}
    for a in l.aps_regulares:
        r = l.decs_regulares.get(a.chave)
        if not (r and servico.decisao_vigente(r) and r["decisao"] == "glosar"):
            continue
        v_reg = round(float(r["valor_final"] or 0), 2)
        d = dec_rec.get(a.chave)
        v_rec = round(d.valor_final, 2) if d and d.decisao == "glosar" else 0.0
        o_que = _o_que(a, l.caso_regular, p)
        if v_rec <= 0.005 and a.docs and all(x in enviados for x in a.docs):
            # o documento que faltava chegou: a reversão fica na frase dele
            i = enviados[a.docs[-1]]
            frases[i] = f"{frases[i].rstrip('.')}: glosa revertida ({brl(v_reg)})."
        elif v_rec <= 0.005:
            frases.append(f"Glosa revertida ({brl(v_reg)}): {o_que[0].lower()}{o_que[1:]}.")
        elif v_rec < v_reg - 0.005:
            frases.append(f"{o_que}: glosa revertida em parte ({brl(v_reg - v_rec)}; Mantida glosa no valor de "
                          f"{brl(v_rec)}).")
        else:
            frases.append(f"{o_que} (Mantida glosa no valor de {brl(v_rec)}).")
    # 3) glosa que só aparece no recurso (não aumenta a glosa: o teto é a original)
    reg_chaves = {a.chave for a in l.aps_regulares}
    for d in l.decisoes:
        if d.decisao == "glosar" and d.ap.chave not in reg_chaves and d.valor_final > 0.005:
            frases.append(f"{d.ap.mensagem.rstrip('.')} (apontamento do recurso, {brl(d.valor_final)}).")
    if not frases:
        frases.append("Documentação do recurso analisada, sem alteração em relação à análise regular.")
    return " ".join(frases)


def _o_que(a: Apontamento, caso: Caso, p: Parametros) -> str:
    """Do que era a glosa da conta regular, em poucas palavras."""
    if a.regra == "R05" and a.docs:
        return f"Não {_enviado(p, a.docs)}"
    if a.regra in ("R06", "R21") and a.docs:
        motivos = [(caso.docs.get(d) or {}).get("motivo_irregularidade") for d in a.docs]
        nome = _nome(p, a.docs[0])[0] if a.docs[0] in p.frases["nomes_documentos"] else \
            (p.documentos[a.docs[0]].nome if a.docs[0] in p.documentos else a.docs[0])
        txt = "; ".join(m for m in motivos if m)
        return f"{nome[0].upper()}{nome[1:]} irregular{f' ({txt})' if txt else ''}"
    return f"{nome_regra(a.regra, p)}: {a.mensagem.rstrip('.')}"


# ------------------------------------------------------------------ recurso inteiro: totais e IMR

@dataclass
class AnaliseRecurso:
    recurso: dict
    competencia: dict
    linhas: list[LinhaRecurso]      # todos os pacientes do recurso (os que não recorrem também)
    imr: imr_mod.ResultadoIMR       # IMR do recurso: competência inteira, desconto sobre o aprovado do recurso
    imr_percentual_regular: float
    aprovado_regular: float

    @property
    def recorrem(self) -> list[LinhaRecurso]:
        return [l for l in self.linhas if l.recorre]

    @property
    def recursado(self) -> float:
        return round(sum(l.valor_recursado for l in self.recorrem), 2)

    @property
    def glosado_inicial(self) -> float:
        return round(sum(l.glosa_regular for l in self.recorrem), 2)

    @property
    def mantida(self) -> float:
        return round(sum(l.mantida for l in self.recorrem), 2)

    @property
    def aprovado(self) -> float:
        return round(sum(l.revertido for l in self.recorrem), 2)

    @property
    def percentual(self) -> float:
        return self.imr.percentual

    @property
    def desconto(self) -> float:
        return self.imr.desconto

    @property
    def ressarcimento(self) -> float:
        """(% regular − % do recurso) × aprovado regular, só quando o % cai (modelo HUEB Vascular jul/26)."""
        dif = round(self.imr_percentual_regular - self.percentual, 4)
        if dif <= 0:
            return 0.0
        exato = Decimal(repr(round(self.aprovado_regular, 2))) * Decimal(repr(dif))
        return float(exato.quantize(CENTAVO, rounding=ROUND_HALF_UP))

    @property
    def a_pagar(self) -> float:
        return float(Decimal(repr(self.imr.a_pagar)) + Decimal(repr(self.ressarcimento)))

    @property
    def pendencias(self) -> list[str]:
        out = []
        if not self.recorrem:
            out.append("Nenhum paciente recorre.")
        for l in self.recorrem:
            rot = f"nº {l.numero} – {l.iniciais}"
            if l.pendentes:
                out.append(f"{rot}: {l.pendentes} bloqueio(s) no recurso.")
            if l.rp["status"] != "conferido":
                out.append(f"{rot}: análise do recurso não concluída.")
        return out


def analise(conn, rec_id: int, p: Parametros, hoje: date | None = None) -> AnaliseRecurso:
    rec = recurso(conn, rec_id)
    comp = servico.competencia(conn, rec["competencia_id"])
    hist = servico._historico_efetivo(conn)
    ls = [analisar_paciente(conn, rp, p, comp, hist, hoje) for rp in pacientes(conn, rec_id)]
    # IMR: competência inteira; quem recorre entra com o caso e o resultado do recurso
    por_at = {l.at["id"]: l for l in ls if l.recorre}
    mistura = []
    for reg in servico.analise(conn, comp["id"], p):
        l = por_at.get(reg.at["id"])
        if l is None:
            mistura.append(reg)
        else:
            glosa_total = l.resultado.glosa_total and l.revertido <= 0.005
            mistura.append(SimpleNamespace(caso=l.caso, resultado=SimpleNamespace(glosa_total=glosa_total)))
    aprovado = round(sum(l.revertido for l in ls if l.recorre), 2)
    imr = servico._imr(mistura, aprovado, int(comp["reclamacoes_ouvidoria"] or 0), p)
    return AnaliseRecurso(rec, comp, ls, imr, float(rec["imr_percentual_regular"]), float(rec["aprovado_regular"]))


# ------------------------------------------------------------------ fechar, reabrir, excluir

def fechar(conn, rec_id: int, p: Parametros, por: str | None = None, hoje: date | None = None):
    """Fecha o recurso: grava o texto como ficou e faz backup do banco. Devolve o caminho do backup."""
    exigir_aberto(conn, rec_id)
    a = analise(conn, rec_id, p, hoje)
    if a.pendencias:
        raise ValueError("Resolva antes de fechar: " + " ".join(a.pendencias))
    with conn:
        for l in a.linhas:
            conn.execute("UPDATE recurso_paciente SET observacao_rascunho=? WHERE id=?", (l.rascunho, l.rp["id"]))
        conn.execute("UPDATE recurso SET situacao='fechado', fechado_em=?, fechado_por=? WHERE id=?",
                     (agora(), acesso.normalizar_email(por) or None, rec_id))
    acesso.registrar(conn, por, "fechou_recurso", competencia_id=a.competencia["id"],
                     detalhe=f"aprovado {brl(a.aprovado)} · IMR {a.percentual * 100:.2f}% · a pagar {brl(a.a_pagar)}")
    return banco.backup(conn, sufixo=f"_{a.competencia['rotulo'].replace('/', '-')}_recurso_fechado")


def reabrir(conn, rec_id: int, justificativa: str, por: str | None = None) -> None:
    if not (justificativa or "").strip():
        raise ValueError("Informe por que o recurso está sendo reaberto.")
    rec = recurso(conn, rec_id)
    with conn:
        cur = conn.execute("UPDATE recurso SET situacao='aberto', fechado_em=NULL, fechado_por=NULL"
                           " WHERE id=? AND situacao='fechado'", (rec_id,))
        if cur.rowcount == 0:
            raise ValueError("O recurso não está fechado.")
    acesso.registrar(conn, por, "reabriu_recurso", competencia_id=rec["competencia_id"], detalhe=justificativa.strip())


def excluir(conn, rec_id: int, por: str | None = None) -> Path | None:
    """Exclui um recurso aberto (aberto por engano), depois de um backup. A competência regular não muda."""
    rec = exigir_aberto(conn, rec_id)
    comp = servico.competencia(conn, rec["competencia_id"])
    destino = banco.backup(conn, sufixo=f"_{comp['rotulo'].replace('/', '-')}_recurso_antes_de_excluir")
    with conn:
        conn.execute("DELETE FROM recurso WHERE id=?", (rec_id,))
    acesso.registrar(conn, por, "excluiu_recurso", competencia_id=comp["id"],
                     detalhe=f"backup {Path(destino).name if destino else '-'}")
    return destino
