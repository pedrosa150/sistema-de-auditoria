"""Contrato 057933/2026 — HUEB, Otorrinolaringologia (docs/plano_contrato_otorrino_hueb.md).

Um pacote (septoplastia, R$ 7.364,88) com turbinectomia ×2 e anatomopatológico ×2 comprovados por um documento só,
videoendoscopia nasal e OCI de risco cobradas como extras pela tabela SIGTAP, pacientes devolvidos à regulação
cobrando só a consulta, chave SISREG não fechada e boletim anestésico com glosa total, R12 desligada, prazo da cirurgia
contado do fim do pré-operatório, IMR próprio (cl. 7.1.3) e os pontos para esclarecimento do relatório. Decisões do
Pedro de 14/12/2026. Dados fictícios.
"""
from datetime import date

import openpyxl
import pytest

from nucleo import banco, imr, relatorio, servico
from nucleo.calculo import consolidar, montar_caso, sem_cirurgia_cobrada
from nucleo.importar import (datas_da_consulta_pos, datas_do_meio_da_consulta_pos, extras_configurados, gravar,
                             ler_planilha, validar_linhas)
from nucleo.observacao import linhas_itens_nao_cobrados
from nucleo.parametros import carregar, contratos_disponiveis
from nucleo.regras import DECISAO_PROPOSTA, Contexto, aplicar_regras, conclusao_pre_operatorio
from nucleo.servico import decisoes_propostas

C = carregar("057933-2026")
SEPTO = C.pacotes[1]
HOJE = date(2026, 12, 14)
REF = date(2026, 10, 1)
CONSULTA, SEPTOPLASTIA, TURBI, AP = "03.01.01.007-2", "04.04.01.052-0", "04.04.01.041-5", "02.03.02.003-0"
VIDEO, OCI = "02.09.04.004-1", "09.02.01.001-8"
OBS_PACOTE = ("COBRANÇA: septoplastia reparadora (R$ 7.364,88), incluindo turbinectomia e serviços do pacote; "
              "videoendoscopia nasal (R$ 45,50; SIGTAP 0209040041); OCI avaliação de risco cirúrgico (R$ 130,00; "
              "SIGTAP 0902010018).")
OBS_DEVOLVIDO = ("COBRANÇA MANTIDA: CONSULTA MÉDICA EM ATENÇÃO ESPECIALIZADA — R$ 100,00. PACIENTE DEVOLVIDO A "
                 "REGULAÇÃO - FOI REALIZADO CONSULTA COM ESPECIALISTA.")
PACOTE_CHEIO = "0404010520 + 0404010415 + 0209040041 + 0902010018"
OPERADO = (date(2026, 10, 7), date(2026, 10, 24), date(2026, 10, 24), "02/11/2026; 11/11/2026")
NAO_OPERADO = (None, None, None, None)

# nome, célula SIGTAP, procedimento, valor, observação, datas (pré, admissão, alta, pós)
LINHAS = [
    ("PACIENTE COMPLETO", PACOTE_CHEIO, "SEPTOPLASTIA + TURBINECTOMIA + VIDEOENDOSCOPIA NASAL + RISCO CIRÚRGICO",
     7540.38, OBS_PACOTE, OPERADO),
    ("PACIENTE SEM OCI", "0404010520 + 0404010415 + 0209040041", "SEPTOPLASTIA + TURBINECTOMIA + VIDEOENDOSCOPIA NASAL",
     7410.38, "COBRANÇA: septoplastia reparadora (R$ 7.364,88); videoendoscopia nasal (R$ 45,50).",
     (date(2026, 10, 7), date(2026, 10, 24), date(2026, 10, 24), "28/10/2026; 30/10/2026; 11/11/2026")),
    ("PACIENTE DEVOLVIDO", "301010072", "CONSULTA MÉDICA EM ATENÇÃO ESPECIALIZADA", 100.00, OBS_DEVOLVIDO,
     NAO_OPERADO),
    ("PACIENTE CONSULTAS E OCI", "301010072", "CONSULTA MÉDICA EM ATENÇÃO ESPECIALIZADA + OCI", 330.00,
     "COBRANÇA MANTIDA: CONSULTA MÉDICA EM ATENÇÃO ESPECIALIZADA + OCI — R$ 330,00. PACIENTE REALIZOU CONSULTA PRE, "
     "RISCO E PRE ANESTESICA", NAO_OPERADO),
    ("PACIENTE COM SOBRA", "301010072 + 0902010018", "CONSULTA MÉDICA EM ATENÇÃO ESPECIALIZADA + OCI", 240.00,
     "COBRANÇA MANTIDA: CONSULTA MÉDICA EM ATENÇÃO ESPECIALIZADA + OCI — R$ 240,00.", NAO_OPERADO),
]


def planilha(tmp_path, linhas=LINHAS, rotulo="057933/2026 - 10/2026"):
    """Formato do HUEB: 3 linhas de cabeçalho mescladas, títulos, "R$" e o valor em duas colunas."""
    wb = openpyxl.Workbook()
    ws = wb.active
    for t in ("PLANILHA DE FATURAMENTO", "HOSPITAL HUEB LTDA", rotulo):
        ws.append([t])
    ws.append(["Nº", "NOME DO PACIENTE", "CODIGO SIGTAP", "Nº DA CHAVE\nSISREG", "Nº DA AIH",
               "DATA CONSULTA MÉDICA PRE\nCIRURGICA", "DATA DE ADMISSÃO", "DATA DA ALTA",
               "DATA DA CONSULTA PÓS OPERATORIA", "PROCEDIMENTO", "VALOR DO PROCEDIMENTO", None, "OBSERVAÇÃO"])
    for n, (nome, sig, proc, valor, obs, datas) in enumerate(linhas, start=1):
        operado = datas[1] is not None
        ws.append([n, nome, sig, str(20000 + n) if operado else None, f"53265006{n:04d}-0" if operado else None,
                   *datas, proc, "R$", valor, obs])
    ws.append([None] * 10 + ["R$", round(sum(l[3] for l in linhas), 2), None])
    for r in ("A1:M1", "A2:M2", "A3:M3", "K4:L4"):
        ws.merge_cells(r)
    arq = tmp_path / "hueb_otorrino.xlsx"
    wb.save(arq)
    return arq


def importar(tmp_path, linhas=LINHAS, rotulo="057933/2026 - 10/2026", conn=None):
    l = ler_planilha(str(planilha(tmp_path, linhas, rotulo)))
    if conn is None:
        conn = banco.conectar(tmp_path / "x.db", "057933-2026")
        banco.sincronizar_parametros(conn, C)
    comp = gravar(conn, l.cabecalho, l.linhas, C, "x.xlsx", l.total_declarado, None, None, 0)
    return l, conn, comp


def _ats(conn, comp=None):
    sql = "SELECT * FROM atendimento" + (" WHERE competencia_id=?" if comp else "")
    return {r["nome"]: dict(r) for r in conn.execute(sql, (comp,) if comp else ())}


# ------------------------------------------------------------------ cadastro
def test_contrato_cadastrado():
    assert "057933-2026" in contratos_disponiveis()
    assert (C.contrato["numero"], C.contrato["hospital"], C.contrato["hospital_curto"]) == (
        "057933/2026", "HOSPITAL HUEB LTDA", "HUEB - Otorrino")
    assert C.contrato["linha_edital"] == "Edital de Credenciamento nº 03/2026 - Contrato Nº 057933/2026"
    assert C.contrato["citacao_intercorrencia"][0].startswith("11.18.26. ")


def test_pacote_e_valor_da_clausula_5_1():
    assert list(C.pacotes) == [1] and SEPTO.sigtap_principal == SEPTOPLASTIA
    assert [(i.sigtap, i.qtd_prevista, i.valor(REF)) for i in SEPTO.itens] == [
        (CONSULTA, 4, 100.00), (SEPTOPLASTIA, 1, 5273.50), (TURBI, 2, 804.91), (AP, 2, 40.78)]
    assert SEPTO.valor_contratual(REF) == pytest.approx(7364.88) == SEPTO.valor_total
    assert C.contrato["valor_total_cl_5_1"] == pytest.approx(round(7364.88 * 842 * 1.1, 2))
    assert [i.uma_prova_para_todas for i in SEPTO.itens] == [False, False, True, True]


def test_regras_desligadas_e_documentos():
    assert {"R03", "R12"} <= set(C.regras["desligadas"])
    efeitos = {d.id: d.efeito for d in C.documentos_do_pacote(1, "geral")}
    assert efeitos["fechamento_chave"] == efeitos["boletim_anestesico"] == efeitos["doc_foto"] == "glosa_total"
    assert efeitos["tcle"] == efeitos["apac_risco"] == efeitos["evolucao_alta"] == "observacao"
    assert {d.id for d in C.documentos.values() if d.so_com_cirurgia} == {
        "aih", "evolucao_alta", "boletim_anestesico", "declaracao_obito"}


def test_consulta_so_e_deste_pacote():
    assert C.pacote_por_sigtap(CONSULTA) is SEPTO


# ------------------------------------------------------------------ importação
def test_leitura_divide_a_celula_sigtap(tmp_path):
    l = ler_planilha(str(planilha(tmp_path)))
    assert (l.cabecalho.contrato, l.cabecalho.rotulo, len(l.linhas)) == ("057933/2026", "10/2026", 5)
    cheio = l.linhas[0]
    assert cheio["sigtap"] == SEPTOPLASTIA
    assert cheio["procedimento"].endswith(f"+ SIGTAP {TURBI} + SIGTAP {VIDEO} + SIGTAP {OCI}")
    assert l.linhas[2]["sigtap"] == CONSULTA


def test_extras_pelo_contrato_e_nao_pelos_reais_da_observacao(tmp_path):
    l = ler_planilha(str(planilha(tmp_path)))
    ex = lambda i: [(e["sigtap"], e["tipo"], e["valor"]) for e in extras_configurados(l.linhas[i], SEPTO)]  # noqa: E731
    assert ex(0) == [(VIDEO, "videoendoscopia", 45.50), (OCI, "oci", 130.00)]     # nunca os R$ 7.364,88
    assert ex(1) == [(VIDEO, "videoendoscopia", 45.50)]
    assert ex(2) == []
    assert ex(3) == [(OCI, "oci", 130.00)]                                         # "+ OCI" sem o código
    assert ex(4) == [(OCI, "oci", 130.00)]


def test_palavra_na_observacao_nao_tira_extra_do_pacote():
    """Cobrança só do pacote, com a OBSERVAÇÃO citando a videoendoscopia: o valor não comporta o pacote + o vídeo."""
    linha = {"sigtap": SEPTOPLASTIA, "procedimento": "SEPTOPLASTIA", "valor": 7364.88,
             "observacao": "Videoendoscopia nasal não cobrada."}
    assert extras_configurados(linha, SEPTO) == []


def test_previa_sem_erro_com_os_avisos(tmp_path):
    l = ler_planilha(str(planilha(tmp_path)))
    probs = validar_linhas(l.linhas, C, hoje=HOJE, data_ref=REF)
    assert not [m for pr in probs for n, m in pr if n == "erro"]
    msgs = [" | ".join(m for n, m in pr) for pr in probs]
    assert "Cobrança parcial" not in msgs[0] and "Cobrança parcial" not in msgs[1]
    assert "Cobrança parcial de R$ 100,00: 1 × " in msgs[2]
    assert "Cobrança parcial de R$ 330,00: 2 × " in msgs[3]
    assert "R$ 10,00 sem item correspondente" in msgs[4]
    assert "Mais de duas datas na consulta pós: 30/10/2026" in msgs[1]


def test_tres_datas_na_consulta_pos():
    assert datas_da_consulta_pos("28/10/2026; 30/10/2026; 11/11/2026") == (date(2026, 10, 28), date(2026, 11, 11))
    assert datas_do_meio_da_consulta_pos("28/10/2026; 30/10/2026; 11/11/2026") == ["30/10/2026"]
    assert datas_do_meio_da_consulta_pos("02/11/2026; 11/11/2026") == []
    assert datas_da_consulta_pos("02/11/2026;") is None


def test_gravacao_pacote_extras_e_cobrancas_parciais(tmp_path):
    l, conn, _ = importar(tmp_path)
    ats = _ats(conn)
    extras = sorted((r["nome"], r["tipo"], r["sigtap"], r["valor_cobrado"], r["tem_justificativa"]) for r in
                    conn.execute("SELECT a.nome, e.* FROM item_extra e JOIN atendimento a ON a.id = e.atendimento_id"))
    assert extras == [("PACIENTE COM SOBRA", "exame", None, 10.00, 0),
                      ("PACIENTE COM SOBRA", "oci", OCI, 130.00, 0),
                      ("PACIENTE COMPLETO", "oci", OCI, 130.00, 0),
                      ("PACIENTE COMPLETO", "videoendoscopia", VIDEO, 45.50, 0),
                      ("PACIENTE CONSULTAS E OCI", "oci", OCI, 130.00, 0),
                      ("PACIENTE SEM OCI", "videoendoscopia", VIDEO, 45.50, 0)]

    def cob(nome):
        return {r["sigtap"]: r["qtd_cobrada"] for r in conn.execute(
            "SELECT sigtap, qtd_cobrada FROM item_cobrado WHERE atendimento_id=?", (ats[nome]["id"],))}
    assert cob("PACIENTE COMPLETO") == {CONSULTA: 4, SEPTOPLASTIA: 1, TURBI: 2, AP: 2}
    assert ats["PACIENTE COMPLETO"]["valor_cobrado"] == pytest.approx(7364.88)
    assert cob("PACIENTE DEVOLVIDO") == {CONSULTA: 1}
    assert cob("PACIENTE CONSULTAS E OCI") == {CONSULTA: 2}
    assert cob("PACIENTE COM SOBRA") == {CONSULTA: 1}
    total = conn.execute("SELECT SUM(valor_cobrado) FROM atendimento").fetchone()[0] + conn.execute(
        "SELECT SUM(valor_cobrado) FROM item_extra").fetchone()[0]
    assert round(total, 2) == pytest.approx(l.total_declarado)
    # não operado: documentos só da cirurgia já entram como "não se aplica"
    docs = {r["documento_id"]: r["status"] for r in conn.execute(
        "SELECT documento_id, status FROM verificacao_documento WHERE atendimento_id=?",
        (ats["PACIENTE DEVOLVIDO"]["id"],))}
    assert {d for d, s in docs.items() if s == "nao_se_aplica"} == {
        "aih", "evolucao_alta", "boletim_anestesico", "declaracao_obito"}
    # três datas na pós: a 1ª e a última
    sem_oci = ats["PACIENTE SEM OCI"]
    assert sem_oci["data_consulta_pos_1"] == "2026-10-28"


# ------------------------------------------------------------------ cálculo e regras (casos montados à mão)
def _docs(**muda):
    d = {doc.id: {"status": "presente", "data_documento": None} for doc in C.documentos_do_pacote(1)}
    d["declaracao_obito"] = {"status": "nao_se_aplica"}
    for k, v in muda.items():
        d[k] = v if isinstance(v, dict) else {"status": v, "data_documento": None}
    return d


def _caso(docs=None, cobrados=None, extras=None, **at):
    base = {"id": 1, "nome": "X", "chave_sisreg": "123", "valor_cobrado": 7364.88, "status": "conferido",
            "correcoes": {}, "data_consulta_pre": "2026-10-07", "data_admissao": "2026-10-24",
            "data_alta": "2026-10-24", "data_autorizacao": "2026-09-28"}
    base.update(at)
    cob = cobrados if cobrados is not None else {CONSULTA: 4, SEPTOPLASTIA: 1, TURBI: 2, AP: 2}
    return montar_caso(base, SEPTO, docs if docs is not None else _docs(), cob, extras or [], REF)


def _glosa(c):
    aps = aplicar_regras(c, Contexto(C, HOJE, []))
    return consolidar(c, decisoes_propostas([a.__dict__ | {"chave": a.chave} for a in aps])), aps


def test_turbinectomia_e_ap_com_um_documento_para_as_duas_unidades():
    r, _ = _glosa(_caso())
    assert r.glosa == 0                                          # descrição e AP presentes: nada glosado
    r, _ = _glosa(_caso(_docs(anatomopatologico="ausente")))
    assert r.glosa == pytest.approx(81.56)                       # 2 × 40,78 (Outubro/26)
    r, _ = _glosa(_caso(_docs(anatomopatologico="irregular")))
    assert r.glosa == pytest.approx(81.56)


def test_boletim_anestesico_irregular_ou_ausente_glosa_tudo():
    for st in ("ausente", "irregular"):
        r, aps = _glosa(_caso(_docs(boletim_anestesico=st)))
        assert r.glosa_total and r.glosa == pytest.approx(7364.88), st
        assert any(a.regra == "R24" and a.detalhe == "boletim_anestesico" for a in aps)


def test_chave_nao_fechada_glosa_o_valor_cobrado():
    nao_op = _docs(aih="nao_se_aplica", boletim_anestesico="nao_se_aplica", evolucao_alta="nao_se_aplica",
                   fechamento_chave="irregular")
    c = _caso(nao_op, {CONSULTA: 1}, valor_cobrado=100.0, data_admissao=None, data_alta=None)
    assert sem_cirurgia_cobrada(c)
    r, _ = _glosa(c)
    assert r.glosa_total and r.glosa == pytest.approx(100.0)


def test_nao_operado_sem_aih_nem_boletim_nao_bloqueia_nem_glosa():
    docs = _docs(aih={"status": None}, boletim_anestesico={"status": None}, evolucao_alta={"status": None})
    c = _caso(docs, {CONSULTA: 1}, valor_cobrado=100.0, data_admissao=None, data_alta=None)
    r, aps = _glosa(c)
    assert r.glosa == 0 and not [a for a in aps if a.efeito in ("bloqueio", "glosa_total")]


def test_r12_desligada_segunda_pos_antes_do_ap():
    docs = _docs(consulta_pos_2={"status": "presente", "data_documento": "2026-11-07"},
                 anatomopatologico={"status": "presente", "data_documento": "2026-11-10"})
    _, aps = _glosa(_caso(docs))
    assert not [a for a in aps if a.regra == "R12"]


def test_r13_prazos_das_duas_consultas_pos():
    docs = _docs(consulta_pos_1={"status": "presente", "data_documento": "2026-11-10"},   # 12 dias úteis
                 consulta_pos_2={"status": "presente", "data_documento": "2026-11-30"})   # 37 dias
    _, aps = _glosa(_caso(docs))
    r13 = sorted(a.mensagem for a in aps if a.regra == "R13")
    assert len(r13) == 2 and all(a.efeito == "alerta" for a in aps if a.regra == "R13")
    assert "(limite 10)" in r13[0] and "dias úteis" in r13[0] and "(limite 30)" in r13[1]


def test_r13_nao_avalia_consulta_pos_ausente():
    """A data da planilha era da 2ª pós (Outubro/26, nº 6): consulta ausente não tem prazo a conferir."""
    docs = _docs(consulta_pos_1="ausente")
    _, aps = _glosa(_caso(docs, data_consulta_pos_1="2026-11-11"))
    assert not [a for a in aps if a.regra == "R13"]


def test_r15_prazo_da_cirurgia_conta_do_fim_do_pre_operatorio():
    docs = _docs(anamnese_pre={"status": "presente", "data_documento": "2026-09-01"},
                 pre_anestesica={"status": "presente", "data_documento": "2026-10-20"})
    oci = [{"id": 9, "tipo": "oci", "sigtap": OCI, "qtd": 1, "valor_cobrado": 130.0, "tem_justificativa": 1,
            "data_exame": "2026-10-22"}]
    c = _caso(docs, extras=oci, data_consulta_pre="2026-09-01")
    assert conclusao_pre_operatorio(c, C) == date(2026, 10, 22)
    _, aps = _glosa(c)
    assert not [a for a in aps if a.regra == "R15" and "pré-operatório" in a.mensagem]
    # sem a pré-anestésica e sem a OCI: conta da consulta pré (01/09), bem mais de 15 dias úteis
    c = _caso(_docs(anamnese_pre={"status": "presente", "data_documento": "2026-09-01"}, pre_anestesica="ausente"),
              data_consulta_pre="2026-09-01")
    _, aps = _glosa(c)
    msg = [a.mensagem for a in aps if a.regra == "R15" and "pré-operatório" in a.mensagem]
    assert msg and "(limite 15)" in msg[0] and all(a.efeito == "alerta" for a in aps if a.regra == "R15")


def test_descricao_cirurgica_nao_cobrada_sai_uma_vez():
    c = _caso(_docs(), {CONSULTA: 1}, valor_cobrado=100.0, data_admissao=None, data_alta=None)
    linhas = linhas_itens_nao_cobrados(c, C)
    assert sum("Descrição cirúrgica" in x for x in linhas) == 1
    # operado sem a turbinectomia cobrada: a descrição é da septoplastia, cobrada; não sai como "não cobrada"
    c = _caso(_docs(), {CONSULTA: 4, SEPTOPLASTIA: 1, AP: 2})
    assert not [x for x in linhas_itens_nao_cobrados(c, C) if "Descrição cirúrgica" in x]


# ------------------------------------------------------------------ IMR (cl. 7.1.3)
def _conferir_e_decidir(conn, comp, marcas):
    """marcas: nome -> (documentos que mudam, complicação)."""
    for at in servico.atendimentos(conn, comp):
        muda, complicacao = marcas.get(at["nome"], ({}, False))
        operado = at["sigtap_importado"] == SEPTOPLASTIA
        docs = {d.id: {"status": "presente"} for d in C.documentos_do_pacote(1)}
        docs["declaracao_obito"] = {"status": "nao_se_aplica"}
        if not operado:
            docs.update({d: {"status": "nao_se_aplica"} for d in ("aih", "boletim_anestesico", "evolucao_alta",
                                                                  "tcle", "apac_risco")})
            docs.update({d: {"status": "ausente"} for d in ("pre_anestesica", "consulta_pos_1", "consulta_pos_2",
                                                            "descricao_cirurgica", "anatomopatologico")})
        docs.update({k: {"status": v} for k, v in muda.items()})
        servico.salvar_documentos(conn, at["id"], docs)
        extras = [dict(e) | {"tem_justificativa": 1} for e in servico.linhas(
            conn, "SELECT * FROM item_extra WHERE atendimento_id=?", (at["id"],))]
        servico.salvar_extras(conn, at["id"], extras)
        servico.salvar_atendimento(conn, at["id"], {
            "status": "conferido", "houve_complicacao": int(complicacao),
            "correcoes": '{"chave_sisreg": "9%04d"}' % at["id"] if not at["chave_sisreg"] else "{}"})
    servico.validar_competencia(conn, comp, C, HOJE)
    for at in servico.atendimentos(conn, comp):
        for ap in servico.apontamentos(conn, at["id"]):
            if ap["efeito"] != "bloqueio":
                servico.decidir(conn, at["id"], ap, DECISAO_PROPOSTA[ap["efeito"]], p=C)
    return servico.analise(conn, comp, C)


def test_imr_so_operados_com_glosa_total_e_complicacao_de_nao_operado(tmp_path):
    _, conn, comp = importar(tmp_path)
    linhas = _conferir_e_decidir(conn, comp, {
        "PACIENTE COMPLETO": ({"boletim_anestesico": "ausente", "consulta_pos_2": "ausente"}, False),
        "PACIENTE CONSULTAS E OCI": ({}, True),          # intubação falha, cirurgia suspensa
    })
    glosa_total = {l.at["nome"] for l in linhas if l.resultado.glosa_total}
    assert glosa_total == {"PACIENTE COMPLETO"}
    i1, i2, i3, i4 = servico.calcular_imr(conn, comp, C, linhas).indicadores
    assert i2.denominador == 2                                   # 2 operados; os 3 não operados fora
    assert (i3.numerador, i3.denominador) == (3, 4)              # glosa total continua na conta
    assert (i4.numerador, i4.denominador) == (1, 2)              # complicação do não operado no numerador
    assert "3 pacientes não operados fora da conta" in i3.memoria


def test_outros_contratos_continuam_tirando_a_glosa_total_do_imr():
    gine = carregar("058167-2026")
    assert not gine.imr_pacientes and not carregar("055148-2025").imr_pacientes


# ------------------------------------------------------------------ relatório
def test_apac_pela_oci_cobrada_como_extra(tmp_path):
    _, conn, comp = importar(tmp_path)
    _conferir_e_decidir(conn, comp, {"PACIENTE COMPLETO": ({"apac_risco": "ausente"}, False),
                                     "PACIENTE SEM OCI": ({"apac_risco": "ausente"}, False)})
    html = relatorio.gerar_html(relatorio.montar(conn, comp, C))
    trecho = html[html.index("APAC ausente"):][:300]
    assert "– P.C." in trecho and "P.S.O." not in trecho        # sem OCI cobrada, a APAC não é exigida


def test_pontos_para_esclarecimento(tmp_path):
    _, conn, out = importar(tmp_path)
    _, _, nov = importar(tmp_path, rotulo="057933/2026 - 11/2026", conn=conn)
    sem = relatorio.gerar_html(relatorio.montar(conn, out, C))
    assert "inconsistências que demandam esclarecimento" not in sem
    assert servico.pontos_da_competencia_anterior(conn, nov) is None
    texto = "5.1. Turbinectomia\nForam identificadas descrições iguais.\n\n5.2. Resultado do AP\nEnviar os laudos."
    servico.salvar_pontos_esclarecimento(conn, out, texto)
    com = relatorio.gerar_html(relatorio.montar(conn, out, C))
    assert "inconsistências que demandam esclarecimento" in com
    assert com.index("5.1. Turbinectomia") < com.index("Segue abaixo a análise individual dos pacientes")
    assert "<b>5.1. Turbinectomia</b>" in com and "<b>5.2. Resultado do AP</b>" in com
    assert ">Foram identificadas descrições iguais.</p>" in com
    assert servico.pontos_da_competencia_anterior(conn, nov) == ("10/2026", texto)
    assert servico.pontos_esclarecimento(conn, nov) == ""          # copiar não grava: o auditor revisa e salva


def test_pontos_so_no_otorrino():
    assert C.opcoes_relatorio.get("pontos_esclarecimento") is True
    assert not carregar("058167-2026").opcoes_relatorio.get("pontos_esclarecimento")
