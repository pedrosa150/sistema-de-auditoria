"""Catálogo de regras e de indicadores do IMR que existem no código (plano geral 3.2).

Os contratos são cadastrados por desenvolvedores a partir de parametros/contratos/<pasta>/*.yaml (decisão de
13/11/2026: sem regras montáveis por tela). Cada contrato liga ou desliga regras do catálogo no contrato.yaml
(regras.desligadas), e a tabela regra_contrato guarda o mesmo que o núcleo usa (revisão v6, 2.1).
Regra nova exige código (entra aqui, com teste).
As funções das regras ainda são as do núcleo atual (nucleo/regras.py); o porte para dominio/ vem na etapa 3.5.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from nucleo.regras import NOMES_REGRAS

# Versão do código de regras. Entra na assinatura de revalidação junto com a versão dos parâmetros do contrato.
from nucleo.servico import VERSAO_REGRAS  # noqa: F401  (reexportada: a mesma do sistema atual)


@dataclass(frozen=True)
class RegraCatalogo:
    codigo: str
    nome: str
    parametros: dict[str, str] = field(default_factory=dict)   # nome -> descrição (o valor fica no contrato)
    obrigatoria: bool = False                                   # não pode ser desativada (consistência)


# Parâmetros que cada regra aceita. Os valores do HUEB vêm de parametros/contrato.yaml (seção "prazos").
PARAMETROS_REGRA: dict[str, dict[str, str]] = {
    "R02": {"autorizacao_validade_dias": "Validade da chave de autorização, em dias"},
    "R03": {"idade_minima": "Idade mínima do paciente, em anos"},
    # R13: o prazo é por pacote (pacotes.yaml, prazo_consulta_pos; às vezes em dias úteis), não do contrato
    "R13": {"prazos_consulta_pos": "Prazos da consulta pós por pacote: {pacote: [{documento, dias, uteis}]}"},
    "R15": {"encaminhamento_consulta_dias": "Prazo entre o encaminhamento e a 1ª consulta, em dias",
            "consulta_cirurgia_dias": "Prazo entre a consulta pré e a cirurgia, em dias"},
    "R19": {"tc_previa_dias": "TC prévia: só paga se o exame anterior tiver mais de N dias",
            "usg_previa_dias": "USG prévia: só paga se o exame anterior tiver mais de N dias"},
}
OBRIGATORIAS = {"R00", "R22"}   # paciente não conferido e datas impossíveis: travas de consistência

REGRAS: dict[str, RegraCatalogo] = {
    c: RegraCatalogo(c, nome, PARAMETROS_REGRA.get(c, {}), c in OBRIGATORIAS) for c, nome in NOMES_REGRAS.items()
}

INDICADORES: dict[int, str] = {
    1: "imr1_tempo_medio",
    2: "imr2_ouvidoria",
    3: "imr3_itens_executados",
    4: "imr4_complicacoes",
}
# IMR 3 com outra base (contrato.yaml, imr[].base): Ginecologia 058167/2026 conta as consultas pós (cl. 7.1.3)
INDICADORES_POR_BASE: dict[tuple[int, str], str] = {(3, "consultas_pos"): "imr3_consultas_pos"}


def indicador(ind: dict) -> str:
    """Id do indicador no catálogo para uma entrada do contrato.yaml (imr[])."""
    return INDICADORES_POR_BASE.get((ind["id"], ind.get("base")), INDICADORES[ind["id"]])


def regras_do_contrato(contrato_yaml: dict, pacotes_yaml: dict) -> dict[str, tuple[bool, dict]]:
    """codigo -> (ativa, parâmetros) como o núcleo usa: desligadas no contrato.yaml; prazos do contrato; R13 por
    pacote (revisão v6, 2.1)."""
    desligadas = set((contrato_yaml.get("regras") or {}).get("desligadas") or [])
    prazos = contrato_yaml.get("prazos") or {}
    out = {}
    for codigo, regra in REGRAS.items():
        params = {k: prazos[k] for k in regra.parametros if k in prazos}
        if codigo == "R13":
            por_pacote = {}
            for pac in pacotes_yaml.get("pacotes") or []:
                cfg = pac.get("prazo_consulta_pos")
                if cfg:
                    por_pacote[str(pac["id"])] = list(cfg) if isinstance(cfg, list) else [cfg]
            params = {"prazos_consulta_pos": por_pacote} if por_pacote else {}
        out[codigo] = (codigo in OBRIGATORIAS or codigo not in desligadas, params)
    return out
