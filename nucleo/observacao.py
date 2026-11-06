"""Rascunho automático da coluna OBSERVAÇÕES (seção 4.4).

O texto é montado a partir do checklist e das decisões. Valores entre
parênteses vêm sempre do cálculo, para que texto e coluna VALOR DE GLOSA
nunca divirjam.
"""
from __future__ import annotations

from .calculo import CAMPOS_CORRIGIVEIS, Caso
from .parametros import Parametros, brl
from .regras import DECISAO_PROPOSTA, Apontamento

# Como cada documento ausente aparece na frase de glosa: (texto, gênero)
FALTANTES = {
    "anamnese_pre": ("a consulta pré-operatória", "f"),
    "pre_anestesica": ("a consulta pré-anestésica", "f"),
    "consulta_pos_1": ("a consulta pós-cirúrgica", "f"),
    "consulta_pos_2": ("a segunda consulta pós-operatória", "f"),
    "risco_cirurgico": ("o Risco Cirúrgico", "m"),
    "descricao_cirurgica": ("a descrição cirúrgica", "f"),
    "anatomopatologico": ("o anatomopatológico", "m"),
    "espermograma": ("a pesquisa de espermatozoide", "f"),
}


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
    n = f["nomes_documentos"]
    partes = []
    if caso.presente("risco_cirurgico"):
        partes.append(n["risco_cirurgico_com_apac"] if caso.presente("apac_risco") else n["risco_cirurgico_sem_apac"])
    for d in ("anamnese_pre", "pre_anestesica"):
        if caso.presente(d):
            partes.append(n[d])
    pos1, pos2 = caso.presente("consulta_pos_1"), caso.presente("consulta_pos_2")
    if caso.pacote.id == 2:
        if pos1 and pos2:
            partes.append(n["consultas_pos_duas"])
        elif pos1:
            partes.append(n["consulta_pos_1_so"])
        elif pos2:
            partes.append("a 2ª consulta pós-cirúrgica")
    elif pos1:
        partes.append(n["consulta_pos_1_unica"])
    for d in ("anatomopatologico", "espermograma", "retirada_duplo_j"):
        if caso.presente(d):
            partes.append(n[d])
    if not partes:
        return f["nada_encaminhado"]
    if partes == [n["anamnese_pre"]]:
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
        faltam = [d for a in r05 for d in a.docs if d in FALTANTES]
        valor_r05 = round(sum(_valor(a, decisoes) for a in r05), 2)
        if len(faltam) == 1:
            txt, gen = FALTANTES[faltam[0]]
            frase = f["glosa_um_item"].format(item=txt, valor=brl(valor_r05))
            if gen == "m":
                frase = frase.replace("Não foi encaminhada", "Não foi encaminhado")
            linhas.append(frase)
        elif faltam:
            linhas.append(f["glosa_varios_itens"].format(itens=_juntar([FALTANTES[d][0] for d in faltam]),
                                                         valor=brl(valor_r05)))

        especiais = {"R11": "glosa_duplo_j", "R10": "glosa_cardiologista", "R12": "glosa_ap_antes",
                     "R14": "glosa_pre_depois", "R09": "glosa_oci_vasectomia"}
        for a in apontamentos:
            dec = _decisao_efetiva(a, decisoes)
            if dec != "glosar":
                continue
            if a.regra in especiais:
                linhas.append(f[especiais[a.regra]].format(valor=brl(_valor(a, decisoes))))
            elif a.regra == "R06":
                linhas.append(f"{a.mensagem[:-1]}, gerando glosa do valor deste item ({brl(_valor(a, decisoes))}).")
            elif a.regra == "R08" and a.detalhe == "diferenca":
                linhas.append(f["glosa_excedente"].format(valor=brl(_valor(a, decisoes))))
            elif a.regra in ("R18", "R19"):
                linhas.append(f"{a.mensagem[:-1]}, gerando glosa do valor ({brl(_valor(a, decisoes))}).")
            elif a.regra == "R07":
                linhas.append(f"{a.mensagem[:-1]}; glosa do excedente ({brl(_valor(a, decisoes))}).")
            elif a.regra in ("R02", "R13", "R15", "R16", "R21", "R04", "R20"):
                # alerta que o auditor decidiu glosar
                linhas.append(f"{a.mensagem[:-1]}, gerando glosa ({brl(_valor(a, decisoes))}).")

        for a in apontamentos:
            if _decisao_efetiva(a, decisoes) == "sobrestar":
                linhas.append(f["sobrestado"].format(valor=brl(_valor(a, decisoes)),
                                                     item=_juntar([FALTANTES.get(d, (d, ""))[0] for d in a.docs]) or "documento"))

    for a in apontamentos:
        if a.regra == "R17":
            if a.detalhe == "aih_planilha":
                linhas.append(f["aih_divergente"])
            else:
                linhas.append(f["dado_divergente"].format(campo=CAMPOS_CORRIGIVEIS.get(a.detalhe, a.detalhe)))
        elif a.regra == "R21" and a.efeito == "observacao" and a.detalhe != "apac_risco":
            linhas.append("- " + a.mensagem)

    return "\n".join(linhas)
