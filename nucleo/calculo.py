"""Cálculo base de cada paciente (seção 4.1) e consolidação das decisões.

qtd aprovada_i = min(cobrada_i, comprovada_i, prevista_i)
aprovado       = Σ qtd aprovada_i × valor contratual_i   (limitado ao cobrado, dúvida 11)
glosa          = cobrado − aprovado

O cálculo base é só a PROPOSTA. A glosa que vale é a soma das decisões
"glosar" do auditor (função consolidar).
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import date

from .cobranca import docs_cobrados_padrao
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
    "data_cirurgia",
]

# Documento do checklist -> campo de data que ele informa (plano A3).
# Precedência: correção do auditor > data do documento no checklist > data da planilha.
DATA_DO_DOCUMENTO = {
    "anamnese_pre": "data_consulta_pre",
    "consulta_pos_1": "data_consulta_pos_1",
    "consulta_pos_2": "data_consulta_pos_2",
    "anatomopatologico": "data_resultado_ap",
    "descricao_cirurgica": "data_cirurgia",   # a planilha não traz: só o checklist informa (regra R27)
}
# Descrição cirúrgica irregular (ex.: paciente impedido de operar por segurança) não define a data da cirurgia: glosa
# só o item da cirurgia (R06), nunca o total pela R27, e os prazos contam da admissão (Pedro, 11/12/2026).
DATA_SO_SE_REGULAR = {"descricao_cirurgica"}

# R23 (AIH): só a AIH ausente gera glosa total; a irregular (inconsistente) fica sem glosa (SEI 206112288; Pedro,
# 04/12 e 14/12/2026).
REGRAS_GLOSA_TOTAL = {"R01", "R03", "R23", "R24", "R27", "R28"}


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
    docs_cobrados: dict[str, list[str]] = field(default_factory=dict)  # sigtap -> documentos que as unidades cobradas representam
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
    importado = dict(at_row)
    correcoes = importado.get("correcoes") or {}
    if isinstance(correcoes, str):
        correcoes = json.loads(correcoes or "{}")
    if isinstance(docs, list):
        docs = {d["documento_id"]: d for d in docs}

    efetivo = dict(importado)
    for doc_id, campo in DATA_DO_DOCUMENTO.items():
        d = docs.get(doc_id) or {}
        if doc_id in DATA_SO_SE_REGULAR and d.get("status") == "irregular":
            continue
        data_doc = para_data(d.get("data_documento"))
        if data_doc:
            efetivo[campo] = data_doc
    for campo, valor in correcoes.items():
        if valor not in (None, ""):
            efetivo[campo] = valor
    for c in CAMPOS_DATA:
        efetivo[c] = para_data(efetivo.get(c))
        importado[c] = para_data(importado.get(c))
    efetivo["correcoes"] = correcoes
    docs_cobrados: dict[str, list[str]] = {}
    if isinstance(cobrados, list):
        for c in cobrados:
            if c.get("documentos"):
                docs_cobrados[c["sigtap"]] = list(json.loads(c["documentos"]))
        cobrados = {c["sigtap"]: int(c["qtd_cobrada"]) for c in cobrados}
    for sig, q in cobrados.items():   # sem indicação do auditor: deduz da OBSERVAÇÃO da planilha
        if sig not in docs_cobrados:
            docs_cobrados[sig] = docs_cobrados_padrao(pacote, sig, q, importado.get("itens_declarados"))

    return Caso(
        id=at_row.get("id"), at=efetivo, importado=importado, pacote=pacote,
        docs=docs, cobrados=cobrados, docs_cobrados=docs_cobrados, extras=list(extras or []),
        data_ref=data_ref or date.today(),
    )


@dataclass
class ItemCalc:
    sigtap: str
    descricao: str
    prevista: int
    cobrada: int
    presentes: int                 # documentos recebidos (cobrados ou não): IMR 3
    irregulares: int               # entre os documentos cobrados
    valor_unitario: float
    comprovadas: int = 0           # unidades cobradas cujo PRÓPRIO documento foi recebido

    @property
    def aprovada(self) -> int:
        return max(0, min(self.cobrada, self.comprovadas, self.prevista))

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
        cobrados_docs = caso.docs_cobrados.get(it.sigtap, [])
        comprovadas = sum(1 for d in cobrados_docs if caso.presente(d))
        irregulares = sum(1 for d in cobrados_docs if caso.status(d) == "irregular")
        if it.uma_prova_para_todas and it.documentos:
            # Otorrino (057933/2026): a descrição cirúrgica comprova as 2 turbinectomias e o laudo do AP os 2 exames;
            # turbinectomia unilateral não gera glosa (Pedro, 14/12/2026)
            cobrada = caso.cobrados.get(it.sigtap, 0)
            todos = all(caso.presente(d) for d in it.documentos)
            presentes = it.qtd_prevista if todos else 0
            comprovadas = cobrada if todos and cobrados_docs else 0
            irregulares = cobrada if any(caso.status(d) == "irregular" for d in cobrados_docs) else 0
        itens.append(ItemCalc(
            sigtap=it.sigtap, descricao=it.descricao, prevista=it.qtd_prevista,
            cobrada=caso.cobrados.get(it.sigtap, 0), presentes=presentes,
            irregulares=irregulares, valor_unitario=it.valor(caso.data_ref), comprovadas=comprovadas,
        ))
    aprovado = round(sum(i.valor_aprovado for i in itens), 2)
    aprovado = min(aprovado, caso.valor_cobrado)  # dúvida 11: limitado ao cobrado
    glosa = round(caso.valor_cobrado - aprovado, 2)
    return itens, aprovado, glosa


def sem_cirurgia_cobrada(caso: Caso) -> bool:
    """Paciente não operado: a cirurgia (SIGTAP principal) não foi cobrada (HUEB - Cirurgia Geral, 11/2026: só a
    consulta pré e o risco, R$ 230,00)."""
    return any(q > 0 for q in caso.cobrados.values()) and caso.cobrados.get(caso.pacote.sigtap_principal, 0) <= 0


def itens_realizados(caso: Caso) -> int:
    """Itens executados (IMR 3 e saída 1). Paciente não operado conta só entre os itens cobrados (Pedro, 11/12/2026)."""
    itens, _, _ = calculo_base(caso)
    if sem_cirurgia_cobrada(caso):
        return sum(min(i.comprovadas, i.cobrada, i.prevista) for i in itens)   # o documento da unidade cobrada
    return sum(i.realizada for i in itens)


def itens_previstos(caso: Caso) -> int:
    """Itens previstos (IMR 3 e saída 1): o pacote inteiro; no paciente não operado, só o que foi cobrado (Pedro,
    11/12/2026: não derruba o IMR 3)."""
    if sem_cirurgia_cobrada(caso):
        return sum(min(q, caso.pacote.item(s).qtd_prevista) for s, q in caso.cobrados.items() if caso.pacote.item(s))
    return caso.pacote.qtd_itens


@dataclass
class Resultado:
    total_cobrado: float
    glosa: float
    glosa_total: bool
    glosa_qtd: dict[str, int]        # sigtap -> qtd glosada (para a GACAC)
    glosa_valor: dict[str, float] = field(default_factory=dict)       # sigtap -> valor decidido

    @property
    def aprovado(self) -> float:
        return round(self.total_cobrado - self.glosa, 2)


def glosa_total_decidida(d: dict, total: float) -> bool:
    """A decisão glosa o paciente inteiro? Regra de glosa total, ou alerta (sem item) glosado no total cobrado: R29
    e boletim ilegível, "Glosar o total" na Validação (Pedro, 26/11/2026: nesses casos a glosa é sempre do total;
    revisão v6, N.2). Assim a GACAC glosa item a item e a observação usa a frase de glosa total."""
    if d.get("decisao") != "glosar":
        return False
    if d.get("regra") in REGRAS_GLOSA_TOTAL:
        return True
    return not d.get("item_sigtap") and total > 0.005 and float(d.get("valor_final") or 0) >= total - 0.005


def consolidar(caso: Caso, decisoes: list[dict]) -> Resultado:
    """Aplica as decisões do auditor (só elas valem) sobre o valor cobrado.
    Decisão órfã ou desatualizada não vale: o valor dela volta a ser proposta aguardando decisão
    (plano geral 1.4; mesmo critério de servico.decisao_vigente)."""
    total = caso.total_cobrado
    validas = [d for d in decisoes if not d.get("orfa") and not d.get("desatualizada")]
    glosar = [d for d in validas if d["decisao"] == "glosar"]   # sobrestar saiu do sistema (dúvida 23)

    if any(glosa_total_decidida(d, total) for d in glosar):
        qtd = dict(caso.cobrados)
        for e in caso.extras:   # extras sem SIGTAP entram pela chave EXTRA-{tipo} (plano A1)
            chave = chave_extra(e)
            qtd[chave] = qtd.get(chave, 0) + int(e.get("qtd") or 1)
        return Resultado(total, total, True, qtd)

    def somar(lista):
        qtd: dict[str, int] = {}
        valor: dict[str, float] = {}
        for d in lista:
            sig = d.get("item_sigtap")
            if not sig:
                continue     # sem item: fica na linha "Glosas sem item específico" da GACAC
            qtd[sig] = qtd.get(sig, 0) + int(d.get("qtd") or 0)
            valor[sig] = round(valor.get(sig, 0.0) + float(d.get("valor_final") or 0), 2)
        return qtd, valor

    glosa = min(total, round(sum(float(d.get("valor_final") or 0) for d in glosar), 2))
    gq, gv = somar(glosar)
    return Resultado(total, glosa, False, gq, gv)


def teto_do_extra(cfg: dict | None, qtd: int, valor: float) -> tuple[float, int] | None:
    """Quanto o contrato aceita pagar por um extra separado da sobra do pacote (pacotes.yaml, excedente_como_extra com
    valor_unitario e max_qtd; Pedro, 26/11/2026). Devolve (valor devido, unidades aceitas), ou None sem limite.

    As unidades cobradas são a quantidade informada ou as que o valor paga (o que for maior), limitadas ao máximo:
    3 telas de R$ 125 numa hérnia com máximo 2 → devido R$ 250; R$ 200 em 1 tela (não fecha) → devido R$ 125;
    TSH/T4 de R$ 500 com previsto 1 × R$ 20,56 → devido R$ 20,56."""
    unit = float((cfg or {}).get("valor_unitario") or 0)
    if unit <= 0:
        return None
    qtd = max(int(qtd or 1), 1)
    pelo_valor = int(valor / unit + 1e-6)
    unidades = max(qtd, pelo_valor)
    maximo = int((cfg or {}).get("max_qtd") or 0)
    if maximo:
        unidades = min(unidades, maximo)
    return round(min(valor, unidades * unit), 2), unidades


def separar_excedente(sobra: float, cfg: dict | None) -> tuple[float, int]:
    """(valor do extra, quantidade) que a importação separa da sobra acima do pacote. O que passa do teto do contrato
    não vira extra: fica no valor do pacote e a R08 glosa (revisão v6, N.1)."""
    unit = float((cfg or {}).get("valor_unitario") or 0)
    if unit <= 0:
        return round(sobra, 2), 1
    # Telas contadas pelo valor, até o máximo do contrato (Pedro, 11/12/2026; HUEB - Cirurgia Geral, 11/2026): R$ 204 na
    # bilateral = 2 telas de R$ 102, pagas inteiras; R$ 304 = 2 telas, paga R$ 250 e a sobra fica para a R08.
    qtd = max(1, math.ceil(round(sobra / unit, 6)))
    devido, unidades = teto_do_extra(cfg, qtd, sobra)
    return devido, unidades


def chave_extra(e: dict) -> str:
    """Como um item extra aparece na GACAC e nas decisões: pelo SIGTAP, ou EXTRA-{tipo} sem SIGTAP."""
    return e.get("sigtap") or f"EXTRA-{e.get('tipo')}"


def valor_unitario(p: Parametros, pacote: Pacote, sigtap: str, data_ref: date) -> float:
    it = pacote.item(sigtap)
    if it:
        return it.valor(data_ref)
    fora = p.itens_fora_do_pacote.get(sigtap)
    return float(fora["valor"]) if fora else 0.0
