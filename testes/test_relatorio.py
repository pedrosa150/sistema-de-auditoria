"""Relatório Analítico: modelo fixo preenchido com os dados da auditoria."""
import re

import pytest

from nucleo import relatorio, servico
from nucleo.imr import Indicador, ResultadoIMR
from testes.test_fluxo import HOJE, P, comp, conferir_tudo  # noqa: F401
from testes.test_importar import leitura  # noqa: F401


def imr_ok(aprovado=1000.0):
    return ResultadoIMR([Indicador(1, "a", "≤ 30", 100, 5, 20, "dias", True, 0.0, ""),
                         Indicador(2, "b", "≤ 3%", 0, 5, 0, "%", True, 0.0, ""),
                         Indicador(3, "c", "100%", 90, 100, 90, "%", False, 0.01, ""),
                         Indicador(4, "d", "≤ 10%", 0, 5, 0, "%", True, 0.0, "")], aprovado)


def dados(**kw):
    base = dict(competencia={"mes": 7, "ano": 2026, "rotulo": "07/2026", "processo_sei": "00060-1/2026"},
                contrato={"numero": "055041/2025", "hospital": "HOSPITAL HUEB LTDA", "especialidade": "UROLOGIA"},
                pacientes=[relatorio.Paciente(12, "A.B.C.", ["A Contratada encaminhou tudo."], [], 0.0),
                           relatorio.Paciente(3, "D.E.F.", ["A Contratada encaminhou a pré."],
                                              ["Não foi encaminhado X, gerando glosa (R$ 100,00)."], 100.0)],
                entendimentos=[("ent_apac", [("Pacientes com APAC ausente", ["nº 3 – D.E.F."]),
                                             ("Pacientes com APAC inconsistente", [])])],
                imr=imr_ok(), cobrado=1100.0, glosado=100.0)
    base.update(kw)
    return relatorio.Dados(**base)


def texto(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))


def test_modelo_tem_todos_os_blocos():
    b = relatorio.carregar_modelo()
    for nome in ["documento", "rascunho", "ent_lista", "ent_apac", "ent_tcle", "ent_chave", "ent_aih", "ent_aih_ausente",
                 "ent_aih_inconsistente", "ent_aih_repercussao_ausente", "ent_aih_repercussao_inconsistente",
                 "ent_aih_repercussao_ambos", "ent_prazos",
                 "ent_intercorrencia", "ent_citacao", "ent_rodape",
                 "ent_nenhum",
                 "paciente", "paciente_glosa", "imr_linha", "imr1_ok", "imr2_ok", "imr3_desconto", "imr4_ok"]:
        assert nome in b


def test_sem_marcacao_sobrando_e_campos_vazios_em_amarelo():
    h = relatorio.gerar_html(dados())
    assert "{{" not in h
    assert "[DOC. SEI do contrato]" in h and "background-color:#ffff00" in h
    assert "00060-1/2026" in h                       # processo sigiloso informado
    assert "Contrato Nº 055041/2025" in h


def test_paciente_com_numero_da_planilha_e_glosa_so_quando_tem():
    t = texto(relatorio.gerar_html(dados()))
    assert "Paciente nº 12: A.B.C." in t and "Paciente nº 3: D.E.F." in t
    paciente_12 = t[t.index("Paciente nº 12"):t.index("Paciente nº 3")]
    assert "Motivo de glosa" not in paciente_12
    assert t.count("Motivo de glosa") == 1 and "Valor total glosado: R$ 100,00" in t


def test_item4_so_com_quem_tem_e_remissao_no_paciente():
    t = texto(relatorio.gerar_html(dados()))
    assert "4.1 Ausência ou inconsistência da APAC" in t
    assert "Pacientes com APAC ausente: nº 3 – D.E.F." in t
    assert "APAC inconsistente" not in t            # lista vazia não aparece
    assert "TCLE" not in t and "chave SISREG" not in t
    assert "Ver item 4.1." in t
    t2 = texto(relatorio.gerar_html(dados(entendimentos=[])))
    assert "Não foram identificadas" in t2



ENT_ANTES_AIH = [("ent_apac", [("Pacientes com APAC ausente", ["nº 1 – X.Y."])]),
                 ("ent_tcle", [("Pacientes com TCLE ausente", ["nº 2 – Z.W."])]),
                 ("ent_chave", [("Pacientes", ["nº 5 – K.L."])])]
TXT_AUSENTE = "Foi identificada a ausência do Espelho da AIH"
TXT_INCONSISTENTE = "Foi identificada inconsistência do Espelho da AIH"


def _bloco_aih(t):
    """Do título do 4.4 até a linha da repercussão financeira (exclusive)."""
    ini = t.index("4.4 Ausência ou inconsistência da AIH")
    return t[ini:t.index("Repercussão financeira", ini)]


def test_item4_aih_os_dois_casos_com_motivo_e_remissao():
    """Bloco da AIH no item 4 com as duas listas (Pedro, 14/12/2026, texto aprovado pelo cliente): a ausente dá glosa
    total, com a cláusula da R23 do contrato; a inconsistente leva o motivo do auditor e fica sem repercussão
    financeira (Documento SEI nº 206112288); o item 5 remete ao 4.4 nos dois pacientes."""
    ent = ENT_ANTES_AIH + [relatorio.bloco_aih(["nº 12 – A.B.C."], ["nº 3 – D.E.F. (não contempla o anatomopatológico)"],
                                               P)]
    t = texto(relatorio.gerar_html(dados(entendimentos=ent)))
    bloco = _bloco_aih(t)
    assert "Pacientes com AIH ausente: nº 12 – A.B.C." in bloco
    assert "Pacientes com AIH inconsistente: nº 3 – D.E.F. (não contempla o anatomopatológico)" in bloco
    assert TXT_AUSENTE in bloco and TXT_INCONSISTENTE in bloco
    assert f"conforme {P.clausula('R23', '')} do contrato" in bloco
    assert "Documento SEI nº 206112288" in bloco and "permanece obrigatória" in bloco
    assert ("Repercussão financeira nesta competência: Sim, glosa total do valor cobrado dos pacientes com AIH ausente; "
            "não há repercussão financeira para os pacientes com AIH inconsistente.") in t
    assert t.count("Repercussão financeira nesta competência: Não.") == 2      # APAC e TCLE
    assert t.count("Ver item 4.4.") == 2                                     # A.B.C. e D.E.F.
    assert "{{" not in relatorio.gerar_html(dados(entendimentos=ent))


def test_item4_aih_so_ausente():
    ent = ENT_ANTES_AIH + [relatorio.bloco_aih(["nº 12 – A.B.C."], [], P)]
    t = texto(relatorio.gerar_html(dados(entendimentos=ent)))
    bloco = _bloco_aih(t)
    assert TXT_AUSENTE in bloco and TXT_INCONSISTENTE not in bloco and "206112288" not in bloco
    assert "AIH inconsistente:" not in bloco and "permanece obrigatória" in bloco
    assert ("Repercussão financeira nesta competência: Sim, glosa total do valor cobrado dos pacientes com AIH "
            "ausente.") in t
    assert t.count("Ver item 4.4.") == 1


def test_item4_aih_so_inconsistente():
    ent = ENT_ANTES_AIH + [relatorio.bloco_aih([], ["nº 3 – D.E.F. (não contempla o anatomopatológico)"], P)]
    t = texto(relatorio.gerar_html(dados(entendimentos=ent)))
    bloco = _bloco_aih(t)
    assert TXT_INCONSISTENTE in bloco and TXT_AUSENTE not in bloco and "AIH ausente:" not in bloco
    assert t.count("Repercussão financeira nesta competência: Não.") == 3      # APAC, TCLE e AIH
    assert "Sim, glosa total" not in t


def test_item4_aih_sem_clausula_cadastrada_fica_em_amarelo():
    import copy
    p2 = copy.copy(P)
    p2.regras = {**P.regras, "clausulas": {k: v for k, v in (P.regras.get("clausulas") or {}).items() if k != "R23"}}
    h = relatorio.gerar_html(dados(entendimentos=[relatorio.bloco_aih(["nº 12 – A.B.C."], [], p2)]))
    assert "[cláusula do contrato sobre a AIH]" in h


def test_ginecologia_cita_so_a_clausula_11_2_3():
    from nucleo.parametros import carregar
    pg = carregar("058167-2026")
    t = texto(relatorio.gerar_html(dados(entendimentos=[relatorio.bloco_aih(["nº 12 – A.B.C."], [], pg)])))
    assert "conforme cl. 11.2.3 do contrato," in t and "prática" not in t


CG = ("As consultas previstas são: pré-operatória, pré-anestésica, pós cirurgia **em até 10 dias após o ato cirúrgico** "
      "e pós-operatória após o resultado do histopatológico **em até 30 dias após o ato cirúrgico**.")
ENC = "Agendar a primeira consulta médica especializada, respeitando o prazo **máximo de 15 dias após o encaminhamento**."


def test_item4_prazos_assistenciais_como_no_sei():
    """Descumprimento dos prazos assistenciais (SEI 221940969, Lago Sul CG 09/2026; Pedro, 08/12/2026): uma lista por
    prazo, o trecho do contrato com o grifo, a NOTIFICADA e sem repercussão financeira; o item 5 remete aos dois itens."""
    ent = [("ent_apac", [("Pacientes com APAC ausente", ["nº 3 – D.E.F.", "nº 12 – A.B.C."])]),
           ("ent_prazos", [("Primeira consulta pós-operatória realizada fora do prazo contratual de 10 dias",
                            ["nº 3 – D.E.F.", "nº 12 – A.B.C."]),
                           ("Segunda consulta pós-operatória realizada fora do prazo contratual de 30 dias",
                            ["nº 3 – D.E.F."]),
                           ("Primeira consulta após autorização do SISREG realizada fora do prazo contratual de 15 dias",
                            [])],
            {"citacoes": [CG]})]
    h = relatorio.gerar_html(dados(entendimentos=ent))
    t = texto(h)
    assert "{{" not in h
    assert "4.2 Descumprimento dos prazos assistenciais:" in t
    assert ("Primeira consulta pós-operatória realizada fora do prazo contratual de 10 dias: nº 3 – D.E.F.; "
            "nº 12 – A.B.C.") in t
    assert "Segunda consulta pós-operatória realizada fora do prazo contratual de 30 dias: nº 3 – D.E.F." in t
    assert "autorização do SISREG realizada fora" not in t                    # lista vazia não aparece
    assert "O contrato estabelece (grifo nosso):" in t
    assert ('<p class="I15_Citacao">As consultas previstas são: pré-operatória, pré-anestésica, pós cirurgia '
            '<strong>em até 10 dias após o ato cirúrgico</strong>') in h
    assert "NOTIFICADA" in t and "#e74c3c" in h
    assert t.count("Repercussão financeira nesta competência: Não.") == 2      # APAC e prazos
    assert t.count("Ver itens 4.1 e 4.2.") == 2


def test_item4_prazos_sem_trecho_cadastrado_sai_em_amarelo():
    ent = [("ent_prazos", [("Consulta pós-operatória realizada fora do prazo contratual de 30 dias", ["nº 3 – D.E.F."])],
            {"citacoes": [""]})]
    h = relatorio.gerar_html(dados(entendimentos=ent))
    assert "[trecho do contrato sobre o prazo]" in h and "4.1 Descumprimento" in texto(h)
    assert "Ver item 4.1." in texto(h)


def _alertas_de_prazo(conn, cid):
    """{rótulo do paciente: [(regra, detalhe, apontamento)]} dos alertas R13 e R15, como o montar enxerga."""
    out = {}
    for at in servico.atendimentos(conn, cid):
        for r in servico.apontamentos(conn, at["id"]):
            a = servico._ap_de_linha(r)
            if a.efeito == "alerta" and a.regra in ("R13", "R15"):
                out.setdefault(at["id"], []).append((a.regra, a.detalhe, r))
    return out


def test_montar_prazos_so_pos_e_sisreg_nao_glosados(comp):  # noqa: F811
    conn, cid = comp
    conferir_tudo(conn, cid)
    from datetime import date, timedelta
    ats = servico.atendimentos(conn, cid)
    vas = next(a for a in ats if a["pacote_id"] == 3 and a["data_admissao"])     # vasectomia: pós até 15 dias
    servico.salvar_atendimento(conn, vas["id"], {"data_consulta_pos_1": str(
        date.fromisoformat(str(vas["data_admissao"])[:10]) + timedelta(days=40))})
    outro = next(a for a in ats if a["id"] != vas["id"] and a["data_consulta_pre"])
    servico.salvar_atendimento(conn, outro["id"], {"data_autorizacao": str(
        date.fromisoformat(str(outro["data_consulta_pre"])[:10]) - timedelta(days=30))})
    servico.validar_competencia(conn, cid, P, HOJE)
    alertas = _alertas_de_prazo(conn, cid)
    pos = {i for i, v in alertas.items() if any(r == "R13" for r, _, _ in v)}
    enc = {i for i, v in alertas.items() if any(r == "R15" and d == "enc" for r, d, _ in v)}
    so_outros = {i for i, v in alertas.items() if all(r == "R15" and d != "enc" for r, d, _ in v)}
    assert vas["id"] in pos and outro["id"] in enc and so_outros   # os três casos

    rot = {at["id"]: relatorio.rotulo_paciente(at["ordem"] if at["ordem"] is not None else at["id"],
                                               relatorio.iniciais(at["nome"]))
           for at in servico.atendimentos(conn, cid)}
    d = relatorio.montar(conn, cid, P)
    bloco = next(e for e in d.entendimentos if e[0] == "ent_prazos")
    listas = dict(bloco[1])
    lim_pos = P.pacotes[3].prazos_consulta_pos[0]["dias"]
    r_pos = f"Consulta pós-operatória realizada fora do prazo contratual de {lim_pos} dias"
    r_enc = "Primeira consulta após autorização do SISREG realizada fora do prazo contratual de 15 dias"
    assert list(listas) == [r_pos, r_enc]
    assert set(listas[r_pos]) == {rot[i] for i in pos}
    assert set(listas[r_enc]) == {rot[i] for i in enc}
    assert not {rot[i] for i in so_outros - pos - enc} & set(listas[r_pos] + listas[r_enc])   # cirurgia/exames: não
    assert bloco[2]["citacoes"] == [P.pacotes[3].prazos_consulta_pos[0]["citacao_prazo"],
                                    P.prazos["citacao_encaminhamento"]]

    # alerta glosado pelo auditor sai do 4.x (já aparece como glosa)
    alvo = sorted(enc)[0]
    ap = next(r for rg, dt, r in alertas[alvo] if rg == "R15" and dt == "enc")
    servico.decidir(conn, alvo, ap, "glosar", 0.0, justificativa="teste", p=P)
    listas2 = dict(next(e for e in relatorio.montar(conn, cid, P).entendimentos if e[0] == "ent_prazos")[1])
    assert rot[alvo] not in listas2.get(r_enc, [])


def test_montar_lista_aih_ausente_e_inconsistente(comp):  # noqa: F811
    conn, cid = comp
    conferir_tudo(conn, cid)
    ats = servico.atendimentos(conn, cid)[:2]
    servico.salvar_documentos(conn, ats[0]["id"], {"aih": {"status": "ausente"}})
    servico.salvar_documentos(conn, ats[1]["id"], {"aih": {"status": "irregular",
                                                           "motivo_irregularidade": "não contempla o espermograma"}})
    servico.validar_competencia(conn, cid, P, HOJE)
    d = relatorio.montar(conn, cid, P)
    aih = {e[0]: e[1] for e in d.entendimentos}["ent_aih"]     # as duas listas (Pedro, 14/12/2026)
    assert [r for r, _ in aih] == ["Pacientes com AIH ausente", "Pacientes com AIH inconsistente"]
    assert len(aih[0][1]) == 1 and len(aih[1][1]) == 1 and aih[1][1][0].endswith("(não contempla o espermograma)")
    t = servico.totais(servico.analise(conn, cid, P))
    efeito = {at["id"]: [a["efeito"] for a in servico.apontamentos(conn, at["id"]) if a["regra"] == "R23"]
              for at in ats}
    assert efeito == {ats[0]["id"]: ["glosa_total"], ats[1]["id"]: ["observacao"]}   # ausente glosa, irregular não
    assert t.n == 83


CL_24H = ("11.1.25. Comunicar ao Fiscal do contrato, no prazo de 24 (vinte e quatro) horas, qualquer ocorrência anormal "
          "ou acidente que se verifique no local dos serviços.")
CL_EVENTOS = ("11.2.20. Notificar eventos adversos e complicações graves, seguindo os protocolos de segurança do "
              "paciente e de notificação obrigatória da SES/DF.")


def test_item4_intercorrencia_como_no_exemplo():
    """Ausência de comunicação de intercorrência grave (modelo do Pedro, 4.6 da CG; 08/12/2026): paciente marcado, as
    duas cláusulas citadas, a NOTIFICADA e a repercussão "Não, exclusivamente…"; o item 5 remete aos dois itens."""
    p_cg = type("P", (), {"contrato": {"citacao_intercorrencia": [CL_24H, CL_EVENTOS]}})()
    ent = [("ent_apac", [("Pacientes com APAC ausente", ["nº 3 – D.E.F."])]),
           relatorio.bloco_intercorrencia(["nº 3 – D.E.F."], p_cg)]
    h = relatorio.gerar_html(dados(entendimentos=ent))
    t = texto(h)
    assert "{{" not in h and "background-color:#ffff00;\">[cláusulas" not in h
    assert "4.2 Ausência de comunicação de intercorrência grave à fiscalização" in t
    assert "Paciente: nº 3 – D.E.F." in t
    assert "identificou a ocorrência de intercorrência(s) grave(s)" in t
    assert "Ressaltam-se as cláusulas contratuais que estabelecem essa obrigatoriedade:" in t
    assert f'<p class="I15_Citacao">{CL_24H}</p>' in h and f'<p class="I15_Citacao">{CL_EVENTOS}</p>' in h
    assert ("fica a Contratada NOTIFICADA a apresentar comprovação da comunicação da(s) intercorrência(s) à "
            "fiscalização") in t
    assert "será registrada como inconformidade contratual" in t
    assert ("Repercussão financeira nesta competência: Não, exclusivamente em razão da ausência de comunicação à "
            "fiscalização") in t
    assert t.count("Ver itens 4.1 e 4.2.") == 1


def test_item4_intercorrencia_singular_na_ginecologia_e_amarelo_sem_clausula():
    from nucleo.parametros import carregar
    gine = relatorio.bloco_intercorrencia(["nº 1 – A.B.", "nº 2 – C.D."], carregar("058167-2026"))
    assert gine[1][0][0] == "Pacientes" and len(gine[2]["citacoes"]) == 1
    assert gine[2]["citacoes"][0].startswith("11.2.26. Notificar eventos adversos")
    t = texto(relatorio.gerar_html(dados(entendimentos=[gine])))
    assert "Ressalta-se a cláusula contratual que estabelece essa obrigatoriedade:" in t
    sem = relatorio.bloco_intercorrencia(["nº 1 – A.B."], type("P", (), {"contrato": {}})())
    h = relatorio.gerar_html(dados(entendimentos=[sem]))
    assert "[cláusulas do contrato sobre comunicar intercorrências]" in h and "{{" not in h


def test_montar_intercorrencia_marcada_pelo_auditor(comp):  # noqa: F811
    """O auditor marca e escreve o que houve: o paciente entra no 4.x, a observação ganha a linha e o item 5 remete."""
    import json

    from nucleo.observacao import CHAVE_INTERCORRENCIA
    conn, cid = comp
    conferir_tudo(conn, cid)
    servico.validar_competencia(conn, cid, P, HOJE)
    assert "ent_intercorrencia" not in {e[0] for e in relatorio.montar(conn, cid, P).entendimentos}   # ninguém marcado

    at = servico.atendimentos(conn, cid)[4]
    servico.salvar_atendimento(conn, at["id"], {"correcoes": json.dumps(
        {CHAVE_INTERCORRENCIA: "Hemorragia no pós-operatório imediato, com reabordagem cirúrgica."})})
    servico.validar_competencia(conn, cid, P, HOJE)
    rot = relatorio.rotulo_paciente(at["ordem"] if at["ordem"] is not None else at["id"], relatorio.iniciais(at["nome"]))
    d = relatorio.montar(conn, cid, P)
    bloco = next(e for e in d.entendimentos if e[0] == "ent_intercorrencia")
    assert bloco[1] == [("Paciente", [rot])]
    assert bloco[2]["citacoes"] == P.contrato["citacao_intercorrencia"]
    assert [e[0] for e in d.entendimentos][-1] == "ent_intercorrencia"            # depois dos prazos
    linha = ("Intercorrência grave não comunicada à fiscalização: Hemorragia no pós-operatório imediato, com "
             "reabordagem cirúrgica.")
    marcado = next(a for a in servico.atendimentos(conn, cid) if a["id"] == at["id"])
    assert linha in marcado["observacao_rascunho"].splitlines()
    numero = f"4.{len(d.entendimentos)}"
    t = texto(relatorio.gerar_html(d))
    assert linha in t and (f"Ver item {numero}." in t or f"e {numero}." in t)
    # só ele tem a linha; desmarcado, some
    outros = [a for a in servico.atendimentos(conn, cid) if a["id"] != at["id"]]
    assert not any("Intercorrência grave" in (a["observacao_rascunho"] or "") for a in outros)
    servico.salvar_atendimento(conn, at["id"], {"correcoes": "{}"})
    servico.validar_competencia(conn, cid, P, HOJE)
    assert "ent_intercorrencia" not in {e[0] for e in relatorio.montar(conn, cid, P).entendimentos}


def test_imr_e_consolidacao():
    t = texto(relatorio.gerar_html(dados()))
    assert "parcialmente conforme" in t and "1,00%" in t
    assert "Desconto total decorrente do IMR: 1,00% – R$ 10,00" in t
    assert "nota fiscal no valor de R$ 990,00 (novecentos e noventa reais)" in t
    assert "julho/2026" in t and "COMPETÊNCIA 07/2026 - Conta Regular" in t


def test_rascunho_marcado():
    assert "RASCUNHO" in relatorio.gerar_html(dados(rascunho=True))
    assert "RASCUNHO" not in relatorio.gerar_html(dados())


@pytest.mark.parametrize("v,esperado", [
    (1, "um real"), (100, "cem reais"), (101, "cento e um reais"), (1001, "mil e um reais"),
    (1100, "mil e cem reais"), (0.5, "cinquenta centavos"), (1008.31, "mil e oito reais e trinta e um centavos"),
    (231261, "duzentos e trinta e um mil duzentos e sessenta e um reais"), (2000000, "dois milhões de reais"),
])
def test_por_extenso(v, esperado):
    assert relatorio.por_extenso(v) == esperado


def test_separar_observacao():
    obs = "- A Contratada encaminhou a pré.\nNão foi encaminhada a pós, gerando glosa (R$ 100,00)."
    assert relatorio.separar_observacao(obs, 100.0, []) == (["A Contratada encaminhou a pré."],
                                                          ["Não foi encaminhada a pós, gerando glosa (R$ 100,00)."])
    assert relatorio.separar_observacao(obs, 0.0, []) == (["A Contratada encaminhou a pré."], [])
    assert relatorio.separar_observacao("- ok.", 50.0, [("Item sem comprovação", 50.0)])[1] == \
        ["Item sem comprovação (R$ 50,00)."]


def test_relatorio_da_competencia_bate_com_o_fechamento(comp):  # noqa: F811
    conn, cid = comp
    conferir_tudo(conn, cid, faltando="espermograma")
    servico.validar_competencia(conn, cid, P, HOJE)
    for a in servico.atendimentos(conn, cid):
        for ap in servico.apontamentos(conn, a["id"]):
            if ap["efeito"] != "bloqueio":
                dec = {"glosa_total": "glosar", "glosa_item": "glosar"}.get(ap["efeito"], "aceitar")
                servico.decidir(conn, a["id"], ap, dec, p=P)
    servico.salvar_dados_relatorio_contrato(conn, {"sei_contrato": "123", "vigencia": "15/08/2025 a 15/08/2027"})
    servico.salvar_dados_relatorio_competencia(conn, cid, {"memorando_numero": "77/2026"})
    d = relatorio.montar(conn, cid, P)
    t = servico.totais(servico.analise(conn, cid, P))
    assert len(d.pacientes) == t.n == 83
    assert round(sum(p.glosa for p in d.pacientes), 2) == pytest.approx(t.glosado)
    numeros = [p.numero for p in d.pacientes]
    assert numeros == sorted(numeros)               # ordem da planilha
    h = relatorio.gerar_html(d)
    assert "{{" not in h and "77/2026" in h and "15/08/2025 a 15/08/2027" in h
    assert d.contrato["edital_numero"] == "07/2025"   # tirado do cadastro do contrato
