"""Competência sintética do Lago Sul - Cirurgia Geral (055569/2026), julho/26, com os 5 pacientes que recorreram e as
glosas regulares da planilha de recurso dos auditores (SEI 221673229). Dados fictícios, só iniciais e valores.

Glosas regulares (Análise Técnica Inicial):
  A.S.T.    R$ 140,78  2ª consulta pós e anatomopatológico ausentes
  K.F.D.A.  R$ 100,00  2ª consulta pós ausente; APAC ausente (item 4)
  M.D.F.N.  R$ 100,00  pré-anestésica ausente
  S.F.A.    R$ 140,78  pré-anestésica e anatomopatológico ausentes
  S.F.F.    R$ 7.864,68 boletim anestésico de outro paciente (alerta glosado no total)
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

from nucleo import banco, servico
from nucleo.importar import Cabecalho, gravar
from nucleo.parametros import carregar

P = carregar("055569-2026")
PAC = P.pacotes[1]
HOJE = date(2026, 12, 4)
CONSULTA, OCI, COLE, AP = "03.01.01.007-2", "09.02.01.001-8", "04.07.03.003-4", "02.03.02.003-0"
COBRADOS = {CONSULTA: 4, OCI: 1, COLE: 1, AP: 1}
VALOR = 7864.68
# Planilha de recurso do hospital (jul/26), transcrita do PDF: fica fora do repositório, na pasta do gabarito do
# Lago Sul - Cirurgia Geral (variável FISCALIZACAO_GABARITO_CIRURGIA_GERAL_LAGOSUL).
ARQUIVO_RECURSO = Path("julho-2026-recurso") / "recurso_hospital_055569_07-2026.xlsx"

# iniciais → (nome, chave, AIH e admissão fictícios, documentos fora do normal). Só as iniciais e os valores vêm do
# recurso real (SEI 221673229): nada que identifique o paciente entra no repositório.
PACIENTES = {
    "A.S.T.": ("ANA SILVA TORRES", "10001", "900000000001-1", "2026-07-24",
               {"consulta_pos_2": {"status": "ausente"}, "anatomopatologico": {"status": "ausente"}}),
    "K.F.D.A.": ("KARLA FARIA DE ALMEIDA", "10002", "900000000002-2", "2026-07-17",
                 {"consulta_pos_2": {"status": "ausente"}, "apac_risco": {"status": "ausente"}}),
    "M.D.F.N.": ("MARIA DIAS FONTES NUNES", "10003", "900000000003-3", "2026-07-09",
                 {"pre_anestesica": {"status": "ausente"}}),
    "S.F.A.": ("SILVIA FARIAS ALVES", "10004", "900000000004-4", "2026-07-24",
               {"pre_anestesica": {"status": "ausente"}, "anatomopatologico": {"status": "ausente"}}),
    "S.F.F.": ("SANDRA FONSECA FREITAS", "10005", "900000000005-5", "2026-07-14",
               {"boletim_anestesico": {"status": "irregular",
                                       "motivo_irregularidade": "boletim de outro paciente"}}),
}


def _iso(d: str, dias: int) -> str:
    return date.fromordinal(date.fromisoformat(d).toordinal() + dias).isoformat()


def montar(conn=None, fechar: bool = True):
    """Grava, confere, valida, decide pela proposta (S.F.F.: alerta do boletim glosado no total) e fecha.
    Devolve (conn, comp_id)."""
    conn = conn or banco.conectar(":memory:")
    banco.sincronizar_parametros(conn, P)
    cab = Cabecalho("055569/2026", "07/2026", 7, 2026, "HOSPITAL LAGO SUL S/A")
    linhas = [{"nome": nome, "sigtap": COLE, "chave_sisreg": chave, "aih": aih,
               "procedimento": "COLECISTECTOMIA VIDEOLAPAROSCÓPICA", "valor": VALOR,
               "data_consulta_pre": _iso(adm, -10), "data_admissao": adm, "data_alta": _iso(adm, 1),
               "data_consulta_pos_1": _iso(adm, 8)}
              for nome, chave, aih, adm, _ in PACIENTES.values()]
    cid = gravar(conn, cab, linhas, P, "lagosul_07-2026.xlsx", None, reclamacoes=0)
    por_nome = {v[0]: (k, v) for k, v in PACIENTES.items()}
    for a in servico.atendimentos(conn, cid):
        _, (nome, chave, aih, adm, fora) = por_nome[a["nome"]]
        servico.salvar_cobrados(conn, a["id"], COBRADOS, {s: PAC.item(s).valor(date(2026, 7, 1)) for s in COBRADOS})
        docs = {d.id: {"status": "nao_se_aplica" if d.padrao else "presente"} for d in P.documentos_do_pacote(1)}
        datas = {"anamnese_pre": _iso(adm, -10), "pre_anestesica": _iso(adm, -10), "descricao_cirurgica": adm,
                 "consulta_pos_1": _iso(adm, 8), "consulta_pos_2": _iso(adm, 12), "anatomopatologico": _iso(adm, 10)}
        for k, v in datas.items():
            docs[k]["data_documento"] = v
        for k, v in fora.items():
            docs[k] = {**docs[k], **v}
            if v.get("status") == "ausente":
                docs[k].pop("data_documento", None)
        servico.salvar_documentos(conn, a["id"], docs)
        servico.salvar_atendimento(conn, a["id"], {"status": "conferido", "data_nascimento": "1980-01-01",
                                                   "data_autorizacao": _iso(adm, -20)})
    servico.validar_competencia(conn, cid, P, HOJE)
    for a in servico.atendimentos(conn, cid):
        for ap in servico.apontamentos(conn, a["id"]):
            if ap["efeito"] == "bloqueio":
                raise AssertionError(f"bloqueio inesperado: {ap['mensagem']}")
            dec = {"glosa_total": "glosar", "glosa_item": "glosar"}.get(ap["efeito"], "aceitar")
            valor, just = None, None
            if ap["regra"] == "R21" and ap["chave"].endswith("boletim_anestesico"):
                dec, just = "glosar", "boletim anestésico não pertence a este paciente"
                valor = servico.total_cobrado_atendimento(conn, a["id"])
            servico.decidir(conn, a["id"], ap, dec, valor, just, p=P)
    if fechar:
        servico.fechar_competencia(conn, cid, p=P)
    return conn, cid
