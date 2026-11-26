"""Cadastro de contratos: carga a partir dos YAML atuais, retrato e versões dos parâmetros."""
from __future__ import annotations

import hashlib
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import yaml
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.contratos.catalogo import indicador, regras_do_contrato
from app.contratos.modelos import (Contrato, DocumentoTipo, Frase, IndicadorContrato, ItemForaDoPacote, ItemPacote,
                                   Pacote, PrecoItem, RegraContrato, VersaoParametros)

PASTA_YAML = Path(__file__).resolve().parents[2] / "parametros" / "contratos" / "055041-2025"   # HUEB
INICIO_PADRAO = date(2025, 1, 1)   # vigência inicial das regras e indicadores carregados dos YAML
CAMPOS_DOCUMENTO = {"id", "nome", "escopo", "pacotes", "clausula", "efeito", "fonte", "pede_data", "padrao"}


def dinheiro(v) -> Decimal:
    """Valor do YAML/planilha para Decimal sem passar pelo binário do float (plano 3.3)."""
    if isinstance(v, Decimal):
        return v
    return Decimal(str(v))


def _ler(pasta: Path, nome: str) -> dict:
    with open(pasta / nome, encoding="utf-8") as f:
        return yaml.safe_load(f)


TIPOS_EXTRAS_PADRAO = ["tc", "usg", "complicacao", "uti"]


def carregar_de_yaml(s: Session, por: str, pasta: Path = PASTA_YAML) -> Contrato:
    """Cadastra o contrato descrito em parametros/contratos/<pasta>/*.yaml (qualquer contrato; padrão: HUEB).
    Recusa se o número já existe."""
    pasta = Path(pasta)
    pac_raw, doc_raw = _ler(pasta, "pacotes.yaml"), _ler(pasta, "documentos.yaml")
    con_raw, frases = _ler(pasta, "contrato.yaml"), _ler(pasta, "frases.yaml")
    dados = con_raw["contrato"]
    if s.scalar(select(Contrato).where(Contrato.numero == str(dados["numero"]))):
        raise ValueError(f"Contrato {dados['numero']} já cadastrado.")

    tipos = list(((con_raw.get("regras") or {}).get("tipos_extras") or {}).keys()) or TIPOS_EXTRAS_PADRAO
    c = Contrato(numero=str(dados["numero"]), hospital=dados["hospital"], especialidade=dados["especialidade"],
                 linha_edital=dados.get("linha_edital"),
                 valor_total_clausula=dinheiro(dados["valor_total_cl_5_1"]) if dados.get("valor_total_cl_5_1") else None,
                 tipos_extras=tipos, pasta_parametros=pasta.name)
    s.add(c)
    s.flush()   # precisa do id para as tabelas ligadas só por contrato_id

    for ordem, p in enumerate(pac_raw["pacotes"]):
        pac = Pacote(ordem=ordem, codigo=p["id"], nome=p["nome"], nome_curto=p.get("nome_curto"),
                     procedimento=p["procedimento"], titulo_gacac=p["titulo_gacac"],
                     palavra_chave_procedimento=p["palavra_chave_procedimento"],
                     sigtap_principal=p["sigtap_principal"], valor_total=dinheiro(p["valor_total"]),
                     qtd_anual=p["qtd_anual"], internacao_minima_h=p["internacao_minima_h"],
                     clausula_internacao=p.get("clausula_internacao"), tem_oci=bool(p["tem_oci"]))
        for io, it in enumerate(p["itens"]):
            item = ItemPacote(ordem=io, sigtap=it["sigtap"], descricao=it["descricao"],
                              qtd_prevista=it["qtd_prevista"], base=it.get("base"), documentos=list(it["documentos"]))
            item.precos = [PrecoItem(valor=dinheiro(pr["valor"]), inicio=date.fromisoformat(str(pr["inicio"])),
                                     fim=date.fromisoformat(str(pr["fim"])) if pr.get("fim") else None)
                           for pr in it["precos"]]
            pac.itens.append(item)
        c.pacotes.append(pac)

    for sig, fora in (pac_raw.get("itens_fora_do_pacote") or {}).items():
        s.add(ItemForaDoPacote(contrato_id=c.id, sigtap=sig, descricao=fora["descricao"], valor=dinheiro(fora["valor"])))

    for ordem, d in enumerate(doc_raw["documentos"]):
        c.documentos.append(DocumentoTipo(
            codigo=d["id"], ordem=ordem, nome=d["nome"], escopo=d["escopo"], pacotes=list(d["pacotes"]),
            clausula=d.get("clausula"), efeito=d.get("efeito"), fonte=d.get("fonte"),
            pede_data=bool(d.get("pede_data", False)), padrao=d.get("padrao"),
            extra={k: v for k, v in d.items() if k not in CAMPOS_DOCUMENTO}))

    for chave, valor in frases.items():
        s.add(Frase(contrato_id=c.id, chave=chave, valor=valor))

    # ativa = ligada no contrato.yaml, como no núcleo (revisão v6, 2.1)
    for codigo, (ativa, params) in regras_do_contrato(con_raw, pac_raw).items():
        s.add(RegraContrato(contrato_id=c.id, regra=codigo, ativa=ativa,
                            parametros=json.loads(json.dumps(params, default=str)), inicio=INICIO_PADRAO))

    for ordem, ind in enumerate(con_raw["imr"]):
        params = {k: v for k, v in ind.items() if k not in ("id", "nome", "meta")}
        s.add(IndicadorContrato(contrato_id=c.id, indicador=indicador(ind), ordem=ordem, nome=ind["nome"],
                                meta=ind["meta"], parametros=json.loads(json.dumps(params, default=str)),
                                inicio=INICIO_PADRAO))
    s.flush()
    registrar_versao(s, c, "Carga inicial a partir de parametros/*.yaml", por)
    return c


# ------------------------------------------------------------------ retrato e versões

def _txt(v):
    if isinstance(v, Decimal):
        return format(v, "f")
    if isinstance(v, date):
        return v.isoformat()
    return v


def retrato(s: Session, contrato_id: int) -> dict:
    """Tudo que define o cálculo do contrato, em JSON estável (base da assinatura)."""
    c = s.get(Contrato, contrato_id)
    pac = [{"codigo": p.codigo, "nome": p.nome, "sigtap_principal": p.sigtap_principal,
            "valor_total": _txt(p.valor_total), "internacao_minima_h": p.internacao_minima_h, "tem_oci": p.tem_oci,
            "itens": [{"sigtap": i.sigtap, "qtd_prevista": i.qtd_prevista, "documentos": i.documentos,
                       "precos": [{"valor": _txt(pr.valor), "inicio": _txt(pr.inicio), "fim": _txt(pr.fim)}
                                  for pr in i.precos]} for i in p.itens]} for p in c.pacotes]
    docs = [{"codigo": d.codigo, "escopo": d.escopo, "pacotes": d.pacotes, "efeito": d.efeito, "padrao": d.padrao}
            for d in c.documentos]
    fora = [{"sigtap": f.sigtap, "valor": _txt(f.valor)}
            for f in s.scalars(select(ItemForaDoPacote).where(ItemForaDoPacote.contrato_id == contrato_id)
                               .order_by(ItemForaDoPacote.sigtap))]
    frases = {f.chave: f.valor for f in s.scalars(select(Frase).where(Frase.contrato_id == contrato_id))}
    regras = [{"regra": r.regra, "ativa": r.ativa, "parametros": r.parametros, "inicio": _txt(r.inicio),
               "fim": _txt(r.fim)}
              for r in s.scalars(select(RegraContrato).where(RegraContrato.contrato_id == contrato_id)
                                 .order_by(RegraContrato.regra, RegraContrato.inicio))]
    imr = [{"indicador": i.indicador, "parametros": i.parametros, "inicio": _txt(i.inicio), "fim": _txt(i.fim)}
           for i in s.scalars(select(IndicadorContrato).where(IndicadorContrato.contrato_id == contrato_id)
                              .order_by(IndicadorContrato.ordem, IndicadorContrato.inicio))]
    return {"pacotes": pac, "documentos": docs, "itens_fora_do_pacote": fora, "frases": frases, "regras": regras,
            "imr": imr}


def assinatura(r: dict) -> str:
    return hashlib.sha256(json.dumps(r, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def versao_atual(s: Session, contrato_id: int) -> VersaoParametros | None:
    return s.scalar(select(VersaoParametros).where(VersaoParametros.contrato_id == contrato_id)
                    .order_by(VersaoParametros.numero.desc()).limit(1))


def registrar_versao(s: Session, contrato: Contrato, motivo: str, por: str) -> VersaoParametros:
    """Grava uma versão nova só se o retrato mudou. Chamar depois de toda alteração de parâmetros."""
    r = retrato(s, contrato.id)
    a = assinatura(r)
    atual = versao_atual(s, contrato.id)
    if atual and atual.assinatura == a:
        return atual
    numero = (s.scalar(select(func.max(VersaoParametros.numero)).where(
        VersaoParametros.contrato_id == contrato.id)) or 0) + 1
    v = VersaoParametros(contrato_id=contrato.id, numero=numero, assinatura=a, retrato=r, motivo=motivo,
                         criado_por=por)
    s.add(v)
    s.flush()
    return v
