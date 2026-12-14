"""Relatório Analítico da competência (texto para colar no Código-fonte do SEI).

O texto-base é fixo (parametros/relatorio_base.html). Este módulo só junta os dados que a auditoria já
gerou e troca as marcações {{campo}} do modelo. Campo sem valor sai em amarelo, como no modelo original.
Só "conta regular". O sobrestado saiu do sistema (dúvida 23, Pedro 11/11/2026).
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from pathlib import Path

from .calculo import iniciais
from .observacao import intercorrencia
from .parametros import Parametros

MODELO = Path(__file__).resolve().parent.parent / "parametros" / "relatorio_base.html"

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro",
         "outubro", "novembro", "dezembro"]

# Dados do contrato que o relatório usa e que o auditor cadastra uma vez (rótulo = texto em amarelo).
CAMPOS_CONTRATO = {
    "sei_contrato": "DOC. SEI do contrato",
    "sei_aditivo": "SEI do aditivo",
    "vigencia": "Vigência (início do contrato a fim do aditivo)",
    "servico": "Serviço (objeto do contrato)",
    "edital_numero": "Nº do edital",
    "sei_edital": "SEI do edital",
    "sei_plano_fiscalizacao": "SEI do Plano de Fiscalização",
}
# Dados que mudam a cada competência.
CAMPOS_COMPETENCIA = {
    "memorando_numero": "Nº do memorando da GACAC",
    "memorando_sei": "SEI do memorando",
    "processo_sei": "Processo sigiloso SEI",
    "sei_planilha_faturamento": "SEI da Planilha de Faturamento",
    "sei_planilha_analise": "SEI da Planilha de Análise/Pagamento",
}

# Colunas "Indicador" e "Meta" da tabela do IMR: contrato.yaml de cada contrato (imr: nome_relatorio, meta_relatorio).


# ------------------------------------------------------------------ modelo

def carregar_modelo(caminho: Path | None = None) -> dict[str, str]:
    texto = Path(caminho or MODELO).read_text(encoding="utf-8")
    blocos = dict(re.findall(r"<!-- BLOCO (\w+) -->\n?(.*?)<!-- FIM \1 -->", texto, flags=re.S))
    if "documento" not in blocos:
        raise ValueError("Modelo do relatório sem o bloco 'documento'.")
    return blocos


def amarelo(rotulo: str) -> str:
    return f'<span style="background-color:#ffff00;">[{html.escape(rotulo)}]</span>'


def preencher(bloco: str, valores: dict[str, str]) -> str:
    """Troca {{campo}}. Valores já vêm em HTML; campo desconhecido fica em amarelo para chamar atenção."""
    return re.sub(r"\{\{(\w+)\}\}", lambda m: valores.get(m.group(1), amarelo(m.group(1))), bloco)


# ------------------------------------------------------------------ formatação

def brl(v: float) -> str:
    s = f"{abs(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{'-' if v < 0 else ''}R$ {s}"


def pct(fracao_ou_pct: float, ja_percentual: bool = False) -> str:
    v = fracao_ou_pct if ja_percentual else fracao_ou_pct * 100
    return f"{v:.2f}%".replace(".", ",")


_UNID = ["zero", "um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez", "onze", "doze",
         "treze", "quatorze", "quinze", "dezesseis", "dezessete", "dezoito", "dezenove"]
_DEZ = ["", "", "vinte", "trinta", "quarenta", "cinquenta", "sessenta", "setenta", "oitenta", "noventa"]
_CEM = ["", "cento", "duzentos", "trezentos", "quatrocentos", "quinhentos", "seiscentos", "setecentos",
        "oitocentos", "novecentos"]


def _ate_mil(n: int) -> str:
    if n == 100:
        return "cem"
    partes = []
    c, r = divmod(n, 100)
    if c:
        partes.append(_CEM[c])
    if r < 20:
        if r or not partes:
            partes.append(_UNID[r])
    else:
        d, u = divmod(r, 10)
        partes.append(_DEZ[d] + (f" e {_UNID[u]}" if u else ""))
    return " e ".join(partes)


def _inteiro(n: int) -> str:
    if n == 0:
        return "zero"
    grupos = []
    while n:
        n, g = divmod(n, 1000)
        grupos.append(g)
    nomes = [("", ""), ("mil", "mil"), ("milhão", "milhões"), ("bilhão", "bilhões")]
    partes = []
    for i in range(len(grupos) - 1, -1, -1):
        g = grupos[i]
        if not g:
            continue
        if i == 1 and g == 1:
            txt = "mil"
        else:
            txt = _ate_mil(g) + (f" {nomes[i][0] if g == 1 else nomes[i][1]}" if i else "")
        partes.append((txt, g, i))
    out = partes[0][0]
    for txt, g, i in partes[1:]:
        # "e" antes do último grupo quando ele é < 100 ou centena redonda (ex.: mil e duzentos)
        out += (" e " if (i == 0 and (g < 100 or g % 100 == 0)) else " ") + txt
    return out


def por_extenso(valor: float) -> str:
    """231261.00 -> 'duzentos e trinta e um mil, duzentos e sessenta e um reais'."""
    centavos_tot = round(abs(valor) * 100)
    reais, cent = divmod(centavos_tot, 100)
    partes = []
    if reais:
        sufixo = "real" if reais == 1 else "reais"
        if reais >= 1_000_000 and reais % 1_000_000 == 0:
            sufixo = "de reais"
        partes.append(f"{_inteiro(reais)} {sufixo}")
    if cent:
        partes.append(f"{_inteiro(cent)} {'centavo' if cent == 1 else 'centavos'}")
    return " e ".join(partes) if partes else "zero real"


# ------------------------------------------------------------------ montagem

@dataclass
class Paciente:
    numero: int
    iniciais: str
    analise: list[str]
    motivo: list[str]
    glosa: float
    itens4: list[str] = field(default_factory=list)


def _linhas(texto: str) -> list[str]:
    out = []
    for ln in (texto or "").splitlines():
        ln = ln.strip().lstrip("-•").strip()
        if ln:
            out.append(ln)
    return out


def _frase_de_glosa(ln: str) -> bool:
    if re.search(r"n[ãa]o\s+gera\s+glosa|sem\s+glosa", ln, re.I):
        return False
    return bool(re.search(r"glos", ln, re.I) and re.search(r"R\$\s?[\d.]+,\d{2}", ln))


def separar_observacao(texto: str, glosa: float, glosas_decididas: list[tuple[str, float]]) -> tuple[list[str], list[str]]:
    """Divide a Observação em (análise, motivo de glosa).

    Frase de glosa com valor ("gerando glosa ... (R$ 130,00)") vai para o motivo; "não gera glosa" e "sem glosa"
    ficam na análise (revisão v6, 1.2: as frases da R12/R14 com consulta não cobrada sumiam do relatório ou viravam
    motivo). Sem glosa decidida, as frases de glosa saem do relatório (o relatório só fala do que repercutiu
    financeiramente). Se houver glosa e nenhuma frase a explicar, o motivo vem das próprias decisões."""
    analise, motivo = [], []
    for ln in _linhas(texto):
        (motivo if _frase_de_glosa(ln) else analise).append(ln)
    if glosa <= 0:
        return analise, []
    if not motivo:
        motivo = [f"{nome} ({brl(v)})." for nome, v in glosas_decididas if v > 0]
    return analise, motivo


@dataclass
class Dados:
    """Tudo o que o relatório precisa, já calculado pelo sistema."""
    competencia: dict
    contrato: dict               # campos de CAMPOS_CONTRATO (+ numero, hospital, especialidade)
    pacientes: list[Paciente]
    # (bloco, [(rótulo, ["nº 3 – A.B.C.", ...])]) e, opcional, um 3º elemento com extras do bloco
    # (ent_prazos: {"citacoes": [trecho do contrato, ...]})
    entendimentos: list[tuple]
    imr: object                  # ResultadoIMR
    cobrado: float
    glosado: float
    rascunho: bool = False
    # Colunas "Indicador" e "Meta" da tabela do IMR, do contrato.yaml de cada contrato (revisão v3, 2.3)
    imr_tabela: dict = field(default_factory=dict)
    # Base do IMR 3 no contrato (contrato.yaml): None = itens do pacote; "consultas_pos" = consultas pós (revisão v4, 1.1)
    imr3_base: str | None = None
    # Pontos para esclarecimento no início do item 5, escritos pelo auditor (Otorrino; Pedro, 14/12/2026). Vazio = nada.
    pontos_esclarecimento: str = ""


def _p(textos: list[str]) -> str:
    return " ".join(html.escape(t) for t in textos)


def _item4_html(b: dict[str, str], entendimentos: list[tuple]) -> tuple[str, dict[str, list[str]]]:
    """Item 4 em HTML e, para o item 5, os números (4.1, 4.2...) em que cada paciente aparece."""
    blocos4 = []
    numero_item4 = {}
    for i, (bloco, listas, *extra) in enumerate(entendimentos, start=1):
        numero = f"4.{i}"
        linhas = "".join(preencher(b["ent_lista"], {"rotulo": html.escape(rot), "pacientes": html.escape("; ".join(pacs))})
                         for rot, pacs in listas if pacs)
        valores4 = {"numero": numero, "listas": linhas}
        # trechos do contrato citados ("**...**" = grifo nosso); sem trecho cadastrado, amarelo
        extras4 = extra[0] if extra else {}
        citacoes = extras4.get("citacoes")
        if citacoes is not None:
            falta = extras4.get("falta_citacao", "trecho do contrato sobre o prazo")
            valores4["citacao"] = "".join(
                preencher(b["ent_citacao"], {"texto": re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(c))
                                             if c else amarelo(falta)})
                for c in (citacoes or [""]))
        if "introducao" in extras4:
            valores4["introducao"] = html.escape(extras4["introducao"])
        # pedaços opcionais do bloco (AIH): {{campo}} recebe o bloco do modelo, ou nada; dentro dele, {{clausula}}
        if "pedacos" in extras4:
            cl = extras4.get("clausula")
            sub = {"clausula": html.escape(cl) if cl else amarelo(extras4.get("falta_clausula", "cláusula do contrato"))}
            for campo, nome in extras4["pedacos"].items():
                valores4[campo] = preencher(b[nome], sub) if nome else ""
        blocos4.append(preencher(b[bloco], valores4))
        for _, pacs in listas:
            for p in pacs:   # "nº 3 – A.B.C. (motivo)" (AIH inconsistente): o item 5 procura pelo rótulo sem o motivo
                numero_item4.setdefault(p.split(" (", 1)[0], []).append(numero)
    if blocos4:
        item4 = "".join(blocos4) + b["ent_rodape"]
    else:
        item4 = b["ent_nenhum"]
    return item4, numero_item4


def _imr_html(b: dict[str, str], imr, imr_tabela: dict, imr3_base: str | None,
              mes_ano_texto: str) -> tuple[list[str], list[str]]:
    """Parágrafos e linhas da tabela do IMR (iguais no relatório regular e no do recurso)."""
    paragrafos, linhas_tab = [], []
    for ind in imr.indicadores:
        if ind.desconto == 0:
            situacao = "Totalmente conforme"
            chave = f"imr{ind.id}_ok"
            if ind.id == 4 and ind.numerador:
                chave = "imr4_ok_com_registro"
        else:
            parcial = ind.id == 3 and ind.resultado > 0 and ind.desconto < 0.02
            situacao = "Parcialmente conforme" if parcial else "Não conforme"
            chave = f"imr{ind.id}_desconto"
        if ind.id == 3 and imr3_base == "consultas_pos":
            chave = chave.replace("imr3_", "imr3_consultas_")   # o parágrafo fala de consultas, não de itens
        resultado = (f"{ind.resultado:.2f}".replace(".", ",") if ind.unidade == "dias"
                     else pct(ind.resultado, ja_percentual=True))
        valores = {"resultado": resultado, "numerador": f"{ind.numerador:g}", "denominador": f"{ind.denominador:g}",
                   "desconto": pct(ind.desconto), "situacao": situacao.lower(), "mes_ano_texto": mes_ano_texto}
        if chave in b:
            paragrafos.append(preencher(b[chave], valores))
        nome, meta = imr_tabela.get(ind.id) or (ind.nome, ind.meta)
        linhas_tab.append(preencher(b["imr_linha"], {"indicador": html.escape(nome), "meta": html.escape(meta),
                                                     "situacao": situacao, "desconto": pct(ind.desconto)}))

    return paragrafos, linhas_tab


def gerar_html(d: Dados, modelo: dict[str, str] | None = None) -> str:
    b = modelo or carregar_modelo()
    comp, con = d.competencia, d.contrato
    mes, ano = int(comp["mes"]), int(comp["ano"])
    mes_ano_texto = f"{MESES[mes - 1]}/{ano}"

    def campo(chave: str, rotulos: dict) -> str:
        v = (con if chave in CAMPOS_CONTRATO else comp).get(chave)
        return html.escape(str(v).strip()) if v not in (None, "") and str(v).strip() else amarelo(rotulos[chave])

    item4, numero_item4 = _item4_html(b, d.entendimentos)

    # item 5
    blocos5 = []
    for p in d.pacientes:
        analise = _p(p.analise)
        ver = sorted(set(numero_item4.get(rotulo_paciente(p.numero, p.iniciais), [])), key=lambda n: int(n.split(".")[1]))
        if ver:   # "Ver item 4.1." / "Ver itens 4.1 e 4.2."
            itens = f"item {ver[0]}" if len(ver) == 1 else f"itens {', '.join(ver[:-1])} e {ver[-1]}"
            analise = (analise + " " if analise else "") + preencher(b["analise_ver_item4"], {"itens": itens}).strip()
        if not analise:
            analise = b["analise_sem_apontamento"].strip()
        glosa = ""
        if p.glosa > 0:
            glosa = preencher(b["paciente_glosa"], {"motivo": _p(p.motivo), "valor": brl(p.glosa)})
        blocos5.append(preencher(b["paciente"], {"numero": str(p.numero), "iniciais": html.escape(p.iniciais),
                                                 "analise": analise, "glosa": glosa}))

    paragrafos, linhas_tab = _imr_html(b, d.imr, d.imr_tabela, d.imr3_base, mes_ano_texto)
    pontos = pontos_html(b, d.pontos_esclarecimento)

    a_pagar = d.imr.a_pagar
    valores = {
        "rascunho": b["rascunho"] if d.rascunho else "",
        "especialidade": html.escape(con.get("especialidade", "")),
        "especialidade_texto": html.escape(str(con.get("especialidade", "")).capitalize()),
        "contratada": html.escape(con.get("hospital", "")),
        "contrato_numero": html.escape(con.get("numero", "")),
        "competencia": html.escape(comp.get("rotulo") or f"{mes:02d}/{ano}"),
        "mes_ano_texto": mes_ano_texto,
        "tipo_conta": "Processo Regular",
        "tipo_conta_curto": "Conta Regular",
        **{k: campo(k, CAMPOS_CONTRATO) for k in CAMPOS_CONTRATO},
        **{k: campo(k, CAMPOS_COMPETENCIA) for k in CAMPOS_COMPETENCIA},
        "processo_sigiloso": campo("processo_sei", CAMPOS_COMPETENCIA),
        "entendimentos": item4,
        "pacientes": pontos + "".join(blocos5),
        "imr_paragrafos": "".join(paragrafos),
        "imr_linhas": "".join(linhas_tab),
        "imr_desconto_pct": pct(d.imr.percentual),
        "imr_desconto_valor": brl(d.imr.desconto),
        "valor_apresentado": brl(d.cobrado),
        "valor_glosa": brl(d.glosado),
        "valor_imr": brl(d.imr.desconto),
        "valor_pagar": brl(a_pagar),
        "valor_pagar_extenso": por_extenso(a_pagar),
    }
    return preencher(b["documento"], valores).strip() + "\n"


TITULO_PONTO = re.compile(r"^\d+(\.\d+)+\.?\s+\S")   # "5.1. Registro de raquianestesia..."


def pontos_html(b: dict[str, str], texto: str | None) -> str:
    """Pontos para esclarecimento no início do item 5 (Otorrino, RA de Outubro/26, SEI 221013405): abertura, o texto do
    auditor (uma linha = um parágrafo; linha que começa com "5.1." etc. sai em negrito, como título) e o pedido de
    resposta. Texto vazio = nada (o relatório sai no padrão)."""
    linhas = [x.strip() for x in (texto or "").splitlines() if x.strip()]
    if not linhas:
        return ""
    corpo = "".join(preencher(b["pontos_titulo" if TITULO_PONTO.match(x) else "pontos_paragrafo"],
                              {"texto": html.escape(x)}) for x in linhas)
    return preencher(b["pontos_esclarecimento"], {"pontos": corpo})


def rotulo_paciente(numero, ini: str) -> str:
    return f"nº {numero} – {ini}"


def campos_faltando(d: Dados) -> list[str]:
    """Rótulos dos campos cadastráveis ainda vazios (aparecem em amarelo no relatório)."""
    falta = [r for k, r in CAMPOS_CONTRATO.items() if not str(d.contrato.get(k) or "").strip()]
    falta += [r for k, r in CAMPOS_COMPETENCIA.items() if not str(d.competencia.get(k) or "").strip()]
    return falta


# ------------------------------------------------------------------ a partir do banco

def padroes_contrato(p: Parametros) -> dict:
    """Valores que já dá para tirar do cadastro do contrato (o auditor pode sobrescrever)."""
    linha = p.contrato.get("linha_edital", "")
    m_ed = re.search(r"Edital[^\d]*(\d+/\d{4})", linha)
    m_vig = re.search(r"vig[eê]ncia\s+(\d{2}/\d{2}/\d{4})", linha)
    return {"edital_numero": m_ed.group(1) if m_ed else "",
            "vigencia_fim": m_vig.group(1) if m_vig else ""}


def _prazos_fora(caso, at_id: int, conn, p: Parametros) -> list[tuple[tuple, str, str]]:
    """Prazos assistenciais descumpridos de um paciente gravado no banco (ver _prazos_fora_de)."""
    from . import servico
    aps = [servico._ap_de_linha(r) for r in servico.apontamentos(conn, at_id)]
    return _prazos_fora_de(caso, aps, servico.decisoes(conn, at_id), p)


def _prazos_fora_de(caso, aps: list, decs: dict, p: Parametros) -> list[tuple[tuple, str, str]]:
    """Prazos assistenciais descumpridos de um paciente, para o item 4: [(chave de ordem, rótulo, trecho do contrato)].
    Só a consulta pós (R13) e a 1ª consulta após a autorização do SISREG (R15 enc), e só o alerta que o auditor não
    glosou (alerta glosado já sai como glosa). Cirurgia e exames fora do prazo ficam só no item 5 (Pedro, 08/12/2026).
    aps/decs: os do banco (relatório regular) ou os do recurso, calculados na memória."""
    from .observacao import _decisao_efetiva
    out = []
    for a in aps:
        if a.efeito != "alerta" or _decisao_efetiva(a, decs) == "glosar":
            continue
        if a.regra == "R13":
            prazos = caso.pacote.prazos_consulta_pos
            cfg = (next((c for c in prazos if c["documento"] == a.detalhe), None) if len(prazos) > 1
                   else (prazos[0] if prazos else None))
            if cfg is None:
                continue
            unidade = "dias úteis" if cfg.get("uteis") else "dias"
            if len(prazos) == 1:
                ordem, nome = 0, "Consulta pós-operatória"
            elif cfg["documento"] == "consulta_pos_2":
                ordem, nome = 1, "Segunda consulta pós-operatória"
            else:
                ordem, nome = 0, "Primeira consulta pós-operatória"
            rotulo = f"{nome} realizada fora do prazo contratual de {int(cfg['dias'])} {unidade}"
            out.append(((ordem, rotulo), rotulo, cfg.get("citacao_prazo") or ""))
        elif a.regra == "R15" and a.detalhe == "enc":
            rotulo = (f"Primeira consulta após autorização do SISREG realizada fora do prazo contratual de "
                      f"{p.prazos['encaminhamento_consulta_dias']} dias")
            out.append(((2, rotulo), rotulo, p.prazos.get("citacao_encaminhamento") or ""))
    return out


def bloco_intercorrencia(pacientes: list[str], p: Parametros) -> tuple:
    """Item 4, "Ausência de comunicação de intercorrência grave à fiscalização" (Pedro, 08/12/2026): os pacientes que o
    auditor marcou e as cláusulas do contrato.yaml (citacao_intercorrencia). A Ginecologia só tem uma: singular."""
    clausulas = list(p.contrato.get("citacao_intercorrencia") or [])
    return ("ent_intercorrencia", [("Paciente" if len(pacientes) == 1 else "Pacientes", pacientes)], {
        "citacoes": clausulas, "falta_citacao": "cláusulas do contrato sobre comunicar intercorrências",
        "introducao": ("Ressalta-se a cláusula contratual que estabelece essa obrigatoriedade:" if len(clausulas) == 1
                       else "Ressaltam-se as cláusulas contratuais que estabelecem essa obrigatoriedade:")})


def bloco_aih(ausentes: list[str], inconsistentes: list[str], p: Parametros) -> tuple:
    """Item 4, "Ausência ou inconsistência da AIH" (Pedro, 14/12/2026, texto aprovado pelo cliente): as duas listas;
    o parágrafo da ausente (glosa total, com a cláusula da R23 do contrato) e os da inconsistente (sem repercussão
    financeira, SEI 206112288) só entram quando há paciente daquele tipo; a linha da repercussão financeira muda
    conforme o caso."""
    from .regras import PADRAO_CLAUSULA
    clausula = p.clausula("R23", PADRAO_CLAUSULA)
    caso = "ambos" if ausentes and inconsistentes else ("ausente" if ausentes else "inconsistente")
    return ("ent_aih", [("Pacientes com AIH ausente", ausentes), ("Pacientes com AIH inconsistente", inconsistentes)], {
        "pedacos": {"paragrafo_ausente": "ent_aih_ausente" if ausentes else None,
                    "paragrafo_inconsistente": "ent_aih_inconsistente" if inconsistentes else None,
                    "repercussao": f"ent_aih_repercussao_{caso}"},
        "clausula": clausula if clausula != PADRAO_CLAUSULA else None,
        "falta_clausula": "cláusula do contrato sobre a AIH"})


@dataclass
class Item4Paciente:
    """Um paciente para o item 4 (entendimentos institucionais): rótulo como sai no relatório, o caso com os
    documentos e os apontamentos/decisões que valem (os do banco no regular; os do recurso, na memória)."""
    rotulo: str
    caso: object
    aps: list
    decs: dict


def entendimentos(pacientes: list[Item4Paciente], p: Parametros) -> list[tuple]:
    """Item 4 do relatório: os entendimentos que têm pelo menos um paciente, na ordem fixa do modelo."""
    apac_aus, apac_irr, tcle_aus, tcle_irr, chave, aih_aus, aih_irr = [], [], [], [], [], [], []
    prazos_listas: dict[tuple, tuple[str, list[str]]] = {}   # (ordem, rótulo) → (rótulo, pacientes)
    prazos_citacoes: dict[tuple, list[str]] = {}               # trechos do contrato de cada lista
    interc: list[str] = []
    for ip in pacientes:
        caso, rot = ip.caso, ip.rotulo
        docs_pacote = {d.id for d in p.documentos_do_pacote(caso.pacote.id)}
        if "apac_risco" in docs_pacote:
            st_apac = caso.status("apac_risco")
            risco_cobrado = any(it.documentos and "risco_cirurgico" in it.documentos and caso.cobrados.get(it.sigtap)
                                for it in caso.pacote.itens) \
                or any(e.get("tipo") == "oci" for e in caso.extras)   # Otorrino: OCI cobrada como extra
            if risco_cobrado and st_apac == "ausente":
                apac_aus.append(rot)
            elif risco_cobrado and st_apac == "irregular":
                apac_irr.append(rot)
        # entendimento só de documento que o contrato pede (revisão v3, 2.3)
        st_tcle = caso.status("tcle") if "tcle" in docs_pacote else None
        if st_tcle == "ausente":
            tcle_aus.append(rot)
        elif st_tcle == "irregular":
            tcle_irr.append(rot)
        if any(a.regra == "R02" for a in ip.aps):
            chave.append(rot)
        # AIH (Pedro, 14/12/2026, texto aprovado pelo cliente): a ausente dá glosa total e a inconsistente (irregular,
        # com o motivo do auditor) fica sem glosa (SEI 206112288); as duas entram no item 4
        st_aih = caso.status("aih") if "aih" in docs_pacote else None
        if st_aih == "ausente":
            aih_aus.append(rot)
        elif st_aih == "irregular":
            motivo_aih = ((caso.docs.get("aih") or {}).get("motivo_irregularidade") or "").strip()
            aih_irr.append(f"{rot} ({motivo_aih})" if motivo_aih else rot)
        # Prazos assistenciais (SEI 221940969; Pedro, 08/12/2026): consulta pós (R13) e 1ª consulta após a autorização
        # do SISREG (R15 enc) que o auditor não glosou — o mesmo critério da linha na observação do paciente
        for chave_lista, rotulo_lista, citacao in _prazos_fora_de(caso, ip.aps, ip.decs, p):
            prazos_listas.setdefault(chave_lista, (rotulo_lista, []))[1].append(rot)
            prazos_citacoes.setdefault(chave_lista, []).append(citacao)
        # Intercorrência grave não comunicada à fiscalização: marcada pelo auditor (Pedro, 08/12/2026)
        if intercorrencia(caso):
            interc.append(rot)

    entend = []
    if apac_aus or apac_irr:
        entend.append(("ent_apac", [("Pacientes com APAC ausente", apac_aus),
                                    ("Pacientes com APAC inconsistente", apac_irr)]))
    if tcle_aus or tcle_irr:
        entend.append(("ent_tcle", [("Pacientes com TCLE ausente", tcle_aus),
                                    ("Pacientes com TCLE inconsistente", tcle_irr)]))
    if chave:
        entend.append(("ent_chave", [("Pacientes", chave)]))
    if aih_aus or aih_irr:
        entend.append(bloco_aih(aih_aus, aih_irr, p))
    if prazos_listas:
        # um parágrafo por trecho, na ordem das listas e sem repetir (o mesmo trecho vale para a 1ª e a 2ª pós na CG)
        citacoes = list(dict.fromkeys(c for k in sorted(prazos_listas) for c in prazos_citacoes[k]))
        entend.append(("ent_prazos", [prazos_listas[k] for k in sorted(prazos_listas)], {"citacoes": citacoes}))
    if interc:
        entend.append(bloco_intercorrencia(interc, p))
    return entend


def montar(conn, comp_id: int, p: Parametros, rascunho: bool = False) -> Dados:
    from . import servico   # import local: servico importa muita coisa

    comp = servico.competencia(conn, comp_id)
    linhas = servico.analise(conn, comp_id, p)
    t = servico.totais(linhas)
    imr = servico.calcular_imr(conn, comp_id, p, linhas)
    contrato = {**p.contrato, **servico.dados_relatorio_contrato(conn, p)}

    from .regras import nome_regra
    item4, pacientes = [], []
    for l in sorted(linhas, key=lambda x: (x.at["ordem"] is None, x.at["ordem"] or 0, x.at["id"])):
        caso = l.caso
        ini = iniciais(caso.at.get("nome") or l.at["nome"])
        numero = l.at["ordem"] if l.at["ordem"] is not None else l.at["id"]
        decs = servico.decisoes(conn, l.at["id"])
        aps = [servico._ap_de_linha(r) for r in servico.apontamentos(conn, l.at["id"])]
        item4.append(Item4Paciente(rotulo_paciente(numero, ini), caso, aps, decs))
        # só decisões vigentes, como no consolidar; nomes próprios do contrato.yaml (revisão v6, 3.5)
        glosas = [(d["regra"], float(d["valor_final"] or 0)) for d in decs.values()
                  if d["decisao"] == "glosar" and servico.decisao_vigente(d)]
        analise, motivo = separar_observacao(l.observacao, l.resultado.glosa,
                                             [(nome_regra(r, p), v) for r, v in glosas])
        pacientes.append(Paciente(numero, ini, analise, motivo, round(l.resultado.glosa, 2)))
    entend = entendimentos(item4, p)

    imr_tabela = {i: (cfg.get("nome_relatorio") or cfg["nome"], cfg.get("meta_relatorio") or cfg["meta"])
                  for i, cfg in p.imr.items()}
    pontos = servico.pontos_esclarecimento(conn, comp_id) if p.opcoes_relatorio.get("pontos_esclarecimento") else ""
    return Dados(competencia=comp, contrato=contrato, pacientes=pacientes, entendimentos=entend, imr=imr,
                 cobrado=t.cobrado, glosado=t.glosado, rascunho=rascunho, imr_tabela=imr_tabela,
                 imr3_base=(p.imr.get(3) or {}).get("base"), pontos_esclarecimento=pontos)


# Só para a prévia na tela (imita os estilos do SEI). Fica restrito ao quadro .rel-previa; não vai no texto copiado.
PREVIA_CSS = """<style>
.rel-previa{font-family:Calibri,Arial,sans-serif;font-size:12pt;color:#000;background:#fff;padding:8px 18px;counter-reset:item-n1}
.rel-previa p{margin:6pt}
.rel-previa p.I01_Justificado_Recuo_Primeira_Linha{text-indent:25mm;text-align:justify}
.rel-previa p.I02_Justificado_12{text-align:justify}
.rel-previa p.I03_Centralizado_12,.rel-previa p.I04_Centralizado_14,.rel-previa p.I16_Tabela_Texto_Centralizado{text-align:center}
.rel-previa p.I04_Centralizado_14{font-size:14pt}
.rel-previa p.I05_Item_Nivel1{text-transform:uppercase;background:#e6e6e6;counter-increment:item-n1;font-size:10pt}
.rel-previa p.I05_Item_Nivel1:before{content:counter(item-n1) ".";display:inline-block;width:25mm;font-weight:normal}
.rel-previa p.I15_Citacao{font-size:11pt;margin:4pt 2cm 4pt 4cm;text-align:justify}
.rel-previa p.I16_Tabela_Texto_Centralizado{font-size:11pt;margin:0 3pt}
.rel-previa table td,.rel-previa table th{padding:4px;border:1px solid #444}
.rel-previa table{border-collapse:collapse}
</style>"""


def previa(texto_html: str) -> str:
    return f'{PREVIA_CSS}<div class="rel-previa">{texto_html}</div>'


# ------------------------------------------------------------------ relatório do recurso de glosa (SEI 221673229)

MODELO_RECURSO = MODELO.parent / "relatorio_recurso_base.html"

# Dados do recurso que o auditor informa na tela do recurso (rótulo = texto em amarelo).
CAMPOS_RECURSO = {
    "despacho": "Nº do Despacho da CFCAC",
    "processo_sigiloso": "Processo sigiloso SEI",
    "sei_planilha_faturamento": "SEI da Planilha de Faturamento do recurso",
    "sei_planilha_analise": "SEI da Planilha de Análise/Pagamento do recurso",
}
# Parágrafo opcional depois da planilha de análise (ex.: inconsistências na planilha do hospital, correção pedida).
CAMPO_INCONSISTENCIAS = "paragrafo_inconsistencias"


@dataclass
class PacienteRecurso:
    iniciais: str
    analise_inicial: str
    recurso: str
    analise_recurso: str
    revertido: float


@dataclass
class DadosRecurso:
    competencia: dict
    contrato: dict
    dados: dict                     # CAMPOS_RECURSO + parágrafo opcional (tabela recurso, dados_relatorio)
    pacientes: list[PacienteRecurso]
    entendimentos: list[tuple]
    imr: object                     # ResultadoIMR do recurso (desconto sobre o aprovado do recurso)
    recursado: float
    mantida: float
    imr_percentual_regular: float
    aprovado_regular: float
    ressarcimento: float
    a_pagar: float
    rascunho: bool = False
    imr_tabela: dict = field(default_factory=dict)
    imr3_base: str | None = None


def carregar_modelo_recurso(caminho: Path | None = None, regular: Path | None = None) -> dict[str, str]:
    """Blocos do modelo do recurso por cima dos do regular (entendimentos, IMR, parágrafos cinza)."""
    base = carregar_modelo(regular)
    return {**base, "documento_regular": base["documento"], **carregar_modelo(caminho or MODELO_RECURSO)}


def _entre(texto: str, inicio: str, fim: str) -> str:
    """Trecho do modelo regular do parágrafo que contém `inicio` até antes do parágrafo que contém `fim`."""
    i, j = texto.find(inicio), texto.find(fim)
    if i < 0 or j < 0 or j < i:
        raise ValueError(f"O modelo regular do relatório mudou: não achei o trecho entre {inicio!r} e {fim!r}.")
    return texto[texto.rfind("<p", 0, i):texto.rfind("<p", 0, j)].strip()


def gerar_html_recurso(d: DadosRecurso, modelo: dict[str, str] | None = None) -> str:
    b = modelo or carregar_modelo_recurso()
    reg = b["documento_regular"]
    doc = (b["documento"]
           .replace("{{contrato_e_subcomissao}}", _entre(reg, "DO CONTRATO</b>", "DA ANÁLISE DA COMPETÊNCIA</b>"))
           .replace("{{avisos_cinza}}", _entre(reg, "Em casos de divergências", "DO INSTRUMENTO DE MEDIÇÃO"))
           .replace("{{imr_secao}}", _entre(reg, "DO INSTRUMENTO DE MEDIÇÃO", "DA CONSOLIDAÇÃO FINANCEIRA</b>")))
    comp, con = d.competencia, d.contrato
    mes, ano = int(comp["mes"]), int(comp["ano"])
    mes_ano_texto = f"{MESES[mes - 1].capitalize()}/{ano}"

    def campo(chave: str) -> str:
        if chave in CAMPOS_CONTRATO:
            v, rot = con.get(chave), CAMPOS_CONTRATO[chave]
        else:
            v, rot = d.dados.get(chave), CAMPOS_RECURSO[chave]
        return html.escape(str(v).strip()) if v not in (None, "") and str(v).strip() else amarelo(rot)

    item4, _ = _item4_html(b, d.entendimentos)
    pacs = "".join(preencher(b["paciente_recurso"], {
        "iniciais": html.escape(p.iniciais), "analise_inicial": html.escape(p.analise_inicial or ""),
        "recurso": html.escape(p.recurso or ""), "analise_recurso": html.escape(p.analise_recurso or ""),
        "revertido": f"{brl(p.revertido)}." if p.revertido > 0.005 else b["sem_reversao"].strip()})
        for p in d.pacientes)
    paragrafos, linhas_tab = _imr_html(b, d.imr, d.imr_tabela, d.imr3_base, mes_ano_texto.lower())
    texto_inc = (d.dados.get(CAMPO_INCONSISTENCIAS) or "").strip()
    ressarc = ""
    if d.ressarcimento > 0.005:
        ressarc = preencher(b["linha_ressarcimento"], {
            "pct_regular": pct(d.imr_percentual_regular), "pct_recurso": pct(d.imr.percentual),
            "aprovado_regular": brl(d.aprovado_regular), "valor_ressarcido": brl(d.ressarcimento)})
    valores = {
        "rascunho": b["rascunho"] if d.rascunho else "",
        "especialidade": html.escape(con.get("especialidade", "")),
        "especialidade_texto": html.escape(str(con.get("especialidade", "")).capitalize()),
        "contratada": html.escape(con.get("hospital", "")),
        "contrato_numero": html.escape(con.get("numero", "")),
        "competencia": html.escape(f"{MESES[mes - 1].upper()}/{ano}"),
        "mes_ano_texto": mes_ano_texto,
        **{k: campo(k) for k in CAMPOS_CONTRATO},
        **{k: campo(k) for k in CAMPOS_RECURSO},
        "paragrafo_inconsistencias": preencher(b["inconsistencias"], {"texto": html.escape(texto_inc)})
        if texto_inc else "",
        "entendimentos": item4,
        "pacientes": pacs,
        "imr_paragrafos": "".join(paragrafos),
        "imr_linhas": "".join(linhas_tab),
        "imr_desconto_pct": pct(d.imr.percentual),
        "imr_desconto_valor": f"{brl(d.imr.desconto)} ({por_extenso(d.imr.desconto)})",
        "valor_apresentado": brl(d.recursado),
        "valor_glosa": brl(d.mantida),
        "valor_imr": brl(d.imr.desconto),
        "linha_ressarcimento": ressarc,
        "valor_pagar": brl(d.a_pagar),
        "valor_pagar_extenso": por_extenso(d.a_pagar),
    }
    return preencher(doc, valores).strip() + "\n"


def campos_faltando_recurso(d: DadosRecurso) -> list[str]:
    falta = [r for k, r in CAMPOS_CONTRATO.items() if not str(d.contrato.get(k) or "").strip()]
    falta += [r for k, r in CAMPOS_RECURSO.items() if not str(d.dados.get(k) or "").strip()]
    return falta


def montar_recurso(conn, rec_id: int, p: Parametros, rascunho: bool = False, analise=None) -> DadosRecurso:
    """Dados do relatório do recurso. Item 4 automático, só com os pacientes que recorrem e os documentos do recurso
    (Pedro, 11/12/2026). Sem o processo sigiloso informado no recurso, usa o da competência."""
    from . import recurso as rec_mod
    from . import servico
    a = analise or rec_mod.analise(conn, rec_id, p)
    contrato = {**p.contrato, **servico.dados_relatorio_contrato(conn, p)}
    dados = rec_mod.dados_relatorio(a.recurso)
    if not (dados.get("processo_sigiloso") or "").strip() and a.competencia.get("processo_sei"):
        dados["processo_sigiloso"] = a.competencia["processo_sei"]
    item4 = [Item4Paciente(l.iniciais, l.caso, l.aps, {x.ap.chave: x.como_dict() for x in l.decisoes if x.decisao})
             for l in a.recorrem]
    pacs = [PacienteRecurso(l.iniciais, l.rp.get("analise_inicial") or "", l.rp.get("justificativa_hospital") or "",
                            l.texto_recurso, l.revertido) for l in a.recorrem]
    imr_tabela = {i: (cfg.get("nome_relatorio") or cfg["nome"], cfg.get("meta_relatorio") or cfg["meta"])
                  for i, cfg in p.imr.items()}
    return DadosRecurso(competencia=a.competencia, contrato=contrato, dados=dados, pacientes=pacs,
                        entendimentos=entendimentos(item4, p), imr=a.imr, recursado=a.recursado, mantida=a.mantida,
                        imr_percentual_regular=a.imr_percentual_regular, aprovado_regular=a.aprovado_regular,
                        ressarcimento=a.ressarcimento, a_pagar=a.a_pagar, rascunho=rascunho, imr_tabela=imr_tabela,
                        imr3_base=(p.imr.get(3) or {}).get("base"))
