"""Carrega os arquivos YAML de parâmetros do contrato.

Nada aqui depende do Streamlit nem do banco: o núcleo inteiro pode ser testado
com pytest e reaproveitado numa futura versão web.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path

import yaml

PASTA_PARAMETROS = Path(__file__).resolve().parent.parent / "parametros"

STATUS_DOC = ["presente", "ausente", "irregular", "nao_se_aplica"]
ROTULO_STATUS = {
    None: "—",
    "presente": "Presente",
    "ausente": "Ausente",
    "irregular": "Irregular",
    "nao_se_aplica": "Não se aplica",
}


@dataclass(frozen=True)
class Preco:
    valor: float
    inicio: date
    fim: date | None = None


@dataclass(frozen=True)
class Item:
    sigtap: str
    descricao: str
    qtd_prevista: int
    precos: tuple[Preco, ...]
    documentos: tuple[str, ...]
    base: str

    def valor(self, data_ref: date | None = None) -> float:
        """Preço vigente na data de referência (a competência)."""
        data_ref = data_ref or date.today()
        vigentes = [p for p in self.precos
                    if p.inicio <= data_ref and (p.fim is None or data_ref <= p.fim)]
        if vigentes:
            return sorted(vigentes, key=lambda p: p.inicio)[-1].valor
        # Sem preço vigente (buraco entre vigências): o mais recente que já começou (plano M4).
        # A importação avisa quando isso acontece (Pacote.itens_sem_preco_vigente).
        iniciados = [p for p in self.precos if p.inicio <= data_ref]
        if iniciados:
            return sorted(iniciados, key=lambda p: p.inicio)[-1].valor
        # Competência anterior ao primeiro preço: o primeiro.
        return sorted(self.precos, key=lambda p: p.inicio)[0].valor

    def tem_preco_vigente(self, data_ref: date) -> bool:
        return any(p.inicio <= data_ref and (p.fim is None or data_ref <= p.fim) for p in self.precos)


@dataclass(frozen=True)
class Pacote:
    id: int
    nome: str
    procedimento: str
    titulo_gacac: str
    palavra_chave_procedimento: str
    sigtap_principal: str
    valor_total: float
    qtd_anual: int
    internacao_minima_h: int
    clausula_internacao: str
    tem_oci: bool
    itens: tuple[Item, ...]
    nome_curto: str = ""          # usado em filtros e etiquetas (sem ele, o nome)

    @property
    def curto(self) -> str:
        return self.nome_curto or self.nome

    @property
    def qtd_itens(self) -> int:
        return sum(i.qtd_prevista for i in self.itens)

    def item(self, sigtap: str) -> Item | None:
        return next((i for i in self.itens if i.sigtap == sigtap), None)

    def item_do_documento(self, doc_id: str) -> Item | None:
        return next((i for i in self.itens if doc_id in i.documentos), None)

    def itens_sem_preco_vigente(self, data_ref: date) -> list[Item]:
        return [i for i in self.itens if not i.tem_preco_vigente(data_ref)]

    def valor_contratual(self, data_ref: date | None = None) -> float:
        return round(sum(i.qtd_prevista * i.valor(data_ref) for i in self.itens), 2)


@dataclass(frozen=True)
class DocumentoTipo:
    id: str
    nome: str
    escopo: str  # "item" ou "geral"
    pacotes: tuple[int, ...]
    clausula: str
    ordem: int
    efeito: str | None = None
    fonte: str | None = None
    pede_data: bool = False
    padrao: str | None = None


@dataclass
class Parametros:
    pacotes: dict[int, Pacote]
    documentos: dict[str, DocumentoTipo]
    itens_fora_do_pacote: dict[str, dict]
    contrato: dict
    prazos: dict
    imr: dict[int, dict]
    frases: dict
    _por_sigtap: dict[str, int] = field(default_factory=dict)
    # Impressão digital do conteúdo dos YAML (plano geral 1.10): muda quando um preço, prazo, efeito ou
    # frase muda; não muda com comentários ou quebras de linha. Usada por servico.atualizar_regras.
    assinatura: str = ""

    def pacote_por_sigtap(self, sigtap: str) -> Pacote | None:
        sigtap = (sigtap or "").strip()
        for p in self.pacotes.values():
            if p.sigtap_principal == sigtap:
                return p
        return None

    def documentos_do_pacote(self, pacote_id: int, escopo: str | None = None) -> list[DocumentoTipo]:
        docs = [d for d in self.documentos.values() if pacote_id in d.pacotes]
        if escopo:
            docs = [d for d in docs if d.escopo == escopo]
        return sorted(docs, key=lambda d: d.ordem)


def _data(txt) -> date | None:
    if txt is None:
        return None
    if isinstance(txt, date):
        return txt
    return date.fromisoformat(str(txt))


def _ler(nome: str, pasta: Path | None = None) -> dict:
    with open((pasta or PASTA_PARAMETROS) / nome, encoding="utf-8") as f:
        return yaml.safe_load(f)


def carregar(pasta: Path | None = None) -> Parametros:
    """Lê os YAML da pasta indicada (padrão: parametros/) sem alterar o padrão global."""
    pasta = Path(pasta) if pasta else None
    pac_raw = _ler("pacotes.yaml", pasta)
    doc_raw = _ler("documentos.yaml", pasta)
    con_raw = _ler("contrato.yaml", pasta)
    frases = _ler("frases.yaml", pasta)

    pacotes = {}
    for p in pac_raw["pacotes"]:
        itens = tuple(
            Item(
                sigtap=i["sigtap"],
                descricao=i["descricao"],
                qtd_prevista=int(i["qtd_prevista"]),
                precos=tuple(Preco(float(pr["valor"]), _data(pr["inicio"]), _data(pr.get("fim")))
                             for pr in i["precos"]),
                documentos=tuple(i["documentos"]),
                base=i.get("base", ""),
            )
            for i in p["itens"]
        )
        pacotes[p["id"]] = Pacote(
            id=p["id"], nome=p["nome"], procedimento=p["procedimento"],
            titulo_gacac=p["titulo_gacac"],
            palavra_chave_procedimento=p["palavra_chave_procedimento"],
            sigtap_principal=p["sigtap_principal"], valor_total=float(p["valor_total"]),
            qtd_anual=int(p["qtd_anual"]), internacao_minima_h=int(p["internacao_minima_h"]),
            clausula_internacao=p["clausula_internacao"], tem_oci=bool(p["tem_oci"]), itens=itens,
            nome_curto=p.get("nome_curto", ""),
        )

    documentos = {}
    for ordem, d in enumerate(doc_raw["documentos"]):
        documentos[d["id"]] = DocumentoTipo(
            id=d["id"], nome=d["nome"], escopo=d["escopo"], pacotes=tuple(d["pacotes"]),
            clausula=d.get("clausula", ""), ordem=ordem, efeito=d.get("efeito"),
            fonte=d.get("fonte"), pede_data=bool(d.get("pede_data", False)), padrao=d.get("padrao"),
        )

    return Parametros(
        pacotes=pacotes,
        documentos=documentos,
        itens_fora_do_pacote=pac_raw.get("itens_fora_do_pacote", {}),
        contrato=con_raw["contrato"],
        prazos=con_raw["prazos"],
        imr={i["id"]: i for i in con_raw["imr"]},
        frases=frases,
        assinatura=hashlib.sha256(json.dumps([pac_raw, doc_raw, con_raw, frases], sort_keys=True, default=str,
                                             ensure_ascii=False).encode("utf-8")).hexdigest()[:16],
    )


@lru_cache(maxsize=1)
def padrao() -> Parametros:
    return carregar()


def brl(valor: float | None) -> str:
    """Formata em reais: 1234.5 -> 'R$ 1.234,50'."""
    if valor is None:
        return "-"
    s = f"{abs(valor):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"-R$ {s}" if valor < 0 else f"R$ {s}"
