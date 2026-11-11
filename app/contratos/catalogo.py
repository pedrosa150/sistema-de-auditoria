"""Catálogo de regras e de indicadores do IMR que existem no código (plano geral 3.2).

Cada contrato escolhe, por tela, quais regras do catálogo ficam ativas e com que parâmetros.
Regra nova exige código (entra aqui, com teste); ativar, desativar e parametrizar não.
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
    "R13": {"vasectomia_consulta_pos_dias": "Prazo da consulta pós da vasectomia, em dias"},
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
