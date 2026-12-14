"""Catálogo de regras R01–R24 (seção 4.3).

Cada regra é uma função pura: recebe o Caso (e o contexto) e devolve uma lista
de Apontamentos. Nenhuma regra glosa sozinha: o apontamento só propõe o efeito,
e quem decide é o auditor (tabela decisao).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .calculo import CAMPOS_CORRIGIVEIS, Caso, calculo_base, teto_do_extra, valor_unitario
from .parametros import Parametros, brl

EFEITOS = {
    "glosa_total": "Glosa total",
    "glosa_item": "Glosa de item",
    "alerta": "Alerta",
    "observacao": "Só observação",
    "bloqueio": "Bloqueio",
}

# Nome de cada regra como o auditor vê na tela e nas planilhas (o código fica só por dentro).
NOMES_REGRAS = {
    "R00": "Paciente não conferido",
    "R01": "SISREG ausente",
    "R02": "Autorização vencida",
    "R03": "Paciente menor de idade",
    "R04": "Possível cobrança duplicada",
    "R05": "Item sem comprovação",
    "R06": "Documento irregular",
    "R07": "Quantidade acima da prevista",
    "R08": "Valor acima do contrato",
    "R09": "OCI cobrada na vasectomia",
    "R10": "Risco cirúrgico sem cardiologista",
    "R11": "Retirada do duplo J não descrita",
    "R12": "2ª consulta pós antes do anatomopatológico",
    "R13": "Consulta pós após 15 dias",
    "R14": "Consulta pré depois da cirurgia",
    "R15": "Prazo de atendimento excedido",
    "R16": "Internação abaixo de 48h",
    "R17": "Divergência planilha × prontuário",
    "R18": "Item extra sem justificativa",
    "R19": "Exame extra com exame prévio recente",
    "R20": "Risco cirúrgico indicou UTI",
    "R21": "Documento geral ausente",
    "R22": "Datas impossíveis",
    "R23": "Espelho da AIH ausente",
    "R24": "Documento com foto ausente",
    "R26": "Cirurgia unilateral cobrada como bilateral",
    "R27": "Cirurgia fora da competência",
    "R28": "Cirurgia sem nenhum lado comprovado",
    "R29": "Consulta pré antes da autorização do SISREG",
    "R30": "Extra acima do previsto no contrato",
}


def nome_regra(codigo: str, p: Parametros | None = None) -> str:
    """Nome da regra; o contrato pode trocar (contrato.yaml, regras.nomes — ex.: prazo da consulta pós)."""
    if p is not None:
        proprio = (p.regras.get("nomes") or {}).get(codigo)
        if proprio:
            return proprio
    return NOMES_REGRAS.get(codigo, codigo)


# Decisão "natural" de cada efeito. Decidir diferente exige justificativa.
DECISAO_PROPOSTA = {
    "glosa_total": "glosar",
    "glosa_item": "glosar",
    "alerta": "aceitar",
    "observacao": "aceitar",
}


@dataclass
class Apontamento:
    regra: str
    efeito: str
    mensagem: str
    clausula: str
    item_sigtap: str | None = None
    qtd: int = 0
    valor_em_risco: float = 0.0
    detalhe: str = ""
    docs: list[str] = field(default_factory=list)   # documentos envolvidos (usado na observação)

    @property
    def chave(self) -> str:
        return f"{self.regra}|{self.item_sigtap or ''}|{self.detalhe}"


@dataclass
class Contexto:
    p: Parametros
    hoje: date
    # outros atendimentos (de qualquer competência) para a R04: [{id, chave_sisreg, aih_planilha, rotulo, nome}]
    historico: list[dict] = field(default_factory=list)


# ---------------------------------------------------------------- utilitários

PADRAO_CLAUSULA = "padrão SES/DF"


def _cl(ctx: "Contexto", codigo: str) -> str:
    """Cláusula da regra no contrato (contrato.yaml, regras.clausulas). Sem ela, o padrão neutro: nunca a
    cláusula de outro contrato (revisão v3, 2.1)."""
    return ctx.p.clausula(codigo, PADRAO_CLAUSULA)


def admissao(caso: "Caso"):
    """Data de admissão para as datas impossíveis (R22, e a proteção da R27) e os prazos admissão × consulta
    (R13, R15). Cliente (16/11/2026): a admissão é a data da autorização do SISREG; o campo continua na tela e,
    preenchido, vale ele; vazio, vale a autorização."""
    return caso.at.get("data_admissao") or caso.at.get("data_autorizacao")


def data_da_cirurgia(caso: "Caso") -> tuple[date | None, str]:
    """(data, origem) da cirurgia: a data da descrição cirúrgica (checklist); sem ela, a admissão. Nunca a autorização
    do SISREG, que não é data de cirurgia. Uma conta só para R02, R03, R13, R14, R15, IMR 1 e a coluna I da saída 1
    (Pedro, 24/11 e 26/11/2026; revisão v6, 1.4)."""
    if caso.at.get("data_cirurgia"):
        return caso.at["data_cirurgia"], "descrição cirúrgica"
    return caso.at.get("data_admissao"), "admissão"


def inicio_dos_prazos(caso: "Caso") -> tuple[date | None, str]:
    """Data da cirurgia para os prazos (R02, R13, R15). Sem descrição nem admissão, a autorização do SISREG
    (cliente, 16/11/2026); a origem vai para o texto ("após a autorização do SISREG")."""
    cir, origem = data_da_cirurgia(caso)
    if cir:
        return cir, origem
    return caso.at.get("data_autorizacao"), "autorização do SISREG"


def depois_de(origem: str) -> str:
    """'após a cirurgia' ou, quando a conta começou na autorização, 'após a autorização do SISREG'."""
    return "após a autorização do SISREG (sem data da cirurgia)" if origem == "autorização do SISREG"         else "após a cirurgia"


def _nao_cobrado_sem_cirurgia(caso: Caso, d) -> bool:
    """Documento que só vale para paciente operado (documentos.yaml, so_com_cirurgia), num paciente sem a cirurgia
    cobrada (Otorrino 057933/2026: devolvido à regulação): não é cobrado, nem bloqueia (Pedro, 14/12/2026)."""
    from .calculo import sem_cirurgia_cobrada
    return bool(d is not None and getattr(d, "so_com_cirurgia", False) and sem_cirurgia_cobrada(caso))


def _dias(a: date | None, b: date | None) -> int | None:
    if a is None or b is None:
        return None
    return (b - a).days


def _unit(ctx: Contexto, caso: Caso, sigtap: str) -> float:
    return valor_unitario(ctx.p, caso.pacote, sigtap, caso.data_ref)


def _doc_nome(ctx: Contexto, doc_id: str) -> str:
    d = ctx.p.documentos.get(doc_id)
    return d.nome if d else doc_id


def _nao_marcado(regra: str, nome_doc: str, doc_id: str, detalhe: str = "") -> Apontamento:
    """Documento sem marcação num paciente já conferido (ex.: documento incluído no YAML depois da
    conferência). Bloqueia em vez de propor glosa: o auditor precisa reconferir (plano A5)."""
    return Apontamento(regra, "bloqueio", f"{nome_doc}: documento não conferido. Reconferir o paciente.",
                       "fluxo (passo 2)", detalhe=detalhe or doc_id, docs=[doc_id])


# ---------------------------------------------------------------- regras

def r00_nao_conferido(caso: Caso, ctx: Contexto):
    """Conferência não iniciada ou não concluída bloqueia o fechamento (plano M1).
    Em conferência as demais regras já rodam, para o auditor ver as glosas enquanto confere."""
    if not caso.conferido:
        return [Apontamento("R00", "bloqueio", "Paciente ainda não conferido (passo 2): abra a conferência e marque o checklist.",
                            "fluxo (passo 2)")]
    if caso.at.get("status") == "em_conferencia":
        return [Apontamento("R00", "bloqueio", "Conferência em andamento: clique em Concluir conferência quando terminar.",
                            "fluxo (passo 2)", detalhe="em_conferencia")]
    return []


def r01_sisreg(caso: Caso, ctx: Contexto):
    out = []
    if not (caso.at.get("chave_sisreg") or "").strip():
        out.append(Apontamento("R01", "glosa_total", "Chave SISREG ausente na cobrança.",
                               _cl(ctx, "R01"),
                               valor_em_risco=caso.total_cobrado, detalhe="chave"))
    elif caso.conferido and caso.status("sisreg") is None:
        out.append(_nao_marcado("R01", "Folha de rosto SISREG", "sisreg", "folha"))
    elif caso.conferido and caso.status("sisreg") in ("ausente", "irregular"):
        st = caso.status("sisreg")
        out.append(Apontamento("R01", "glosa_total", f"Folha de rosto SISREG {st}.",
                               _cl(ctx, "R01"), valor_em_risco=caso.total_cobrado,
                               detalhe="folha", docs=["sisreg"]))
    return out


def r02_autorizacao_vencida(caso: Caso, ctx: Contexto):
    aut, cir = caso.at.get("data_autorizacao"), data_da_cirurgia(caso)[0]
    d = _dias(aut, cir)
    lim = ctx.p.prazos["autorizacao_validade_dias"]
    if d is not None and d > lim:
        return [Apontamento("R02", "alerta", f"Chave vencida há {d - lim} dias (cirurgia {d} dias após a autorização).",
                            _cl(ctx, "R02"))]
    return []


def r03_menor_idade(caso: Caso, ctx: Contexto):
    # idade na data da cirurgia (Pedro, 26/11/2026), nunca na data da auditoria; sem data da cirurgia, a autorização
    # do SISREG; sem nenhuma, o 1º dia da competência
    nasc = caso.at.get("data_nascimento")
    cir = data_da_cirurgia(caso)[0] or caso.at.get("data_autorizacao") or caso.data_ref
    minima = ctx.p.prazos.get("idade_minima")     # sem limite no contrato (054990/2025: qualquer faixa etária)
    if nasc is None or minima is None:
        return []
    idade = cir.year - nasc.year - ((cir.month, cir.day) < (nasc.month, nasc.day))
    if idade < minima:
        return [Apontamento("R03", "glosa_total", f"Paciente com {idade} anos na data da cirurgia.",
                            _cl(ctx, "R03"), valor_em_risco=caso.total_cobrado)]
    return []


def r04_duplicidade(caso: Caso, ctx: Contexto):
    out = []
    chave = (caso.at.get("chave_sisreg") or "").strip()
    aih = (caso.at.get("aih_planilha") or "").strip()
    for h in ctx.historico:
        if h["id"] == caso.id:
            continue
        if chave and (h.get("chave_sisreg") or "").strip() == chave:
            out.append(Apontamento("R04", "alerta",
                                   f"Mesma chave SISREG {chave} em {h['nome']} (competência {h['rotulo']}).",
                                   _cl(ctx, "R04"), detalhe=f"chave-{h['id']}"))
        if aih and (h.get("aih_planilha") or "").strip() == aih:
            out.append(Apontamento("R04", "alerta",
                                   f"Mesma AIH {aih} em {h['nome']} (competência {h['rotulo']}).",
                                   _cl(ctx, "R04"), detalhe=f"aih-{h['id']}"))
    return out


# Itens que têm regra própria e por isso saem da R05 (pacotes.yaml, item_regra_propria: hoje o duplo J, R11).
def _tem_regra_propria(caso: Caso, sigtap: str) -> bool:
    proprio = caso.pacote.item_regra_propria
    return bool(proprio) and proprio["sigtap"] == sigtap


def r05_r06_item_sem_comprovacao(caso: Caso, ctx: Contexto):
    if not caso.conferido:
        return []
    out = []
    itens, _, _ = calculo_base(caso)
    for ic in itens:
        it = caso.pacote.item(ic.sigtap)
        deficit = min(ic.cobrada, ic.prevista) - ic.comprovadas
        cobrados_docs = caso.docs_cobrados.get(ic.sigtap) or list(it.documentos)
        if deficit <= 0:
            continue
        q_irreg = min(deficit, ic.irregulares)
        q_aus = deficit - q_irreg
        if q_irreg:
            docs = [d for d in cobrados_docs if caso.status(d) == "irregular"]
            motivos = "; ".join(f"{_doc_nome(ctx, d)}: {(caso.docs.get(d) or {}).get('motivo_irregularidade') or 'irregular'}"
                                for d in docs)
            out.append(Apontamento("R06", "glosa_item", f"Documento irregular — {motivos}.",
                                   _cl(ctx, "R06"), item_sigtap=ic.sigtap, qtd=q_irreg,
                                   valor_em_risco=round(q_irreg * ic.valor_unitario, 2), docs=docs))
        if q_aus and not _tem_regra_propria(caso, ic.sigtap):
            docs = [d for d in cobrados_docs if caso.status(d) not in ("presente", "irregular")]
            nomes = ", ".join(_doc_nome(ctx, d) for d in docs)
            out.append(Apontamento("R05", "glosa_item",
                                   f"{ic.descricao}: {q_aus} cobrada(s) sem comprovação ({nomes}).",
                                   f"{_cl(ctx, 'R05')}; {it.base}", item_sigtap=ic.sigtap, qtd=q_aus,
                                   valor_em_risco=round(q_aus * ic.valor_unitario, 2), docs=docs))
    return out


SIG_OCI = "09.02.01.001-8"   # padrão; cada pacote diz o seu (Pacote.item_oci)


def excesso_por_item(caso: Caso, ctx: Contexto) -> dict[str, dict]:
    """Excesso de cobrança que se explica por um item específico (plano C3).

    - Quantidade acima da prevista (R07): (cobrada − prevista) × preço do item.
    - OCI cobrada em pacote sem OCI (R09): quantidade × preço da OCI.
    R07, R08 e R09 usam esta mesma conta, então a ordem das regras não importa
    e a R08 só glosa a sobra que nenhum item explica.
    """
    out: dict[str, dict] = {}
    for it in caso.pacote.itens:
        cob = caso.cobrados.get(it.sigtap, 0)
        if cob > it.qtd_prevista:
            exc = cob - it.qtd_prevista
            out[it.sigtap] = {"regra": "R07", "qtd": exc, "valor": round(exc * it.valor(caso.data_ref), 2),
                              "descricao": it.descricao, "cobrada": cob, "prevista": it.qtd_prevista}
    oci = caso.pacote.item_oci
    if not caso.pacote.tem_oci and caso.cobrados.get(oci, 0) > 0:
        q = caso.cobrados[oci]
        out[oci] = {"regra": "R09", "qtd": q, "valor": round(q * _unit(ctx, caso, oci), 2)}
    return out


def r07_qtd_acima_prevista(caso: Caso, ctx: Contexto):
    return [Apontamento("R07", "glosa_item", f"{e['descricao']}: cobradas {e['cobrada']}, previstas {e['prevista']}.",
                        _cl(ctx, "R07"), item_sigtap=sig, qtd=e["qtd"], valor_em_risco=e["valor"], detalhe="excedente")
            for sig, e in excesso_por_item(caso, ctx).items() if e["regra"] == "R07"]


@dataclass
class ContaCobrado:
    """Como o valor cobrado se decompõe (plano geral 1.3). Usada pela R08 e pela tela do paciente."""
    cobrado: float
    contratual: float
    soma_itens: float      # Σ quantidade marcada como cobrada × preço
    explicado: float       # excesso que um item explica (R07, R09)
    sobra: float           # excesso que nenhum item explica (glosa da R08 "diferença"); pode ser negativo

    @property
    def itens_explicam(self) -> bool:
        """Os itens marcados, mais a sobra da R08, fecham com o cobrado? Se não, há marcação errada."""
        return abs(self.soma_itens + max(self.sobra, 0.0) - self.cobrado) <= 0.005


def conta_do_cobrado(caso: Caso, ctx: Contexto, cobrados: dict[str, int] | None = None) -> ContaCobrado:
    """cobrados: quantidades a considerar (a tela passa as que estão sendo editadas); padrão = as do caso."""
    if cobrados is not None:
        from dataclasses import replace
        caso = replace(caso, cobrados={s: int(q) for s, q in cobrados.items() if q})
    contratual = caso.pacote.valor_contratual(caso.data_ref)
    cob = caso.valor_cobrado
    explicado = round(sum(e["valor"] for e in excesso_por_item(caso, ctx).values()), 2)
    soma_itens = round(sum(q * _unit(ctx, caso, s) for s, q in caso.cobrados.items()), 2)
    return ContaCobrado(cob, contratual, soma_itens, explicado, round((cob - contratual) - explicado, 2))


def r08_valor_acima(caso: Caso, ctx: Contexto):
    out = []
    c = conta_do_cobrado(caso, ctx)
    if c.sobra > 0.005:
        if c.explicado:
            msg = (f"Valor cobrado {brl(c.cobrado)} excede o pacote ({brl(c.contratual)}) em {brl(c.sobra)} "
                   f"além dos itens já glosados ({brl(c.explicado)}).")
        else:
            msg = f"Valor cobrado {brl(c.cobrado)} acima do contratual {brl(c.contratual)}."
        out.append(Apontamento("R08", "glosa_item", msg, _cl(ctx, "R08"), valor_em_risco=c.sobra,
                               detalhe="diferenca"))
    if not c.itens_explicam:
        out.append(Apontamento("R08", "alerta",
                               f"Itens marcados como cobrados somam {brl(c.soma_itens)}, mas o valor cobrado é "
                               f"{brl(c.cobrado)}. Ajuste os itens cobrados na conferência.",
                               _cl(ctx, "R08"), detalhe="soma_itens"))
    return out


def r09_oci_vasectomia(caso: Caso, ctx: Contexto):
    e = excesso_por_item(caso, ctx).get(caso.pacote.item_oci)
    if not e:
        return []
    return [Apontamento("R09", "glosa_item", "OCI de risco cirúrgico cobrada em pacote sem OCI.",
                        _cl(ctx, "R09"), item_sigtap=caso.pacote.item_oci, qtd=e["qtd"], valor_em_risco=e["valor"])]


def r10_risco_cardiologista(caso: Caso, ctx: Contexto):
    sig = caso.pacote.item_oci
    if caso.pacote.tem_oci and caso.cobrados.get(sig, 0) and caso.presente("risco_cirurgico") \
            and not caso.at.get("risco_cardiologista", 1):
        return [Apontamento("R10", "glosa_item", "Risco cirúrgico feito por médico sem especialidade em cardiologia.",
                            _cl(ctx, "R10"), item_sigtap=sig, qtd=1,
                            valor_em_risco=_unit(ctx, caso, sig), docs=["risco_cirurgico"])]
    return []


def r11_duplo_j(caso: Caso, ctx: Contexto):
    """Item glosado por regra própria quando o registro dele falta (pacotes.yaml, item_regra_propria: duplo J)."""
    proprio = caso.pacote.item_regra_propria
    if not proprio or not caso.conferido or not caso.cobrados.get(proprio["sigtap"], 0):
        return []
    sig, doc = proprio["sigtap"], proprio["documento"]
    if caso.status(doc) in (None, "ausente"):
        return [Apontamento("R11", "glosa_item", "Retirada do duplo J não descrita.",
                            proprio.get("clausula", PADRAO_CLAUSULA), item_sigtap=sig, qtd=1,
                            valor_em_risco=_unit(ctx, caso, sig), docs=[doc])]
    return []


SIG_CONSULTA = "03.01.01.007-2"   # padrão; cada pacote diz o seu (Pacote.item_consulta)


def _consulta_cobrada(caso: Caso, doc_id: str) -> bool:
    """A consulta comprovada por doc_id está entre as consultas cobradas (cobranca.docs_cobrados)?
    Regra só glosa o que foi cobrado (plano geral 1.2). Não cobrada e fora de prazo: só observação (dúvida 26)."""
    return doc_id in caso.docs_cobrados.get(caso.pacote.item_consulta, [])


def r12_segunda_pos_antes_ap(caso: Caso, ctx: Contexto):
    """Consulta que só vale depois de um laudo (pacotes.yaml, consulta_apos_resultado: no HUEB, a 2ª consulta
    pós da próstata depois do anatomopatológico)."""
    cfg = caso.pacote.consulta_apos_resultado
    if not cfg:
        return []
    from .calculo import DATA_DO_DOCUMENTO, para_data
    doc_consulta, doc_resultado = cfg["consulta"], cfg["resultado"]
    if not caso.presente(doc_consulta):
        return []
    sig = caso.pacote.item_consulta
    pos2 = caso.at.get(DATA_DO_DOCUMENTO.get(doc_consulta, "")) or (caso.docs.get(doc_consulta) or {}).get("data_documento")
    ap = caso.at.get(DATA_DO_DOCUMENTO.get(doc_resultado, "")) or (caso.docs.get(doc_resultado) or {}).get("data_documento")
    pos2, ap = para_data(pos2), para_data(ap)
    if not (pos2 and ap and pos2 < ap):
        return []
    msg = f"2ª consulta pós ({pos2:%d/%m/%Y}) anterior ao resultado do AP ({ap:%d/%m/%Y})."
    if not _consulta_cobrada(caso, doc_consulta):
        return [Apontamento("R12", "observacao", msg[:-1] + "; consulta não cobrada, sem glosa.", cfg.get("clausula", PADRAO_CLAUSULA),
                            detalhe="nao_cobrada", docs=[doc_consulta])]
    return [Apontamento("R12", "glosa_item", msg, cfg.get("clausula", PADRAO_CLAUSULA), item_sigtap=sig, qtd=1,
                        valor_em_risco=_unit(ctx, caso, sig), docs=[doc_consulta])]


def prazo_consulta_pos(caso: Caso, cfg: dict) -> tuple[int | None, int, str]:
    """(dias da cirurgia até a consulta pós, limite, unidade) de um prazo da R13. Também usado pela observação."""
    from .calculo import DATA_DO_DOCUMENTO
    campo = DATA_DO_DOCUMENTO.get(cfg["documento"], "data_consulta_pos_1")
    inicio, fim = inicio_dos_prazos(caso)[0], caso.at.get(campo)
    if cfg.get("uteis"):
        from .calendario import dias_uteis
        return dias_uteis(inicio, fim), int(cfg["dias"]), "dias úteis"
    return _dias(inicio, fim), int(cfg["dias"]), "dias"


def r13_consulta_pos_prazo(caso: Caso, ctx: Contexto):
    """Consulta pós até N dias após a cirurgia (pacotes.yaml, prazo_consulta_pos). Só alerta.
    Com mais de um prazo (058167/2026: 1ª pós em dias úteis, 2ª pós em dias corridos), um alerta por consulta."""
    prazos = caso.pacote.prazos_consulta_pos
    out = []
    for cfg in prazos:
        if caso.conferido and caso.status(cfg.get("documento", "consulta_pos_1")) == "ausente":
            continue   # consulta não apresentada: a data da planilha não foi comprovada (Otorrino, Outubro/26, nº 6)
        d, lim, unid = prazo_consulta_pos(caso, cfg)
        if d is None or d <= lim:
            continue
        apos = depois_de(inicio_dos_prazos(caso)[1])
        if len(prazos) == 1:   # HUEB e vascular: mensagem e chave de sempre (gabaritos)
            out.append(Apontamento("R13", "alerta", f"Consulta pós {d} dias {apos} (limite {lim}).",
                                   cfg.get("clausula", "")))
        else:
            nome = "2ª consulta pós" if cfg["documento"] == "consulta_pos_2" else "1ª consulta pós"
            out.append(Apontamento("R13", "alerta", f"{nome} {d} {unid} {apos} (limite {lim}).",
                                   cfg.get("clausula", ""), detalhe=cfg["documento"], docs=[cfg["documento"]]))
    return out



def r14_pre_depois_cirurgia(caso: Caso, ctx: Contexto):
    pre = caso.at.get("data_consulta_pre")
    cir, origem = data_da_cirurgia(caso)
    doc_pre = caso.pacote.documento_consulta_pre
    if not (pre and cir and pre > cir and caso.presente(doc_pre)):
        return []
    msg = f"Consulta pré-op ({pre:%d/%m/%Y}) posterior à cirurgia ({cir:%d/%m/%Y}, {origem})."
    if not _consulta_cobrada(caso, doc_pre):
        return [Apontamento("R14", "observacao", msg[:-1] + "; consulta não cobrada, sem glosa.",
                            _cl(ctx, "R14"), detalhe="nao_cobrada", docs=[doc_pre])]
    sig = caso.pacote.item_consulta
    return [Apontamento("R14", "glosa_item", msg, _cl(ctx, "R14"), item_sigtap=sig, qtd=1,
                        valor_em_risco=_unit(ctx, caso, sig), docs=[doc_pre])]


def conclusao_pre_operatorio(caso: Caso, p) -> date | None:
    """Conclusão do pré-operatório (Otorrino 057933/2026, cl. 4.5.8.1.5): a data mais tardia entre os documentos de
    contrato.yaml (prazos.cirurgia_inicio_documentos: consulta pré e pré-anestésica, quando recebidos) e o laudo da
    OCI cobrada como extra, quando o auditor informou a data do exame (Pedro, 14/12/2026)."""
    from .calculo import DATA_DO_DOCUMENTO, para_data
    datas = []
    for d in p.prazos.get("cirurgia_inicio_documentos") or []:
        if not caso.presente(d):
            continue
        datas.append(para_data(caso.at.get(DATA_DO_DOCUMENTO.get(d, "")))
                     or para_data((caso.docs.get(d) or {}).get("data_documento")))
    for e in caso.extras:
        if e.get("tipo") == "oci" and e.get("tem_justificativa"):
            datas.append(para_data(e.get("data_exame")))
    datas = [x for x in datas if x]
    return max(datas) if datas else None


def prazo_cirurgia(caso: Caso, p) -> tuple[int | None, int, str, str | None]:
    """(dias até a cirurgia, limite, unidade, documento de início) do prazo da cirurgia na R15.
    Padrão (HUEB, vascular): dias corridos desde a consulta pré. Contrato 058167/2026 (cl. 4.5.27.2.4): dias úteis
    desde a liberação do risco cirúrgico (contrato.yaml, prazos cirurgia_inicio_documento e consulta_cirurgia_uteis)."""
    from .calculo import para_data
    doc = p.prazos.get("cirurgia_inicio_documento")
    inicio = (para_data((caso.docs.get(doc) or {}).get("data_documento")) if doc and caso.presente(doc)
              else None) if doc else caso.at.get("data_consulta_pre")
    if p.prazos.get("cirurgia_inicio_documentos"):
        inicio, doc = conclusao_pre_operatorio(caso, p), "pre_operatorio"
    lim = p.prazos["consulta_cirurgia_dias"]
    if p.prazos.get("consulta_cirurgia_uteis"):
        from .calendario import dias_uteis
        return dias_uteis(inicio, inicio_dos_prazos(caso)[0]), lim, "dias úteis", doc
    return _dias(inicio, inicio_dos_prazos(caso)[0]), lim, "dias", doc


def r15_prazos(caso: Caso, ctx: Contexto):
    out = []
    # O encaminhamento é a autorização do SISREG (cliente, 13/11/2026); o campo "data do encaminhamento" saiu da tela.
    enc, pre = caso.at.get("data_autorizacao"), caso.at.get("data_consulta_pre")
    d1 = _dias(enc, pre)
    l1 = ctx.p.prazos["encaminhamento_consulta_dias"]
    if d1 is not None and d1 > l1:
        out.append(Apontamento("R15", "alerta", f"1ª consulta {d1} dias após a autorização do SISREG (limite {l1}).",
                               _cl(ctx, "R15"), detalhe="enc"))
    d2, l2, unid, doc_inicio = prazo_cirurgia(caso, ctx.p)
    if d2 is not None and d2 > l2:
        if doc_inicio == "pre_operatorio":
            msg = f"Cirurgia {d2} {unid} após a conclusão do pré-operatório (limite {l2})."
        elif doc_inicio:
            msg = f"Cirurgia {d2} {unid} após {_doc_nome(ctx, doc_inicio).lower()} (limite {l2})."
        else:
            msg = f"Cirurgia {d2} dias após a consulta pré (limite {l2}: exames + cirurgia)."
        out.append(Apontamento("R15", "alerta", msg, _cl(ctx, "R15"), detalhe="cir"))
    # Exames pré-operatórios até N dias após a 1ª consulta (contrato.yaml, prazos exames_pre_*; vascular: Doppler)
    l3 = ctx.p.prazos.get("exames_pre_consulta_dias")
    if l3 is not None and pre is not None:
        from .calculo import para_data
        for doc in ctx.p.prazos.get("exames_pre_documentos") or []:
            if not caso.presente(doc):
                continue
            d3 = _dias(pre, para_data((caso.docs.get(doc) or {}).get("data_documento")))
            if d3 is not None and d3 > l3:
                out.append(Apontamento("R15", "alerta",
                                       f"{_doc_nome(ctx, doc)}: {d3} dias após a 1ª consulta (limite {l3}).",
                                       _cl(ctx, "R15"), detalhe=f"exame-{doc}", docs=[doc]))
    return out


def r16_internacao_curta(caso: Caso, ctx: Contexto):
    if caso.pacote.internacao_minima_h <= 0:
        return []
    d = _dias(caso.at.get("data_admissao"), caso.at.get("data_alta"))
    if d is not None and d * 24 < caso.pacote.internacao_minima_h and not (caso.at.get("justificativa_alta_precoce") or "").strip():
        return [Apontamento("R16", "alerta",
                            f"Internação de {d} dia(s), abaixo de {caso.pacote.internacao_minima_h}h, sem justificativa registrada.",
                            caso.pacote.clausula_internacao)]
    return []


def r17_divergencia(caso: Caso, ctx: Contexto):
    """Dado da planilha diferente do prontuário: correção do auditor ou data informada no checklist (plano A3)."""
    from .calculo import DATA_DO_DOCUMENTO

    def fmt(v):
        return v.strftime("%d/%m/%Y") if isinstance(v, date) else (v or "-")

    campos = list(CAMPOS_CORRIGIVEIS) + [c for c in DATA_DO_DOCUMENTO.values() if c not in CAMPOS_CORRIGIVEIS]
    out = []
    for campo in campos:
        original, atual = caso.importado.get(campo), caso.at.get(campo)
        if original in (None, "") or atual in (None, ""):
            continue          # a planilha não traz o dado: não há o que comparar
        if str(original) != str(atual):
            rotulo = CAMPOS_CORRIGIVEIS.get(campo, campo.replace("data_", "data ").replace("_", " "))
            out.append(Apontamento("R17", "observacao",
                                   f"{rotulo}: planilha '{fmt(original)}' × prontuário '{fmt(atual)}'.",
                                   _cl(ctx, "R17"), detalhe=campo))
    return out

TIPOS_EXTRAS_PADRAO = {"tc": "Tomografia de abdome total", "usg": "USG de próstata",
                       "complicacao": "Complicação/intercorrência", "uti": "Diária de UTI"}


def tipos_extras(p: Parametros) -> dict[str, str]:
    """Itens extras (fora do pacote) que o contrato aceita: tipo -> nome (contrato.yaml, regras.tipos_extras)."""
    return dict(p.regras.get("tipos_extras") or TIPOS_EXTRAS_PADRAO)


def _extra_nome(e: dict, p: Parametros | None = None) -> str:
    nomes = {**TIPOS_EXTRAS_PADRAO, **(tipos_extras(p) if p else {})}
    return nomes.get(e.get("tipo"), e.get("tipo") or "Extra")


def _teto(caso: Caso, e: dict) -> tuple[float, int] | None:
    """Teto do contrato para este extra (pacotes.yaml, excedente_como_extra do mesmo tipo), ou None."""
    cfg = caso.pacote.excedente_como_extra
    if not cfg or cfg.get("tipo") != e.get("tipo"):
        return None
    return teto_do_extra(cfg, int(e.get("qtd") or 1), float(e.get("valor_cobrado") or 0))


def r18_r19_extras(caso: Caso, ctx: Contexto):
    out = []
    for e in caso.extras:
        nome = _extra_nome(e, ctx.p)
        valor = float(e.get("valor_cobrado") or 0)
        qtd = int(e.get("qtd") or 1)
        if teto := _teto(caso, e):   # o que passa do teto é da R30; a R18/R19 ficam com o resto (sem glosa dupla)
            valor, qtd = teto[0], min(qtd, teto[1])
        det = f"extra-{e.get('id')}"
        if not e.get("tem_justificativa"):
            # contrato.yaml, regras.extras_sem_comprovante: o que falta por tipo (São Mateus Cirurgia Geral: a tela
            # sem o lacre); sem isso, a frase de sempre ("sem justificativa")
            falta = (ctx.p.regras.get("extras_sem_comprovante") or {}).get(e.get("tipo"), "sem justificativa")
            out.append(Apontamento("R18", "glosa_item", f"{nome} cobrado {falta}.",
                                   _cl(ctx, "R18"), item_sigtap=e.get("sigtap") or f"EXTRA-{e.get('tipo')}",
                                   qtd=qtd, valor_em_risco=valor, detalhe=det))
            continue
        from .calculo import para_data
        previo = para_data(e.get("data_exame_previo"))
        ref = para_data(e.get("data_exame")) or caso.at.get("data_admissao")
        d = _dias(previo, ref)
        lim = {"tc": ctx.p.prazos.get("tc_previa_dias"), "usg": ctx.p.prazos.get("usg_previa_dias")}.get(e.get("tipo"))
        if lim and d is not None and d <= lim:
            out.append(Apontamento("R19", "glosa_item", f"{nome} com exame prévio de {d} dias (pago só acima de {lim}).",
                                   _cl(ctx, "R19"), item_sigtap=e.get("sigtap") or f"EXTRA-{e.get('tipo')}",
                                   qtd=qtd, valor_em_risco=valor, detalhe=det))
    return out


def r30_extra_acima_do_previsto(caso: Caso, ctx: Contexto):
    """Extra separado da sobra do pacote acima do teto do contrato: telas além do máximo, valor que não fecha em telas
    de R$ 125, TSH/T4 acima de R$ 20,56. Glosa a diferença mesmo com o lacre ou o laudo (Pedro, 26/11/2026;
    revisão v6, N.1)."""
    out = []
    cfg = caso.pacote.excedente_como_extra or {}
    for e in caso.extras:
        teto = _teto(caso, e)
        valor = float(e.get("valor_cobrado") or 0)
        if not teto or valor - teto[0] <= 0.005:
            continue
        qtd = int(e.get("qtd") or 1)
        glosa = round(valor - teto[0], 2)
        maximo = cfg.get("max_qtd")
        previsto = f"até {maximo} × {brl(float(cfg['valor_unitario']))}" if maximo else             f"{brl(float(cfg['valor_unitario']))} por unidade"
        out.append(Apontamento(
            "R30", "glosa_item",
            f"{_extra_nome(e, ctx.p)} cobrado {brl(valor)} (qtd {qtd}), acima do previsto no contrato ({previsto}).",
            cfg.get("clausula") or ctx.p.clausula("R30", ctx.p.clausula("R18", PADRAO_CLAUSULA)),
            item_sigtap=e.get("sigtap") or f"EXTRA-{e.get('tipo')}", qtd=max(qtd - teto[1], 0),
            valor_em_risco=glosa, detalhe=f"extra-{e.get('id')}"))
    return out


def r20_uti(caso: Caso, ctx: Contexto):
    if caso.at.get("risco_indicou_uti"):
        texto = ctx.p.texto_regra("R20", "Risco cirúrgico indicou UTI: verificar se o paciente voltou à regulação "
                                         "(pagar só o realizado).")
        return [Apontamento("R20", "alerta", texto, _cl(ctx, "R20"))]
    return []


def r21_documentos_gerais(caso: Caso, ctx: Contexto):
    if not caso.conferido:
        return []
    out = []
    for d in ctx.p.documentos_do_pacote(caso.pacote.id, "geral"):
        if d.id in ("sisreg", "aih") or d.efeito == "glosa_total":
            continue  # R01, R23 e R24
        if d.id == "declaracao_obito" and not caso.at.get("houve_obito"):
            continue
        if _nao_cobrado_sem_cirurgia(caso, d):
            continue
        st = caso.status(d.id)
        if st is None:
            out.append(_nao_marcado("R21", d.nome, d.id))
        elif st in ("ausente", "irregular"):
            motivo = (caso.docs.get(d.id) or {}).get("motivo_irregularidade")
            txt = {"ausente": "ausente", "irregular": f"irregular{f' ({motivo})' if motivo else ''}"}[st]
            out.append(Apontamento("R21", d.efeito or "alerta", f"{d.nome}: {txt}.", d.clausula,
                                   detalhe=d.id, docs=[d.id]))
    return out


def r22_datas_impossiveis(caso: Caso, ctx: Contexto):
    a = caso.at
    problemas = []
    adm = admissao(caso)
    if a.get("data_alta") and adm and a["data_alta"] < adm:
        problemas.append("alta antes da admissão")
    if a.get("data_autorizacao") and a.get("data_admissao") and a["data_admissao"] < a["data_autorizacao"]:
        problemas.append("cirurgia antes da autorização")
    if a.get("data_nascimento") and a.get("data_admissao") and a["data_admissao"] < a["data_nascimento"]:
        problemas.append("cirurgia antes do nascimento")
    for c in ("data_consulta_pre", "data_admissao", "data_alta", "data_consulta_pos_1", "data_consulta_pos_2",
              "data_autorizacao", "data_resultado_ap"):
        if a.get(c) and a[c] > ctx.hoje:
            problemas.append(f"{c.replace('data_', '').replace('_', ' ')} no futuro")
    # 16/11/2026 (Pedro): a data da descrição cirúrgica NÃO entra nas datas impossíveis (voltou como era antes da v3)
    if problemas:
        return [Apontamento("R22", "bloqueio", "Datas impossíveis: " + "; ".join(problemas) + ".", "consistência")]
    return []


def r23_aih(caso: Caso, ctx: Contexto):
    """Espelho da AIH (Pedro, 14/12/2026): ausente (não apresentado) gera glosa total, pelo efeito de documentos.yaml
    (glosa_total em todos os contratos). Irregular (inconsistente) é sempre observação, sem glosa (entendimento
    institucional, Documento SEI nº 206112288; Pedro, 04/12/2026), e o paciente entra no item 4 do relatório
    analítico."""
    if _nao_cobrado_sem_cirurgia(caso, ctx.p.documentos.get("aih")):
        return []   # paciente não operado (Otorrino: devolvido à regulação) não tem AIH
    if caso.conferido and caso.status("aih") is None:
        return [_nao_marcado("R23", "Espelho da AIH", "aih")]
    if caso.conferido and caso.status("aih") == "ausente":
        doc = ctx.p.documentos.get("aih")
        efeito = (doc.efeito if doc else None) or "glosa_total"
        if efeito == "glosa_total":
            return [Apontamento("R23", "glosa_total", "Espelho da AIH não encaminhado.", _cl(ctx, "R23"),
                                valor_em_risco=caso.total_cobrado, docs=["aih"])]
        return [Apontamento("R23", efeito, "Espelho da AIH não encaminhado.", _cl(ctx, "R23"), docs=["aih"])]
    if caso.conferido and caso.status("aih") == "irregular":
        motivo = (caso.docs.get("aih") or {}).get("motivo_irregularidade")
        txt = f"irregular{f' ({motivo})' if motivo else ''}"
        return [Apontamento("R23", "observacao", f"Espelho da AIH {txt}: documento obrigatório, sem repercussão "
                                                 "financeira (SEI 206112288).", _cl(ctx, "R23"), docs=["aih"])]
    return []


def r24_documento_glosa_total(caso: Caso, ctx: Contexto):
    """Documentos gerais marcados com efeito glosa_total em documentos.yaml (hoje: documento com foto).
    SISREG e AIH têm regras próprias (R01 e R23)."""
    if not caso.conferido:
        return []
    out = []
    for d in ctx.p.documentos_do_pacote(caso.pacote.id, "geral"):
        if d.efeito != "glosa_total" or d.id in ("sisreg", "aih"):
            continue
        if _nao_cobrado_sem_cirurgia(caso, d):
            continue   # Otorrino: boletim anestésico de paciente não operado
        st = caso.status(d.id)
        if st is None:
            out.append(_nao_marcado("R24", d.nome, d.id))
        elif st in ("ausente", "irregular"):
            txt = {"ausente": "não encaminhado", "irregular": "irregular"}[st]
            out.append(Apontamento("R24", "glosa_total", f"{d.nome}: {txt}.", d.clausula,
                                   valor_em_risco=caso.total_cobrado, detalhe=d.id, docs=[d.id]))
    return out


LADOS = ("bilateral", "direita", "esquerda", "nenhuma")


def lado_comprovado(caso: Caso) -> str:
    """Lado operado conforme a descrição cirúrgica, marcado pelo auditor na conferência (só em pacote com
    variante unilateral). Fica no JSON de correções, porque o banco do Streamlit não ganha colunas novas."""
    lado = (caso.at.get("lateralidade") or "bilateral").strip().lower()
    return lado if lado in LADOS else "bilateral"


def r26_unilateral(caso: Caso, ctx: Contexto):
    """Cobrou o pacote bilateral, mas a descrição cirúrgica comprova só um lado (vascular, cl. 4.3.4.1.3).
    O devido é o pacote unilateral: a glosa é a diferença no procedimento principal (pacotes.yaml, variante_unilateral)."""
    v = caso.pacote.variante_unilateral
    lado = lado_comprovado(caso)
    if not v or lado not in ("direita", "esquerda"):
        return []
    item = caso.pacote.item(v["item"])
    if item is None or not caso.cobrados.get(item.sigtap, 0) or not all(caso.presente(d) for d in item.documentos):
        return []   # sem a descrição cirúrgica, quem glosa o item inteiro é a R05/R06
    dif = round(item.valor(caso.data_ref) - float(v["valor"]), 2)
    if dif <= 0:
        return []
    return [Apontamento("R26", "glosa_item",
                        f"Descrição cirúrgica comprova só o lado {lado}: o procedimento vale como {v['descricao']} "
                        f"({v['sigtap']}, {brl(float(v['valor']))}); glosa da diferença.",
                        v.get("clausula", ""), item_sigtap=item.sigtap, qtd=0, valor_em_risco=dif,
                        detalhe="unilateral", docs=list(item.documentos))]


def r27_fora_da_competencia(caso: Caso, ctx: Contexto):
    """Cirurgia (data da descrição cirúrgica) fora do mês da competência cobrada: glosa total, em todos os
    contratos (decisão do cliente, 13/11/2026)."""
    data = caso.at.get("data_cirurgia")
    ref = caso.data_ref
    if data is None or (data.year, data.month) == (ref.year, ref.month):
        return []
    adm, alta = admissao(caso), caso.at.get("data_alta")
    if data > ctx.hoje or (adm and data < adm) or (alta and data > alta):
        # data da descrição incoerente com admissão/alta: não vira glosa total (pode ser digitação), mas o auditor fica
        # sabendo que a competência não foi conferida (Pedro, 26/11/2026; revisão v6, 1.7). Sem glosa e sem bloqueio.
        return [Apontamento("R27", "alerta",
                            f"Data da descrição cirúrgica ({data:%d/%m/%Y}) incoerente com a admissão/alta ou no "
                            f"futuro: competência {ref:%m/%Y} não conferida.",
                            _cl(ctx, "R27"), detalhe="data_incoerente", docs=["descricao_cirurgica"])]
    return [Apontamento("R27", "glosa_total",
                        f"Cirurgia em {data:%d/%m/%Y} (descrição cirúrgica), fora da competência {ref:%m/%Y}.",
                        _cl(ctx, "R27"), valor_em_risco=caso.total_cobrado, docs=["descricao_cirurgica"])]


def r28_nenhum_lado(caso: Caso, ctx: Contexto):
    """A descrição cirúrgica não comprova a cirurgia em nenhum dos lados: glosa total (decisão do cliente, 13/11/2026)."""
    v = caso.pacote.variante_unilateral
    if not v or lado_comprovado(caso) != "nenhuma":
        return []
    return [Apontamento("R28", "glosa_total", "Descrição cirúrgica não comprova a cirurgia em nenhum dos lados.",
                        v.get("clausula", ""), valor_em_risco=caso.total_cobrado, docs=["descricao_cirurgica"])]


def r29_pre_antes_da_autorizacao(caso: Caso, ctx: Contexto):
    """Consulta pré anterior à autorização do SISREG: o paciente pode ter sido atendido antes da regulação
    (Ap. I item 5 dos contratos de cabeça e pescoço). Só alerta, em todos os contratos: o auditor decide glosar o total
    (Pedro, 26/11/2026; São Mateus, Agosto/26, consulta pré em 26/01/2026 e autorização em 16/07/2026)."""
    aut, pre = caso.at.get("data_autorizacao"), caso.at.get("data_consulta_pre")
    if not (aut and pre and pre < aut):
        return []
    return [Apontamento("R29", "alerta",
                        f"Consulta pré em {pre:%d/%m/%Y}, antes da autorização do SISREG ({aut:%d/%m/%Y}): "
                        "paciente atendido antes da regulação?",
                        ctx.p.clausula("R29", ctx.p.clausula("R01", PADRAO_CLAUSULA)))]


REGRAS = [
    r00_nao_conferido, r01_sisreg, r02_autorizacao_vencida, r03_menor_idade, r04_duplicidade,
    r05_r06_item_sem_comprovacao, r07_qtd_acima_prevista, r08_valor_acima, r09_oci_vasectomia,
    r10_risco_cardiologista, r11_duplo_j, r12_segunda_pos_antes_ap, r13_consulta_pos_prazo,
    r14_pre_depois_cirurgia, r15_prazos, r16_internacao_curta, r17_divergencia, r18_r19_extras,
    r20_uti, r21_documentos_gerais, r22_datas_impossiveis, r23_aih, r24_documento_glosa_total,
    r26_unilateral, r27_fora_da_competencia, r28_nenhum_lado, r29_pre_antes_da_autorizacao,
    r30_extra_acima_do_previsto,
]


def aplicar_regras(caso: Caso, ctx: Contexto) -> list[Apontamento]:
    """Roda o catálogo. Regras desligadas no contrato saem (cada regra já pega a cláusula do próprio contrato)."""
    out: list[Apontamento] = []
    for regra in REGRAS:
        out.extend(ap for ap in regra(caso, ctx) if ctx.p.regra_ligada(ap.regra))
    return out
