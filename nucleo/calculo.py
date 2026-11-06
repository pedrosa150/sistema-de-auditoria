"""Cálculo base de cada paciente (seção 4.1) e consolidação das decisões.

qtd aprovada_i = min(cobrada_i, comprovada_i, prevista_i)
aprovado       = Σ qtd aprovada_i × valor contratual_i   (limitado ao cobrado, dúvida 11)
glosa          = cobrado − aprovado

O cálculo base é só a PROPOSTA. A glosa que vale é a soma das decisões
"glosar" do auditor (função consolidar).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .parametros import Pacote, Parametros

# Campos que o auditor pode corrigir "conforme prontuário" (regra R17).
CAMPOS_CORRIGIVEIS = {
    "nome": "Nome do paciente",
    "chave_sisreg": "Nº da chave SISREG",
    "aih_planilha": "Nº da AIH",
    "data_consulta_pre": "Data da consulta pré-operatória",
    "data_admissao": "Data de admissão",
    "data_alta": "Data da alta",
    "data_consulta_pos_1": "Data da consulta pós-operatória",
}

CAMPOS_DATA = [
    "data_nascimento", "data_autorizacao", "data_encaminhamento", "data_consulta_pre",
    "data_admissao", "data_alta", "data_resultado_ap", "data_consulta_pos_1", "data_consulta_pos_2",
]

REGRAS_GLOSA_TOTAL = {"R01", "R03", "R23", "R24"}


def para_data(v) -> date | None:
    if v is None or v == "" or v == "-":
        return None
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def iniciais(nome: str) -> str:
    partes = [p for p in (nome or "").split() if p]
    return ".".join(p[0].upper() for p in partes) + ("." if partes else "")


@dataclass
class Caso:
    """Tudo que as regras precisam saber sobre um atendimento."""
    id: int | None
    at: dict                       # campos efetivos (já com as correções do auditor)
    importado: dict                # campos como vieram da planilha
    pacote: Pacote
    docs: dict[str, dict]          # documento_id -> {status, data_documento, motivo_irregularidade, observacao}
    cobrados: dict[str, int]       # sigtap -> qtd cobrada
    extras: list[dict] = field(default_factory=list)
    data_ref: date = field(default_factory=date.today)

    def status(self, doc_id: str) -> str | None:
        return (self.docs.get(doc_id) or {}).get("status")

    def presente(self, doc_id: str) -> bool:
        return self.status(doc_id) == "presente"

    @property
    def conferido(self) -> bool:
        """O auditor já começou a conferir este paciente (passo 2)."""
        status = self.at.get("status")
        if status is None:  # casos montados em teste, sem status
            return any(d.get("status") for d in self.docs.values())
        return status != "nao_iniciado"

    @property
    def valor_cobrado(self) -> float:
        return float(self.at.get("valor_cobrado") or 0)

    @property
    def valor_extras(self) -> float:
        return round(sum(float(e.get("valor_cobrado") or 0) for e in self.extras), 2)

    @property
    def total_cobrado(self) -> float:
        return round(self.valor_cobrado + self.valor_extras, 2)


def montar_caso(at_row: dict, pacote: Pacote, docs: list[dict] | dict, cobrados: list[dict] | dict,
                extras: list[dict] | None = None, data_ref: date | None = None) -> Caso:
    """Monta um Caso a partir das linhas do banco (ou de dicionários de teste)."""
    import json

    importado = dict(at_row)
    correcoes = importado.get("correcoes") or {}
    if isinstance(correcoes, str):
        correcoes = json.loads(correcoes or "{}")
    efetivo = dict(importado)
    for campo, valor in correcoes.items():
        if valor not in (None, ""):
            efetivo[campo] = valor
    for c in CAMPOS_DATA:
        efetivo[c] = para_data(efetivo.get(c))
        importado[c] = para_data(importado.get(c))
    efetivo["correcoes"] = correcoes

    if isinstance(docs, list):
        docs = {d["documento_id"]: d for d in docs}
    if isinstance(cobrados, list):
        cobrados = {c["sigtap"]: int(c["qtd_cobrada"]) for c in cobrados}

    return Caso(
        id=at_row.get("id"), at=efetivo, importado=importado, pacote=pacote,
        docs=docs, cobrados=cobrados, extras=list(extras or []),
        data_ref=data_ref or date.today(),
    )


@dataclass
class ItemCalc:
    sigtap: str
    descricao: str
    prevista: int
    cobrada: int
    presentes: int
    irregulares: int
    valor_unitario: float

    @property
    def aprovada(self) -> int:
        return max(0, min(self.cobrada, self.presentes, self.prevista))

    @property
    def valor_aprovado(self) -> float:
        return round(self.aprovada * self.valor_unitario, 2)

    @property
    def realizada(self) -> int:
        """Itens executados para o IMR 3 e a coluna O (independe de cobrança)."""
        return min(self.presentes, self.prevista)


def calculo_base(caso: Caso) -> tuple[list[ItemCalc], float, float]:
    """Devolve (itens, aprovado proposto, glosa proposta) do pacote, sem os extras."""
    itens = []
    for it in caso.pacote.itens:
        presentes = sum(1 for d in it.documentos if caso.presente(d))
        irregulares = sum(1 for d in it.documentos if caso.status(d) == "irregular")
        itens.append(ItemCalc(
            sigtap=it.sigtap, descricao=it.descricao, prevista=it.qtd_prevista,
            cobrada=caso.cobrados.get(it.sigtap, 0), presentes=presentes,
            irregulares=irregulares, valor_unitario=it.valor(caso.data_ref),
        ))
    aprovado = round(sum(i.valor_aprovado for i in itens), 2)
    aprovado = min(aprovado, caso.valor_cobrado)  # dúvida 11: limitado ao cobrado
    glosa = round(caso.valor_cobrado - aprovado, 2)
    return itens, aprovado, glosa


def itens_realizados(caso: Caso) -> int:
    itens, _, _ = calculo_base(caso)
    return sum(i.realizada for i in itens)


@dataclass
class Resultado:
    total_cobrado: float
    glosa: float
    sobrestado: float
    glosa_total: bool
    glosa_qtd: dict[str, int]        # sigtap -> qtd glosada (para a GACAC)
    sobrestado_qtd: dict[str, int]

    @property
    def aprovado(self) -> float:
        return round(self.total_cobrado - self.glosa - self.sobrestado, 2)


def consolidar(caso: Caso, decisoes: list[dict]) -> Resultado:
    """Aplica as decisões do auditor (só elas valem) sobre o valor cobrado."""
    total = caso.total_cobrado
    validas = [d for d in decisoes if not d.get("orfa")]
    glosar = [d for d in validas if d["decisao"] == "glosar"]
    sobrestar = [d for d in validas if d["decisao"] == "sobrestar"]

    if any(d["regra"] in REGRAS_GLOSA_TOTAL for d in glosar):
        qtd = dict(caso.cobrados)
        for e in caso.extras:
            if e.get("sigtap"):
                qtd[e["sigtap"]] = qtd.get(e["sigtap"], 0) + int(e.get("qtd") or 1)
        return Resultado(total, total, 0.0, True, qtd, {})

    def somar_qtd(lista):
        out: dict[str, int] = {}
        for d in lista:
            if d.get("item_sigtap") and d.get("qtd"):
                out[d["item_sigtap"]] = out.get(d["item_sigtap"], 0) + int(d["qtd"])
        return out

    glosa = min(total, round(sum(float(d.get("valor_final") or 0) for d in glosar), 2))
    sobre = min(round(total - glosa, 2), round(sum(float(d.get("valor_final") or 0) for d in sobrestar), 2))
    return Resultado(total, glosa, sobre, False, somar_qtd(glosar), somar_qtd(sobrestar))


def valor_unitario(p: Parametros, pacote: Pacote, sigtap: str, data_ref: date) -> float:
    it = pacote.item(sigtap)
    if it:
        return it.valor(data_ref)
    fora = p.itens_fora_do_pacote.get(sigtap)
    return float(fora["valor"]) if fora else 0.0
