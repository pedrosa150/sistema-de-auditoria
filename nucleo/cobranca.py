"""Qual documento cada unidade cobrada representa.

As consultas do pacote (pré-operatória, pré-anestésica, pós) têm o mesmo SIGTAP, então a
quantidade cobrada sozinha não diz QUAL consulta o hospital cobrou. Este módulo liga cada
unidade cobrada a um documento do checklist: uma consulta cobrada é aprovada se o documento
DELA foi recebido e glosada se não foi; consulta não cobrada não entra na conta.
"""
from __future__ import annotations

import re
import unicodedata

from .parametros import Pacote


def _norm(txt) -> str:
    txt = unicodedata.normalize("NFKD", str(txt or "")).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", txt).strip().lower()


def consultas_declaradas(texto: str | None, pacote: Pacote) -> list[str]:
    """Consultas citadas na OBSERVAÇÃO da planilha ('Foi cobrado consulta pre cirurgica, pos cirurgica...')."""
    t = _norm(texto)
    if not t:
        return []
    docs: list[str] = []
    if re.search(r"pre[\s-]*(cirurg|operat|consult)", t):   # HUEB Cirurgia Geral: "pré consulta"
        docs.append("anamnese_pre")
    if re.search(r"pre[\s-]*anest", t):
        docs.append("pre_anestesica")
    m = re.search(r"(\d)\s*consultas?\s*pos", t)
    n_pos = int(m.group(1)) if m else len(re.findall(r"pos[\s-]*(cirurg|operat|consult)", t))
    docs += ["consulta_pos_1", "consulta_pos_2"][:n_pos]
    consulta = pacote.item(pacote.item_consulta)
    return [d for d in docs if consulta and d in consulta.documentos]


def docs_cobrados_padrao(pacote: Pacote, sigtap: str, qtd: int, observacao: str | None = None) -> list[str]:
    """Documentos que as `qtd` unidades cobradas de um item representam, quando o auditor ainda
    não indicou. Usa a OBSERVAÇÃO da planilha e completa na ordem do checklist."""
    item = pacote.item(sigtap)
    if not item or qtd <= 0:
        return []
    docs = list(item.documentos)
    if qtd >= len(docs):
        return docs
    escolhidos = [d for d in consultas_declaradas(observacao, pacote) if d in docs][:qtd]
    for d in docs:
        if len(escolhidos) >= qtd:
            break
        if d not in escolhidos:
            escolhidos.append(d)
    return [d for d in docs if d in escolhidos]   # mantém a ordem do checklist


# Nome de cada linha na tela de itens (o que foi cobrado, não o documento que comprova).
ROTULO_LINHA = {
    "anamnese_pre": "Consulta pré-operatória",
    "pre_anestesica": "Consulta pré-anestésica",
    "consulta_pos_1": "Consulta pós-operatória",
    "consulta_pos_2": "2ª consulta pós-operatória (após o resultado do AP)",
    "risco_cirurgico": "Avaliação de risco cirúrgico (OCI)",
    "retirada_duplo_j": "Retirada do cateter duplo J",
    "anatomopatologico": "Exame anatomopatológico",
    "espermograma": "Pesquisa de espermatozoides (espermograma)",
}
SIG_CONSULTA = "03.01.01.007-2"


def linhas_do_pacote(pacote: Pacote, status_docs: dict[str, str | None], docs_cobrados: dict[str, list[str]],
                     cobrados: dict[str, int], data_ref) -> list[dict]:
    """Uma linha por unidade prevista do pacote (cada consulta separada), na ordem do contrato.

    Linha cobrada e com o PRÓPRIO documento recebido = aprovada; cobrada sem o documento = glosada;
    não cobrada = fora da conta. Cobrança acima da quantidade prevista vira uma linha de excedente.
    """
    out = []
    for it in pacote.itens:
        unit = it.valor(data_ref)
        marcados = docs_cobrados.get(it.sigtap, [])
        for doc in it.documentos:
            rotulo = ROTULO_LINHA.get(doc, it.descricao)
            if doc == "consulta_pos_1" and "consulta_pos_2" in it.documentos:
                rotulo = "1ª consulta pós-operatória"
            if doc == "descricao_cirurgica":
                rotulo = f"Cirurgia: {it.descricao}"
            st = status_docs.get(doc)
            cobrado = doc in marcados
            # um documento para todas as unidades (Otorrino: 2 turbinectomias, 2 AP): a linha vale a quantidade
            qtd = (cobrados.get(it.sigtap) or it.qtd_prevista) if it.uma_prova_para_todas else 1
            if qtd > 1:
                rotulo = f"{rotulo} ({qtd}×)"
            out.append({"sigtap": it.sigtap, "doc": doc, "rotulo": rotulo, "unit": unit, "cobrado": cobrado,
                        "status": st, "consulta": it.sigtap == pacote.item_consulta, "qtd": qtd,
                        "aprovado": round(qtd * unit, 2) if cobrado and st == "presente" else 0.0,
                        "glosa": round(qtd * unit, 2) if cobrado and st != "presente" else 0.0})
        excesso = cobrados.get(it.sigtap, 0) - it.qtd_prevista
        if excesso > 0:
            out.append({"sigtap": it.sigtap, "doc": None, "rotulo": f"{it.descricao}: cobrança acima do previsto",
                        "unit": unit, "cobrado": True, "status": None, "consulta": False, "excesso": excesso,
                        "aprovado": 0.0, "glosa": round(excesso * unit, 2)})
    return out
