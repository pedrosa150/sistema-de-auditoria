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
# Um contrato = uma pasta com pacotes.yaml, documentos.yaml, contrato.yaml e frases.yaml.
# O nome da pasta é o identificador do contrato (número com "-" no lugar da "/").
PASTA_CONTRATOS = PASTA_PARAMETROS / "contratos"
CONTRATO_PADRAO = "055041-2025"   # HUEB: o primeiro contrato, usado quando nenhum é indicado


def pasta_contrato(contrato_id: str) -> Path:
    return PASTA_CONTRATOS / contrato_id


def contratos_disponiveis() -> list[str]:
    """Identificadores dos contratos cadastrados (pastas com contrato.yaml), na ordem do nome."""
    if not PASTA_CONTRATOS.is_dir():
        return []
    return sorted(p.name for p in PASTA_CONTRATOS.iterdir() if (p / "contrato.yaml").is_file())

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
    # Um documento comprova todas as unidades cobradas do item (Otorrino 057933/2026: a descrição cirúrgica comprova as
    # 2 turbinectomias e o laudo do AP os 2 exames; turbinectomia unilateral sem glosa, Pedro, 14/12/2026)
    uma_prova_para_todas: bool = False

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
    # Regras que dependem do pacote (antes presas ao "pacote 1/2/3" do HUEB no código):
    item_regra_propria: dict | None = None        # R11: {sigtap, documento} — item glosado pela própria regra
    consulta_apos_resultado: dict | None = None   # R12: {consulta, resultado} — consulta só depois do laudo
    # R13: {documento, dias, clausula, uteis?} — consulta pós até N dias; ou uma LISTA desses (uma por consulta pós,
    # contrato 058167/2026). Use prazos_consulta_pos para ler.
    prazo_consulta_pos: dict | list | None = None
    variante_unilateral: dict | None = None       # R26/R28: {item, sigtap, descricao, valor, clausula}
    # Palavras da coluna OBSERVAÇÃO da planilha que declaram a cobrança de um item: sigtap -> [palavras]
    palavras_itens: dict = field(default_factory=dict)
    # Sem coluna OBSERVAÇÃO, os itens cobrados vêm no texto do PROCEDIMENTO (Lago Sul - Cabeça e Pescoço:
    # "TIREOIDECTOMIA TOTAL +3 Consultas + OCI + Exame Anatomo Patologico"). Desligado nos demais contratos.
    itens_no_procedimento: bool = False
    # Valor acima do pacote que a OBSERVAÇÃO explica como exame cobrado pela tabela SIGTAP (São Mateus: TSH e T4 livre,
    # cl. 4.7.1.5): {tipo, palavras}. O importador grava a sobra como item extra. Desligado nos demais contratos.
    excedente_como_extra: dict | None = None
    # Códigos e documento que as regras usam (revisão v3, 2.2). Os padrões são os da SES/DF (HUEB e vascular).
    item_consulta: str = "03.01.01.007-2"          # consulta especializada (R12, R14, tela de itens, OBSERVAÇÃO)
    item_oci: str = "09.02.01.001-8"               # OCI de risco cirúrgico (R09, R10)
    documento_consulta_pre: str = "anamnese_pre"   # consulta pré-operatória (R14)
    # Itens fora do pacote pagos pela tabela SIGTAP e cobrados na mesma linha (Otorrino 057933/2026: videoendoscopia
    # nasal e OCI): sigtap -> {tipo, valor, palavras} vira item extra; {do_pacote: true} é item do próprio pacote
    # citado na célula (turbinectomia). Desligado nos demais contratos.
    extras_por_sigtap: dict = field(default_factory=dict)
    # Linha só com o SIGTAP de um item (a consulta do paciente devolvido à regulação) é este pacote, com cobrança
    # parcial (Otorrino 057933/2026). Desligado nos demais contratos.
    aceita_sigtap_de_item: bool = False

    @property
    def curto(self) -> str:
        return self.nome_curto or self.nome

    @property
    def prazos_consulta_pos(self) -> list[dict]:
        """Prazos das consultas pós (R13), sempre como lista. Um prazo só (HUEB, vascular) = lista de um."""
        cfg = self.prazo_consulta_pos
        if not cfg:
            return []
        return list(cfg) if isinstance(cfg, list) else [cfg]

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

    def documentos_dos_itens(self) -> list[str]:
        """Documentos que comprovam os itens do pacote, na ordem dos itens."""
        return [d for it in self.itens for d in it.documentos]

    def consulta_pos_final(self) -> str:
        """Documento da última consulta pós-operatória prevista (a 2ª, quando o pacote tem duas)."""
        docs = self.documentos_dos_itens()
        return "consulta_pos_2" if "consulta_pos_2" in docs else "consulta_pos_1"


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
    # Só vale para paciente operado: sem a cirurgia cobrada (devolvido à regulação), não é cobrado (Otorrino)
    so_com_cirurgia: bool = False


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
    contrato_id: str = ""
    # contrato.yaml, seção "regras": desligadas (lista), clausulas / nomes / textos por código de regra
    regras: dict = field(default_factory=dict)
    pasta: Path | None = None
    # contrato.yaml, imr_pacientes: quem entra no IMR quando o contrato manda diferente do padrão (Otorrino 057933/2026,
    # cl. 7.1.3: glosa total não sai; só os operados nos denominadores). Vazio = padrão (Pedro, 08/12/2026).
    imr_pacientes: dict = field(default_factory=dict)
    # contrato.yaml, relatorio: opções do relatório analítico (Otorrino: pontos_esclarecimento no item 5)
    opcoes_relatorio: dict = field(default_factory=dict)

    def regra_ligada(self, codigo: str) -> bool:
        return codigo not in (self.regras.get("desligadas") or [])

    def clausula(self, codigo: str, padrao: str) -> str:
        return (self.regras.get("clausulas") or {}).get(codigo, padrao)

    def texto_regra(self, codigo: str, padrao: str) -> str:
        return (self.regras.get("textos") or {}).get(codigo, padrao)

    @property
    def rotulo_contrato(self) -> str:
        """"Hospital HUEB · Urologia": como o contrato aparece no topo da tela e na escolha de contrato."""
        return f"{self.contrato.get('hospital_curto') or self.contrato.get('hospital', '')} · "                f"{(self.contrato.get('especialidade') or '').capitalize()}"

    def situacao_contrato_planilha(self, numero: str | None) -> str:
        """Número do contrato lido no cabeçalho da planilha × o deste contrato: "igual", "aceito" (erro conhecido do
        hospital, em contrato.yaml numeros_aceitos_na_planilha; importa com aviso) ou "outro" (importação bloqueada).
        Planilha sem número no cabeçalho conta como "igual", como antes."""
        if not numero or numero == self.contrato.get("numero"):
            return "igual"
        if numero in (self.contrato.get("numeros_aceitos_na_planilha") or []):
            return "aceito"
        return "outro"

    def pacote_por_sigtap(self, sigtap: str) -> Pacote | None:
        sigtap = (sigtap or "").strip()
        for p in self.pacotes.values():
            if p.sigtap_principal == sigtap:
                return p
        # Otorrino (057933/2026): a linha do paciente devolvido à regulação traz só o SIGTAP da consulta
        for p in self.pacotes.values():
            if p.aceita_sigtap_de_item and sigtap and p.item(sigtap):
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


def _ler(nome: str, pasta: Path) -> dict:
    with open(pasta / nome, encoding="utf-8") as f:
        return yaml.safe_load(f)


ARQUIVO_FERIADOS = PASTA_PARAMETROS / "feriados.yaml"   # comum a todos os contratos (nucleo/calendario.py)


def _feriados_raw() -> dict:
    """Conteúdo de parametros/feriados.yaml (vazio se o arquivo não existir)."""
    if not ARQUIVO_FERIADOS.is_file():
        return {}
    cru = _ler(ARQUIVO_FERIADOS.name, ARQUIVO_FERIADOS.parent) or {}
    # Data sem aspas no YAML (2026-12-24: véspera) vira date: chaves sempre em texto (assinatura em JSON, calendário)
    return {secao: ({str(k): v for k, v in itens.items()} if isinstance(itens, dict) else itens)
            for secao, itens in cru.items()}


def carregar(pasta: Path | str | None = None) -> Parametros:
    """Lê os YAML de um contrato. pasta: a pasta do contrato, ou o identificador dele ("055052-2025");
    sem nada, o contrato padrão (HUEB). Não altera nenhum padrão global."""
    if pasta is None:
        pasta = pasta_contrato(CONTRATO_PADRAO)
    elif isinstance(pasta, str) and not Path(pasta).is_dir():
        pasta = pasta_contrato(pasta)
    pasta = Path(pasta)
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
                uma_prova_para_todas=bool(i.get("uma_prova_para_todas", False)),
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
            item_regra_propria=p.get("item_regra_propria"),
            consulta_apos_resultado=p.get("consulta_apos_resultado"),
            prazo_consulta_pos=p.get("prazo_consulta_pos"),
            variante_unilateral=p.get("variante_unilateral"),
            palavras_itens=dict(p.get("palavras_itens") or {}),
            itens_no_procedimento=bool(p.get("itens_no_procedimento", False)),
            excedente_como_extra=p.get("excedente_como_extra"),
            extras_por_sigtap=dict(p.get("extras_por_sigtap") or {}),
            aceita_sigtap_de_item=bool(p.get("aceita_sigtap_de_item", False)),
            **{k: str(p[k]) for k in ("item_consulta", "item_oci", "documento_consulta_pre") if p.get(k)},
        )

    documentos = {}
    for ordem, d in enumerate(doc_raw["documentos"]):
        documentos[d["id"]] = DocumentoTipo(
            id=d["id"], nome=d["nome"], escopo=d["escopo"], pacotes=tuple(d["pacotes"]),
            clausula=d.get("clausula", ""), ordem=ordem, efeito=d.get("efeito"),
            fonte=d.get("fonte"), pede_data=bool(d.get("pede_data", False)), padrao=d.get("padrao"),
            so_com_cirurgia=bool(d.get("so_com_cirurgia", False)),
        )

    return Parametros(
        pacotes=pacotes,
        documentos=documentos,
        itens_fora_do_pacote=pac_raw.get("itens_fora_do_pacote", {}),
        contrato=con_raw["contrato"],
        prazos=con_raw["prazos"],
        imr={i["id"]: i for i in con_raw["imr"]},
        frases=frases,
        # feriados.yaml entra na assinatura de todos os contratos (revisão v4, 1.2): feriado novo revalida os prazos
        # em dias úteis das competências abertas.
        assinatura=hashlib.sha256(json.dumps([pac_raw, doc_raw, con_raw, frases, _feriados_raw()], sort_keys=True,
                                             default=str, ensure_ascii=False).encode("utf-8")).hexdigest()[:16],
        contrato_id=pasta.name,
        regras=dict(con_raw.get("regras") or {}),
        pasta=pasta,
        imr_pacientes=dict(con_raw.get("imr_pacientes") or {}),
        opcoes_relatorio=dict(con_raw.get("relatorio") or {}),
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
