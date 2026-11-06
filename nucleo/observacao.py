"""Rascunho automático da coluna OBSERVAÇÕES (seção 4.4).

O texto é montado a partir do checklist e das decisões. Valores entre
parênteses vêm sempre do cálculo, para que texto e coluna VALOR DE GLOSA
nunca divirjam.
"""
from __future__ import annotations

from .calculo import CAMPOS_CORRIGIVEIS, Caso
from .parametros import Parametros, brl
from .regras import DECISAO_PROPOSTA, Apontamento, nome_regra

def assinatura(texto: str | None) -> str:
    """Impressão digital do rascunho: guardada quando o auditor edita o texto final à mão."""
    import hashlib
    return hashlib.sha1((texto or "").encode("utf-8")).hexdigest()


def texto_final_desatualizado(at: dict) -> bool:
    """Texto final manual feito sobre um rascunho que depois mudou (plano M7)."""
    return at.get("observacao_final") is not None and bool(at.get("observacao_base"))         and at["observacao_base"] != assinatura(at.get("observacao_rascunho"))


def _nome(p: Parametros, doc_id: str) -> tuple[str, str]:
    """(texto, gênero) do documento, sempre de frases.yaml; sem entrada lá, o nome do checklist."""
    n = p.frases["nomes_documentos"].get(doc_id)
    if n:
        return n["texto"], n.get("genero", "f")
    d = p.documentos.get(doc_id)
    return ((d.nome[0].lower() + d.nome[1:]) if d else doc_id), "m"


def _concordar(generos: list[str], singular: bool) -> str:
    if singular:
        return "encaminhado" if generos and generos[0] == "m" else "encaminhada"
    return "encaminhados" if "m" in generos else "encaminhadas"


def _juntar(partes: list[str]) -> str:
    partes = [p for p in partes if p]
    if len(partes) <= 1:
        return "".join(partes)
    return ", ".join(partes[:-1]) + " e " + partes[-1]


def _decisao_efetiva(ap: Apontamento, decisoes: dict[str, dict]) -> str | None:
    d = decisoes.get(ap.chave)
    if d and not d.get("orfa") and not d.get("desatualizada"):
        return d["decisao"]
    return DECISAO_PROPOSTA.get(ap.efeito)


def _valor(ap: Apontamento, decisoes: dict[str, dict]) -> float:
    d = decisoes.get(ap.chave)
    if d and not d.get("orfa") and not d.get("desatualizada") and d.get("decisao") in ("glosar", "sobrestar"):
        return float(d.get("valor_final") or 0)
    return ap.valor_em_risco


def frase_encaminhou(caso: Caso, p: Parametros) -> str:
    f = p.frases
    v = f["variantes_encaminhou"]
    nome = lambda d: _nome(p, d)[0]
    partes = []
    if caso.presente("risco_cirurgico"):
        partes.append(v["risco_cirurgico_com_apac"] if caso.presente("apac_risco") else v["risco_cirurgico_sem_apac"])
    for d in ("anamnese_pre", "pre_anestesica"):
        if caso.presente(d):
            partes.append(nome(d))
    pos1, pos2 = caso.presente("consulta_pos_1"), caso.presente("consulta_pos_2")
    if caso.pacote.id == 2:
        if pos1 and pos2:
            partes.append(v["consultas_pos_duas"])
        elif pos1:
            partes.append(v["consulta_pos_1_so"])
        elif pos2:
            partes.append(nome("consulta_pos_2"))
    elif pos1:
        partes.append(nome("consulta_pos_1"))
    for d in ("anatomopatologico", "espermograma", "retirada_duplo_j"):
        if caso.presente(d):
            partes.append(nome(d))
    if not partes:
        return f["nada_encaminhado"]
    if partes == [nome("anamnese_pre")]:
        return f["encaminhou_apenas"].format(lista=partes[0])
    return f["encaminhou"].format(lista=_juntar(partes))


def gerar(caso: Caso, apontamentos: list[Apontamento], decisoes: dict[str, dict], p: Parametros) -> str:
    f = p.frases
    linhas: list[str] = []

    total = [a for a in apontamentos if a.efeito == "glosa_total" and _decisao_efetiva(a, decisoes) == "glosar"]
    if total:
        a = total[0]
        if a.regra == "R24":
            nome_doc = p.documentos[a.docs[0]].nome if a.docs and a.docs[0] in p.documentos else "o documento"
            linhas.append(f["doc_glosa_total"].format(documento=nome_doc.lower(), valor=brl(caso.total_cobrado)))
        else:
            chave = {"R23": "aih_ausente", "R01": "sisreg_ausente", "R03": "menor_idade"}[a.regra]
            linhas.append(f[chave].format(valor=brl(caso.total_cobrado)))

    if caso.conferido:
        linhas.append(frase_encaminhou(caso, p))
        if caso.presente("evolucao_alta"):
            linhas.append(f["evolucao_alta"])

    if not total:
        # Itens sem comprovação (R05) agrupados numa frase só, como na Agosto/26.
        r05 = [a for a in apontamentos if a.regra == "R05" and _decisao_efetiva(a, decisoes) == "glosar"]
        faltam = [d for a in r05 for d in a.docs]
        valor_r05 = round(sum(_valor(a, decisoes) for a in r05), 2)
        if faltam:
            nomes = [_nome(p, d) for d in faltam]
            chave = "glosa_um_item" if len(nomes) == 1 else "glosa_varios_itens"
            linhas.append(f[chave].format(item=nomes[0][0], itens=_juntar([n for n, _ in nomes]),
                                          encaminhado=_concordar([g for _, g in nomes], True),
                                          encaminhados=_concordar([g for _, g in nomes], False),
                                          valor=brl(valor_r05)))

        especiais = {"R11": "glosa_duplo_j", "R10": "glosa_cardiologista", "R12": "glosa_ap_antes",
                     "R14": "glosa_pre_depois", "R09": "glosa_oci_vasectomia"}
        for a in apontamentos:
            if _decisao_efetiva(a, decisoes) != "glosar" or a.regra == "R05" or a.efeito == "glosa_total":
                continue
            valor = brl(_valor(a, decisoes))
            descricao = a.mensagem.rstrip(".")
            if a.regra in especiais:
                linhas.append(f[especiais[a.regra]].format(valor=valor))
            elif a.regra == "R06" and a.docs:
                doc = a.docs[0]
                texto_doc = _nome(p, doc)[0]
                motivo = (caso.docs.get(doc) or {}).get("motivo_irregularidade") or "sem assinatura, carimbo ou data"
                linhas.append(f["glosa_irregular"].format(documento=texto_doc[0].upper() + texto_doc[1:],
                                                          motivo=motivo, valor=valor))
            elif a.regra == "R08" and a.detalhe == "diferenca":
                linhas.append(f["glosa_excedente"].format(valor=valor))
            elif a.regra == "R07":
                linhas.append(f["glosa_quantidade"].format(descricao=descricao, valor=valor))
            elif a.regra in ("R18", "R19"):
                linhas.append(f["glosa_extra"].format(descricao=descricao, valor=valor))
            else:
                # qualquer outra glosa decidida (inclusive alertas glosados pelo auditor) também vai para o texto
                linhas.append(f["glosa_generica"].format(regra=nome_regra(a.regra), descricao=descricao, valor=valor))

        for a in apontamentos:
            if _decisao_efetiva(a, decisoes) == "sobrestar":
                itens = _juntar([_nome(p, d)[0] for d in a.docs]) or nome_regra(a.regra).lower()
                linhas.append(f["sobrestado"].format(valor=brl(_valor(a, decisoes)), item=itens))

    for a in apontamentos:
        if a.regra == "R17":
            if a.detalhe == "aih_planilha":
                linhas.append(f["aih_divergente"])
            else:
                linhas.append(f["dado_divergente"].format(campo=CAMPOS_CORRIGIVEIS.get(a.detalhe, a.detalhe)))
        elif a.regra == "R21" and a.efeito == "observacao" and a.detalhe != "apac_risco"                 and _decisao_efetiva(a, decisoes) != "glosar":
            doc = p.documentos.get(a.detalhe)
            st = caso.status(a.detalhe)
            motivo = (caso.docs.get(a.detalhe) or {}).get("motivo_irregularidade")
            status = "ausente" if st == "ausente" else f"irregular{f' ({motivo})' if motivo else ''}"
            linhas.append(f["doc_geral_ausente"].format(documento=doc.nome if doc else a.detalhe, status=status))

    return "\n".join(linhas)
