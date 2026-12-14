"""IMR — Instrumento de Medição de Resultado (seção 5, cl. 7.1.3).

Tudo é guardado em PERCENTUAL (0–100), para não repetir o erro das planilhas
atuais, que comparam uma fração (0,067) com um percentual (3).
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from .calculo import Caso, itens_previstos, itens_realizados, sem_cirurgia_cobrada
from .parametros import Parametros


CENTAVO = Decimal("0.01")


@dataclass
class Indicador:
    id: int
    nome: str
    meta: str
    numerador: float
    denominador: float
    resultado: float          # dias (IMR 1) ou percentual (IMR 2, 3, 4)
    unidade: str
    conforme: bool
    desconto: float           # fração: 0.04 = 4%
    memoria: str


@dataclass
class ResultadoIMR:
    indicadores: list[Indicador]
    aprovado: float

    @property
    def percentual(self) -> float:
        return round(sum(i.desconto for i in self.indicadores), 4)

    @property
    def desconto(self) -> float:
        # Fração de centavo inevitável (inventário I1). Pedro, 11/11/2026: empate arredonda para cima,
        # como o ROUND do Excel que a saída 1 grava. Conta em Decimal a partir do texto dos valores,
        # para o empate não sumir no erro binário do float.
        exato = Decimal(repr(round(self.aprovado, 2))) * Decimal(repr(self.percentual))
        return float(exato.quantize(CENTAVO, rounding=ROUND_HALF_UP))

    @property
    def a_pagar(self) -> float:
        # Mesmo arredondamento da aba jul/26 do HUEB: ROUND(W48,2)-ROUND(W50,2)
        return float(Decimal(repr(round(self.aprovado, 2))) - Decimal(repr(self.desconto)))


def dias_consulta_cirurgia(caso: Caso) -> int | None:
    """IMR 1: dias da consulta pré até a cirurgia (descrição cirúrgica; sem ela, a admissão). Sem consulta pré ou sem
    data da cirurgia, o paciente fica fora da média; negativo conta como 0 (Pedro, 26/11/2026; dúvida 12)."""
    from .regras import data_da_cirurgia
    pre, cir = caso.at.get("data_consulta_pre"), data_da_cirurgia(caso)[0]
    if pre is None or cir is None:
        return None
    return max(0, (cir - pre).days)


def consultas_pos(casos: list[Caso], cfg: dict) -> tuple[int, int]:
    """(realizadas, previstas) das consultas pós (IMR 3 do contrato 058167/2026, cl. 7.1.3).
    Prevista = consulta pós do pacote; realizada = documento recebido (Caso.presente). Não comparecimento
    ou recusa com justificativa comprovada (documento marcado "não se aplica" na conferência) sai da conta
    (nota ** da cl. 7.1.3; Pedro, 24/11/2026)."""
    docs = cfg.get("documentos") or ["consulta_pos_1", "consulta_pos_2"]
    feitas = previstas = 0
    for c in casos:
        do_pacote = c.pacote.documentos_dos_itens()
        for d in docs:
            if d not in do_pacote or c.status(d) == "nao_se_aplica":
                continue
            previstas += 1
            feitas += c.presente(d)          # mesmo critério do IMR 3 por itens (calculo_base.presentes)
    return feitas, previstas


def calcular(casos: list[Caso], aprovado: float, reclamacoes: int, p: Parametros, fora: int = 0) -> ResultadoIMR:
    """casos: só os pacientes que entram no IMR (servico.calcular_imr tira os de glosa total);
    fora: quantos ficaram de fora, para a memória de cálculo dizer."""
    cfg = p.imr
    nota = f" ({fora} paciente{'s' if fora > 1 else ''} com glosa total fora da conta)" if fora else ""
    todos = casos
    so_operados = (p.imr_pacientes or {}).get("so_operados")
    if so_operados:
        # Otorrino (057933/2026; Pedro, 14/12/2026): os indicadores contam as cirurgias (39 − 17 devolvidos à
        # regulação = 22 em Outubro/26, como a memória das auditoras)
        casos = [c for c in todos if not sem_cirurgia_cobrada(c)]
        nao_op = len(todos) - len(casos)
        if nao_op:
            nota = f" ({nao_op} paciente{'s' if nao_op > 1 else ''} não operado{'s' if nao_op > 1 else ''} fora da conta)"
    n = len(casos)

    # IMR 1 — tempo médio
    dias = [d for d in (dias_consulta_cirurgia(c) for c in casos) if d is not None]
    soma = sum(dias)
    media = round(soma / len(dias), 2) if dias else 0.0
    ok1 = media <= cfg[1]["limite"]
    i1 = Indicador(1, cfg[1]["nome"], cfg[1]["meta"], soma, len(dias), media, "dias", ok1,
                   0.0 if ok1 else cfg[1]["desconto"],
                   f"Σ(cirurgia − consulta pré) = {soma} dias ÷ {len(dias)} pacientes = {media:.2f} dias{nota}")

    # IMR 2 — ouvidoria
    pct2 = round(reclamacoes / n * 100, 2) if n else 0.0
    ok2 = pct2 <= cfg[2]["limite"]
    i2 = Indicador(2, cfg[2]["nome"], cfg[2]["meta"], reclamacoes, n, pct2, "%", ok2,
                   0.0 if ok2 else cfg[2]["desconto"],
                   f"{reclamacoes} reclamações ÷ {n} cirurgias × 100 = {pct2:.2f}%{nota}")

    # IMR 3 — itens executados (HUEB, vascular) ou consultas pós realizadas (058167/2026, contrato.yaml base)
    if cfg[3].get("base") == "consultas_pos":
        exec_, prev = consultas_pos(casos, cfg[3])
        texto3 = "consultas pós realizadas ÷ {prev} previstas"
    else:
        exec_ = sum(itens_realizados(c) for c in casos)
        prev = sum(itens_previstos(c) for c in casos)
        texto3 = "itens executados ÷ {prev} previstos"
    pct3 = round(exec_ / prev * 100, 2) if prev else 100.0
    if pct3 >= 100:
        d3 = 0.0
    elif pct3 > cfg[3]["faixa_intermediaria_minimo"] or (
            cfg[3].get("faixa_intermediaria_inclui_minimo") and pct3 >= cfg[3]["faixa_intermediaria_minimo"]):
        # HUEB: acima de 79%; vascular: a partir de 85% inclusive (contrato.yaml)
        d3 = cfg[3]["desconto_intermediario"]
    else:
        d3 = cfg[3]["desconto_baixo"]
    i3 = Indicador(3, cfg[3]["nome"], cfg[3]["meta"], exec_, prev, pct3, "%", d3 == 0, d3,
                   f"{exec_} {texto3.format(prev=prev)} × 100 = {pct3:.2f}%{nota}")

    # IMR 4 — complicações
    # Otorrino: complicação de paciente não operado (intubação falha, cirurgia suspensa) entra no numerador, como
    # na memória das auditoras de Outubro/26 (3/22); o denominador continua os operados (Pedro, 14/12/2026)
    base4 = todos if so_operados and (p.imr_pacientes or {}).get("complicacao_de_nao_operado") else casos
    comp = sum(1 for c in base4 if c.at.get("houve_complicacao"))
    pct4 = round(comp / n * 100, 2) if n else 0.0
    ok4 = pct4 <= cfg[4]["limite"]
    i4 = Indicador(4, cfg[4]["nome"], cfg[4]["meta"], comp, n, pct4, "%", ok4,
                   0.0 if ok4 else cfg[4]["desconto"],
                   f"{comp} pacientes com complicação ÷ {n} × 100 = {pct4:.2f}%{nota}")

    return ResultadoIMR([i1, i2, i3, i4], aprovado)
