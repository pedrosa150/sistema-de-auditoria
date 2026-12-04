"""Cenários confirmados no plano de correção (seção "Cenários confirmados").

Banco em memória, importação via importar.gravar, competência 08/2026,
documentos marcados com servico.salvar_documentos e validação com hoje=06/11/2026.
"""
from datetime import date

import pytest

from nucleo import banco, saida_gacac, servico
from nucleo.importar import Cabecalho, gravar
from nucleo.parametros import carregar
from nucleo.regras import DECISAO_PROPOSTA

P = carregar()
HOJE = date(2026, 11, 6)
REF = date(2026, 8, 1)
VASECTOMIA, PROSTATA, URETER = "04.09.04.024-0", "04.09.03.004-0", "04.09.01.059-6"
OCI, CONSULTA = "09.02.01.001-8", "03.01.01.007-2"


def linha(nome, sigtap, valor, chave, aih, internacao_dias=0):
    return {"nome": nome, "sigtap": sigtap, "chave_sisreg": chave, "aih": aih,
            "data_consulta_pre": date(2026, 8, 1), "data_admissao": date(2026, 8, 10),
            "data_alta": date(2026, 8, 10 + internacao_dias), "data_consulta_pos_1": None,
            "procedimento": "", "valor": valor, "observacao": ""}


def competencia(*linhas_):
    conn = banco.conectar(":memory:")
    banco.sincronizar_parametros(conn, P)
    cid = gravar(conn, Cabecalho("055041/2025", "08/2026", 8, 2026, "HUEB"), list(linhas_), P, "t.xlsx", None)
    return conn, cid


def atendimento(conn, cid, nome):
    return next(a for a in servico.atendimentos(conn, cid) if a["nome"] == nome)


def conferir(conn, at, ausentes=()):
    docs = {d.id: {"status": "nao_se_aplica" if d.padrao else ("ausente" if d.id in ausentes else "presente")}
            for d in P.documentos_do_pacote(at["pacote_id"])}
    if docs["descricao_cirurgica"]["status"] == "presente":   # recebida sem data é bloqueio (v3, 1.4)
        docs["descricao_cirurgica"]["data_documento"] = at["data_admissao"]
    servico.salvar_documentos(conn, at["id"], docs)
    servico.salvar_atendimento(conn, at["id"], {"status": "conferido"})


def cobrar_pacote_mais(conn, at, extras_itens: dict[str, int]):
    pac = P.pacotes[at["pacote_id"]]
    cob = {i.sigtap: i.qtd_prevista for i in pac.itens}
    for s, q in extras_itens.items():
        cob[s] = cob.get(s, 0) + q
    valores = {i.sigtap: i.valor(REF) for i in pac.itens}
    valores[OCI] = 130.0
    servico.salvar_cobrados(conn, at["id"], cob, valores)


def decidir_tudo_pelo_proposto(conn, at_id):
    for ap in servico.apontamentos(conn, at_id):
        if ap["efeito"] != "bloqueio":
            servico.decidir(conn, at_id, ap, DECISAO_PROPOSTA[ap["efeito"]], p=P)


def glosas(conn, at_id):
    return sorted((a["regra"], a["detalhe"] if "detalhe" in a else a["chave"].split("|")[2], a["valor_em_risco"])
                  for a in servico.apontamentos(conn, at_id) if a["efeito"] in ("glosa_item", "glosa_total"))


# ------------------------------------------------------------------ cenário 1 (C3)
def test_c3_oci_na_vasectomia_nao_glosa_em_dobro():
    conn, cid = competencia(linha("VAS", VASECTOMIA, 1343.11, "1", "11"))
    at = atendimento(conn, cid, "VAS")
    cobrar_pacote_mais(conn, at, {OCI: 1})
    conferir(conn, at)
    servico.validar_atendimento(conn, at["id"], P, hoje=HOJE)
    g = [(r, v) for r, _, v in glosas(conn, at["id"])]
    assert g == [("R09", pytest.approx(130.0))]


# ------------------------------------------------------------------ cenário 2 (C2)
def test_c2_decisao_do_extra_nao_vira_orfa_ao_salvar_de_novo():
    conn, cid = competencia(linha("VAS", VASECTOMIA, 1213.11, "1", "11"))
    at = atendimento(conn, cid, "VAS")
    conferir(conn, at)
    extra = {"tipo": "usg", "valor_cobrado": 50, "tem_justificativa": 0}
    servico.salvar_extras(conn, at["id"], [extra])
    servico.validar_atendimento(conn, at["id"], P, hoje=HOJE)
    ap = next(a for a in servico.apontamentos(conn, at["id"]) if a["regra"] == "R18")
    servico.decidir(conn, at["id"], ap, "glosar", p=P)
    # a tela devolve o mesmo extra (agora com o id do banco) ao salvar de novo
    salvo = banco.linhas(conn, "SELECT * FROM item_extra WHERE atendimento_id=?", (at["id"],))
    servico.salvar_extras(conn, at["id"], salvo)
    servico.validar_atendimento(conn, at["id"], P, hoje=HOJE)
    d = next(d for d in servico.decisoes(conn, at["id"]).values() if d["regra"] == "R18")
    assert d["orfa"] == 0


# ------------------------------------------------------------------ cenário 3 (C1)
def test_c1_decisao_fica_desatualizada_quando_o_valor_muda():
    conn, cid = competencia(linha("PRO", PROSTATA, 7570.78, "2", "22", internacao_dias=2))
    at = atendimento(conn, cid, "PRO")
    conferir(conn, at, ausentes=("consulta_pos_2",))
    servico.validar_atendimento(conn, at["id"], P, hoje=HOJE)
    ap = next(a for a in servico.apontamentos(conn, at["id"]) if a["regra"] == "R05")
    assert (ap["valor_em_risco"], ap["qtd"]) == (pytest.approx(100.0), 1)
    servico.decidir(conn, at["id"], ap, "glosar", p=P)

    conferir(conn, at, ausentes=("consulta_pos_2", "consulta_pos_1"))
    servico.validar_atendimento(conn, at["id"], P, hoje=HOJE)
    ap = next(a for a in servico.apontamentos(conn, at["id"]) if a["regra"] == "R05")
    assert (ap["valor_em_risco"], ap["qtd"]) == (pytest.approx(200.0), 2)
    d = servico.decisoes(conn, at["id"])[ap["chave"]]
    assert d["desatualizada"] == 1
    assert servico.analise(conn, cid, P)[0].pendentes >= 1


# ------------------------------------------------------------------ cenário 4 (A1)
def test_a1_saida1_e_gacac_aprovam_o_mesmo_valor():
    conn, cid = competencia(linha("PRO", PROSTATA, 7570.78, "2", "22", internacao_dias=2),
                            linha("VAS", VASECTOMIA, 1343.11, "1", "11"))
    pro, vas = atendimento(conn, cid, "PRO"), atendimento(conn, cid, "VAS")
    conferir(conn, pro, ausentes=("sisreg",))   # glosa total (a AIH deixou de ser, 04/12/2026)
    servico.salvar_extras(conn, pro["id"], [{"tipo": "uti", "valor_cobrado": 900, "tem_justificativa": 1}])
    cobrar_pacote_mais(conn, vas, {OCI: 1})
    conferir(conn, vas)
    servico.validar_competencia(conn, cid, P, hoje=HOJE)
    for a in (pro, vas):
        decidir_tudo_pelo_proposto(conn, a["id"])
    linhas_ = servico.analise(conn, cid, P)
    t = servico.totais(linhas_)
    gacac = saida_gacac.total_aprovado(saida_gacac.montar(linhas_, P, REF))
    assert t.aprovado == pytest.approx(1213.11)
    assert gacac == pytest.approx(t.aprovado)


def test_c2_extras_removido_e_novo():
    conn, cid = competencia(linha("VAS", VASECTOMIA, 1213.11, "1", "11"))
    at = atendimento(conn, cid, "VAS")
    servico.salvar_extras(conn, at["id"], [{"tipo": "usg", "valor_cobrado": 50}, {"tipo": "tc", "valor_cobrado": 80}])
    a, b = banco.linhas(conn, "SELECT * FROM item_extra WHERE atendimento_id=? ORDER BY id", (at["id"],))
    servico.salvar_extras(conn, at["id"], [{**b, "valor_cobrado": 90}, {"tipo": "uti", "valor_cobrado": 900}])
    depois = banco.linhas(conn, "SELECT * FROM item_extra WHERE atendimento_id=? ORDER BY id", (at["id"],))
    assert [d["id"] for d in depois][0] == b["id"] and depois[0]["valor_cobrado"] == 90
    assert a["id"] not in [d["id"] for d in depois] and depois[1]["tipo"] == "uti"


def test_a1_gacac_bate_com_valor_editado_alerta_glosado_e_extra_glosado():
    conn, cid = competencia(linha("PRO", PROSTATA, 7570.78, "2", "22", internacao_dias=1),   # internação curta
                            linha("URE", URETER, 8459.84, "3", "33", internacao_dias=2))
    pro, ure = atendimento(conn, cid, "PRO"), atendimento(conn, cid, "URE")
    conferir(conn, pro, ausentes=("anatomopatologico",))
    conferir(conn, ure, ausentes=("retirada_duplo_j",))
    servico.salvar_extras(conn, ure["id"], [{"tipo": "uti", "valor_cobrado": 900, "tem_justificativa": 1},
                                            {"tipo": "tc", "sigtap": "02.06.03.001-0", "valor_cobrado": 138.63}])
    servico.validar_competencia(conn, cid, P, hoje=HOJE)
    aps = {a["regra"]: a for a in servico.apontamentos(conn, pro["id"])}
    servico.decidir(conn, pro["id"], aps["R05"], "glosar", valor_final=20.0, p=P)           # valor editado à mão
    servico.decidir(conn, pro["id"], aps["R16"], "glosar", valor_final=300.0,               # alerta glosado
                    justificativa="sem justificativa no prontuário", p=P)
    for ap in servico.apontamentos(conn, ure["id"]):
        if ap["regra"] == "R18":                                                            # extra sem justificativa
            servico.decidir(conn, ure["id"], ap, "glosar", p=P)
        elif ap["efeito"] != "bloqueio":
            servico.decidir(conn, ure["id"], ap, DECISAO_PROPOSTA[ap["efeito"]], p=P)
    linhas_ = servico.analise(conn, cid, P)
    t = servico.totais(linhas_)
    blocos = saida_gacac.montar(linhas_, P, REF)
    assert t.glosado == pytest.approx(20.0 + 300.0 + 29.84 + 138.63)
    assert saida_gacac.total_aprovado(blocos) == pytest.approx(t.aprovado)
    assert sum(b.total("valor_glosado") for b in blocos) == pytest.approx(t.glosado)



def test_sobrestar_saiu_do_sistema():
    """Dúvida 23 (Pedro, 11/11/2026): só glosar ou aceitar."""
    conn, cid = competencia(linha("PRO", PROSTATA, 7570.78, "2", "22", internacao_dias=2))
    pro = atendimento(conn, cid, "PRO")
    conferir(conn, pro, ausentes=("anatomopatologico",))
    servico.validar_competencia(conn, cid, P, hoje=HOJE)
    ap = next(a for a in servico.apontamentos(conn, pro["id"]) if a["regra"] == "R05")
    with pytest.raises(ValueError, match="Decisão inválida"):
        servico.decidir(conn, pro["id"], ap, "sobrestar", justificativa="aguardando laudo", p=P)
    assert not hasattr(servico.totais(servico.analise(conn, cid, P)), "sobrestado")


# ---- A6: glosa proposta da tela do paciente usa os apontamentos (plano 3.4)
def test_a6_glosa_proposta_inclui_glosa_total_e_excesso():
    conn, cid = competencia(linha("VAS", VASECTOMIA, 1343.11, "1", "11"), linha("VA2", VASECTOMIA, 1213.11, "2", "22"))
    vas, va2 = atendimento(conn, cid, "VAS"), atendimento(conn, cid, "VA2")
    conferir(conn, vas)                                    # cobrado acima do pacote, sem item que explique
    conferir(conn, va2, ausentes=("doc_foto",))            # glosa total
    servico.validar_competencia(conn, cid, P, hoje=HOJE)
    assert servico.resultado_proposto(conn, vas["id"], P).glosa == pytest.approx(130.0)
    r = servico.resultado_proposto(conn, va2["id"], P)
    assert r.glosa_total and r.aprovado == 0


# ---- M5: corrigir a chave de um paciente atualiza o alerta de duplicidade do outro (plano 4.4)
def test_m5_duplicidade_revalida_os_dois_lados():
    conn, cid = competencia(linha("AAA", VASECTOMIA, 1213.11, "777", "11"), linha("BBB", VASECTOMIA, 1213.11, "888", "22"))
    a, b = atendimento(conn, cid, "AAA"), atendimento(conn, cid, "BBB")
    conferir(conn, a); conferir(conn, b)
    servico.validar_competencia(conn, cid, P, hoje=HOJE)
    tem_r04 = lambda x: any(ap["regra"] == "R04" for ap in servico.apontamentos(conn, x["id"]))
    assert not tem_r04(a) and not tem_r04(b)
    antes = {"888", "22"}
    servico.salvar_atendimento(conn, b["id"], {"correcoes": '{"chave_sisreg": "777"}'})   # B passa a ter a chave de A
    servico.validar_atendimento(conn, b["id"], P, hoje=HOJE)
    servico.revalidar_duplicados(conn, b["id"], antes, P, hoje=HOJE)
    assert tem_r04(a) and tem_r04(b)
    servico.salvar_atendimento(conn, b["id"], {"correcoes": "{}"})                         # desfaz
    servico.validar_atendimento(conn, b["id"], P, hoje=HOJE)
    servico.revalidar_duplicados(conn, b["id"], {"777", "22"}, P, hoje=HOJE)
    assert not tem_r04(a) and not tem_r04(b)


# ---- M2: valor da decisão limitado (plano 4.2)
def test_m2_valor_da_decisao_limitado():
    conn, cid = competencia(linha("PRO", PROSTATA, 7570.78, "2", "22", internacao_dias=1),
                            linha("VAS", VASECTOMIA, 1213.11, "1", "11"))
    pro, vas = atendimento(conn, cid, "PRO"), atendimento(conn, cid, "VAS")
    conferir(conn, pro, ausentes=("anatomopatologico",))
    conferir(conn, vas, ausentes=("sisreg",))   # glosa total (a AIH deixou de ser, 04/12/2026)
    servico.validar_competencia(conn, cid, P, hoje=HOJE)
    aps = {a["regra"]: a for a in servico.apontamentos(conn, pro["id"])}
    with pytest.raises(ValueError):
        servico.decidir(conn, pro["id"], aps["R05"], "glosar", valor_final=500.0)          # em risco: 40,78
    servico.decidir(conn, pro["id"], aps["R05"], "glosar", valor_final=20.0)              # menor: pode
    with pytest.raises(ValueError):
        servico.decidir(conn, pro["id"], aps["R16"], "glosar", valor_final=9000.0, justificativa="x")  # > total
    servico.decidir(conn, pro["id"], aps["R16"], "glosar", valor_final=300.0, justificativa="x")
    total = next(a for a in servico.apontamentos(conn, vas["id"]) if a["regra"] == "R01")
    servico.decidir(conn, vas["id"], total, "glosar", valor_final=10.0)                   # glosa total: trava
    assert servico.decisoes(conn, vas["id"])[total["chave"]]["valor_final"] == pytest.approx(1213.11)


# ---- M8: competência sem nenhum apontamento também fica validada (plano 4.7)
def test_m8_competencia_limpa_fica_validada():
    conn, cid = competencia(linha("VAS", VASECTOMIA, 1213.11, "1", "11"))
    conferir(conn, atendimento(conn, cid, "VAS"))
    assert not servico.totais(servico.analise(conn, cid, P), conn, cid).validada
    servico.validar_competencia(conn, cid, P, hoje=HOJE)
    assert servico.apontamentos(conn, atendimento(conn, cid, "VAS")["id"]) == []
    assert servico.totais(servico.analise(conn, cid, P), conn, cid).validada
    assert servico.competencia(conn, cid)["validada_em"]
