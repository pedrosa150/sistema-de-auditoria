"""Rascunho automático da coluna OBSERVAÇÕES (seção 4.4).

O texto é montado a partir do checklist e das decisões. Valores entre
parênteses vêm sempre do cálculo, para que texto e coluna VALOR DE GLOSA
nunca divirjam.
"""
from __future__ import annotations

import re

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
    if d and not d.get("orfa") and not d.get("desatualizada") and d.get("decisao") == "glosar":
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
    if caso.pacote.consulta_pos_final() == "consulta_pos_2":   # pacote com duas consultas pós (próstata)
        if pos1 and pos2:
            partes.append(v["consultas_pos_duas"])
        elif pos1:
            partes.append(v["consulta_pos_1_so"])
        elif pos2:
            partes.append(nome("consulta_pos_2"))
    elif pos1:
        partes.append(nome("consulta_pos_1"))
    # Demais documentos de itens do pacote (laudos, registros), na ordem dos itens
    ja_listados = {"risco_cirurgico", "anamnese_pre", "pre_anestesica", "consulta_pos_1", "consulta_pos_2",
                   "descricao_cirurgica"}
    for d in caso.pacote.documentos_dos_itens():
        if d not in ja_listados and caso.presente(d):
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
    # alerta glosado no total cobrado ("Glosar o total": R29, boletim ilegível; revisão v6, N.2)
    total_por_alerta = [a for a in apontamentos if a.efeito == "alerta" and not a.item_sigtap
                        and _decisao_efetiva(a, decisoes) == "glosar"
                        and _valor(a, decisoes) >= caso.total_cobrado - 0.005 > 0]
    if not total and total_por_alerta:
        a = total_por_alerta[0]
        total = [a]
        valor = brl(caso.total_cobrado)
        if a.regra == "R29" and caso.at.get("data_consulta_pre") and caso.at.get("data_autorizacao"):
            linhas.append(f.get("glosa_pre_antes_autorizacao",
                                "Consulta pré-operatória ({pre}) anterior à autorização do SISREG ({autorizacao}): "
                                "paciente atendido antes da regulação, gerando glosa ({valor}).").format(
                pre=f"{caso.at['data_consulta_pre']:%d/%m/%Y}",
                autorizacao=f"{caso.at['data_autorizacao']:%d/%m/%Y}", valor=valor))
        else:
            linhas.append(f.get("glosa_total_por_alerta", "{descricao}: glosa total do valor cobrado ({valor}).").format(
                regra=nome_regra(a.regra, p), descricao=a.mensagem.rstrip("."), valor=valor))
    elif total:
        a = total[0]
        if a.regra == "R24":
            nome_doc = p.documentos[a.docs[0]].nome if a.docs and a.docs[0] in p.documentos else "o documento"
            # só a 1ª letra em minúscula: siglas no meio do nome ficam ("chave no SISREG", Otorrino)
            linhas.append(f["doc_glosa_total"].format(documento=nome_doc[:1].lower() + nome_doc[1:],
                                                      valor=brl(caso.total_cobrado)))
        else:
            chave = {"R23": "aih_ausente", "R01": "sisreg_ausente", "R03": "menor_idade",
                     "R27": "fora_da_competencia", "R28": "nenhum_lado"}[a.regra]
            data = caso.at.get("data_cirurgia")
            linhas.append(f[chave].format(valor=brl(caso.total_cobrado),
                                          data=data.strftime("%d/%m/%Y") if data else "-",
                                          competencia=caso.data_ref.strftime("%m/%Y")))

    if caso.conferido:
        linhas.append(frase_encaminhou(caso, p))
        linhas.extend(linhas_documentos_gerais(caso, p))
        linhas.extend(linhas_itens_nao_cobrados(caso, p))
    if (o_que_houve := intercorrencia(caso)):
        linhas.append(f.get("intercorrencia_nao_comunicada",
                            "Intercorrência grave não comunicada à fiscalização: {descricao}.").format(
            descricao=o_que_houve.rstrip(". ")))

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
                     "R14": "glosa_pre_depois", "R09": "glosa_oci_vasectomia", "R26": "glosa_unilateral"}
        for a in apontamentos:
            if _decisao_efetiva(a, decisoes) != "glosar" or a.regra == "R05" or a.efeito == "glosa_total":
                continue
            valor = brl(_valor(a, decisoes))
            descricao = a.mensagem.rstrip(".")
            if a.regra in especiais and a.efeito == "glosa_item":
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
            elif a.regra in ("R18", "R19", "R30"):
                linhas.append(f["glosa_extra"].format(descricao=descricao, valor=valor))
            elif a.regra == "R29" and caso.at.get("data_consulta_pre") and caso.at.get("data_autorizacao"):
                # alerta que o auditor glosou (São Mateus, Agosto/26: glosa do total cobrado)
                linhas.append(f.get("glosa_pre_antes_autorizacao",
                                    "Consulta pré-operatória ({pre}) anterior à autorização do SISREG ({autorizacao}): "
                                    "paciente atendido antes da regulação, gerando glosa ({valor}).").format(
                    pre=f"{caso.at['data_consulta_pre']:%d/%m/%Y}",
                    autorizacao=f"{caso.at['data_autorizacao']:%d/%m/%Y}", valor=valor))
            else:
                # qualquer outra glosa decidida (inclusive alertas glosados pelo auditor) também vai para o texto
                linhas.append(f["glosa_generica"].format(regra=nome_regra(a.regra, p), descricao=descricao, valor=valor))


    nao_cobrada = {"R12": "obs_ap_antes_nao_cobrada", "R14": "obs_pre_depois_nao_cobrada"}
    for a in apontamentos:
        if a.regra in nao_cobrada and a.efeito == "observacao":   # dúvida 26: consulta não cobrada, só registra
            linhas.append(f[nao_cobrada[a.regra]])
        elif a.regra == "R17":
            if a.detalhe == "aih_planilha":
                linhas.append(f["aih_divergente"])
            else:
                linhas.append(f["dado_divergente"].format(campo=CAMPOS_CORRIGIVEIS.get(a.detalhe, a.detalhe)))

    # Alertas de prazo e de risco que o auditor aceitou viram linha informativa (cliente, 13/11/2026).
    # Alerta glosado já aparece como glosa acima.
    for a in apontamentos:
        if a.efeito == "alerta" and _decisao_efetiva(a, decisoes) != "glosar":
            frase = frase_alerta(a, caso, p)
            if frase:
                linhas.append(frase)

    return "\n".join(linhas)


# Intercorrência grave não comunicada à fiscalização (relatório, item 4; Pedro, 08/12/2026): o auditor marca na tela
# do paciente e escreve o que houve. Fica no JSON de correções do atendimento, como o lado operado.
CHAVE_INTERCORRENCIA = "intercorrencia_nao_comunicada"


def intercorrencia(caso: Caso) -> str:
    """O que houve na intercorrência grave não comunicada ('' = o auditor não marcou)."""
    return str(caso.at.get(CHAVE_INTERCORRENCIA) or "").strip()


def _genero(p: Parametros, doc_id: str) -> tuple[str, str]:
    """(nome, gênero) de um documento geral para as linhas da observação (frases.yaml, documentos_gerais)."""
    n = (p.frases.get("documentos_gerais") or {}).get(doc_id)
    if n:
        return n["texto"], n.get("genero", "m")
    d = p.documentos.get(doc_id)
    return (d.nome if d else doc_id), "m"


def linhas_documentos_gerais(caso: Caso, p: Parametros) -> list[str]:
    """Uma linha por documento geral, na ordem do checklist: recebido, não recebido ou irregular (com o motivo).
    Declaração de óbito só quando houve óbito. Documento ainda não marcado fica de fora (é bloqueio na validação)."""
    out = []
    for d in p.documentos_do_pacote(caso.pacote.id, "geral"):
        st = caso.status(d.id)
        if st in (None, "nao_se_aplica") or (d.id == "declaracao_obito" and not caso.at.get("houve_obito")):
            continue
        nome, genero = _genero(p, d.id)
        a = "a" if genero == "f" else "o"
        if st == "presente":
            situacao = f"recebid{a}"
        elif st == "irregular":
            motivo = (caso.docs.get(d.id) or {}).get("motivo_irregularidade")
            situacao = f"irregular ({motivo})" if motivo else "irregular"
        else:
            situacao = f"não recebid{a}"
        out.append(p.frases["doc_geral_linha"].format(documento=nome, situacao=situacao))
    return out


def linhas_itens_nao_cobrados(caso: Caso, p: Parametros) -> list[str]:
    """Uma linha por documento de item do pacote que a Contratada não cobrou ("- 2ª consulta pós-operatória (após o
    histopatológico): não cobrada."), no mesmo formato dos documentos gerais e na ordem dos itens (Pedro, 04/12/2026).
    Quais unidades foram cobradas vem da conferência (docs_cobrados), como na tela do paciente."""
    out = []
    duas_pos = caso.pacote.consulta_pos_final() == "consulta_pos_2"
    # documento de mais de um item (Otorrino: a descrição cirúrgica da septoplastia e da turbinectomia) sai uma vez, e
    # só se nenhum item cobrado o usa
    vistos = {d for it in caso.pacote.itens if caso.cobrados.get(it.sigtap)
              for d in caso.docs_cobrados.get(it.sigtap, [])}
    for it in caso.pacote.itens:
        for d in it.documentos:
            if d in vistos:
                continue
            vistos.add(d)
            # o mesmo nome das frases ("a pré-anestésica" → "Pré-anestésica"), para o gênero concordar
            texto, genero = _nome(p, d)
            if d == "consulta_pos_1" and duas_pos:
                texto = p.frases["variantes_encaminhou"].get("consulta_pos_1_so", texto)
            texto = re.sub(r"^(a|o|as|os)\s+", "", texto)
            out.append(p.frases["doc_geral_linha"].format(documento=texto[0].upper() + texto[1:],
                                                          situacao="não cobrada" if genero == "f" else "não cobrado"))
    return out


def frase_alerta(a: Apontamento, caso: Caso, p: Parametros) -> str | None:
    """Linha da observação para um alerta aceito: prazos (R02, R13, R15) e risco que indicou internação (R20).
    Os números são recalculados das datas do caso, com a mesma conta das regras."""
    from .calculo import para_data
    f, at = p.frases, caso.at

    def dias(x, y):
        return (y - x).days if x and y else None

    from .regras import data_da_cirurgia, depois_de, inicio_dos_prazos, prazo_consulta_pos, prazo_cirurgia
    # Revisão v6, 1.1: os números vêm das mesmas funções das regras (sem "None dias" com a admissão vazia)
    if a.regra == "R02":
        return f["alerta_autorizacao_vencida"].format(
            dias=dias(at.get("data_autorizacao"), data_da_cirurgia(caso)[0]),
            limite=p.prazos["autorizacao_validade_dias"])
    if a.regra == "R13":
        prazos = caso.pacote.prazos_consulta_pos
        cfg = next((c for c in prazos if c["documento"] == a.detalhe), None) if len(prazos) > 1 else             (prazos[0] if prazos else None)
        if cfg is None:
            return None
        d, lim, unid = prazo_consulta_pos(caso, cfg)
        if d is None:
            return None
        texto = None
        if len(prazos) > 1:   # 058167/2026: um prazo por consulta pós (1ª em dias úteis)
            nome = "2ª consulta pós-operatória" if cfg["documento"] == "consulta_pos_2" else "1ª consulta pós-operatória"
            texto = f.get("alerta_consulta_pos_n", "- {consulta} realizada {dias} {unidade} após a cirurgia, fora do "
                                                   "prazo do contrato ({limite} {unidade}).").format(
                consulta=nome, dias=d, limite=lim, unidade=unid)
        else:
            texto = f["alerta_consulta_pos"].format(dias=d, limite=lim)
        if inicio_dos_prazos(caso)[1] == "autorização do SISREG":
            texto = texto.replace("após a cirurgia", depois_de("autorização do SISREG"))
        return texto
    if a.regra == "R15" and a.detalhe == "enc":
        return f["alerta_primeira_consulta"].format(
            dias=dias(at.get("data_autorizacao"), at.get("data_consulta_pre")),
            limite=p.prazos["encaminhamento_consulta_dias"])
    if a.regra == "R15" and a.detalhe == "cir" and p.prazos.get("cirurgia_inicio_documentos"):
        # Otorrino (057933/2026, cl. 4.5.8.1.5): dias úteis desde a conclusão do pré-operatório
        d, lim, unid, _ = prazo_cirurgia(caso, p)
        return f.get("alerta_preop_cirurgia", "- Cirurgia realizada {dias} {unidade} após a conclusão do "
                                              "pré-operatório, acima do prazo do contrato ({limite} {unidade}).").format(
            dias=d, limite=lim, unidade=unid) if d is not None else None
    if a.regra == "R15" and a.detalhe == "cir" and p.prazos.get("cirurgia_inicio_documento"):
        # 058167/2026: dias úteis desde a liberação do risco cirúrgico (cl. 4.5.27.2.4)
        d, lim, unid, doc = prazo_cirurgia(caso, p)
        return f.get("alerta_risco_cirurgia", "- Cirurgia realizada {dias} {unidade} após {documento}, acima do "
                                              "prazo do contrato ({limite} {unidade}).").format(
            dias=d, limite=lim, unidade=unid, documento=_nome(p, doc)[0])
    if a.regra == "R15" and a.detalhe == "cir":
        d, lim, _, _ = prazo_cirurgia(caso, p)
        return f["alerta_consulta_cirurgia"].format(dias=d, limite=lim) if d is not None else None
    if a.regra == "R15" and a.detalhe.startswith("exame-"):
        doc = a.detalhe[len("exame-"):]
        nome = _nome(p, doc)[0]
        return f["alerta_exame"].format(
            documento=nome[0].upper() + nome[1:],
            dias=dias(at.get("data_consulta_pre"), para_data((caso.docs.get(doc) or {}).get("data_documento"))),
            limite=p.prazos["exames_pre_consulta_dias"])
    if a.regra == "R20":
        return f["alerta_risco_internacao"]
    if a.regra == "R29":   # aceito pelo auditor: fica registrado na observação
        return f.get("alerta_pre_antes_autorizacao",
                     "- Consulta pré-operatória ({pre}) anterior à autorização do SISREG ({autorizacao}).").format(
            pre=f"{at['data_consulta_pre']:%d/%m/%Y}", autorizacao=f"{at['data_autorizacao']:%d/%m/%Y}")
    return None   # duplicidade e alertas internos (soma dos itens, documentos) não entram
