"""Revisão v6 (26/11/2026): correções da Fase N e da Fase 1 com as decisões do Pedro.

Banco em memória, importação via importar.gravar (como em test_regressao.py).
"""
from datetime import date

import pytest

from nucleo import banco, saida_gacac, servico
from nucleo.calculo import glosa_total_decidida
from nucleo.importar import Cabecalho, gravar
from nucleo.parametros import carregar
from nucleo.regras import DECISAO_PROPOSTA

P = carregar()
HOJE = date(2026, 11, 6)
REF = date(2026, 8, 1)
PROSTATA = "04.09.03.004-0"


def linha(nome, sigtap, valor, chave, aih, internacao_dias=0, **campos):
    return {"nome": nome, "sigtap": sigtap, "chave_sisreg": chave, "aih": aih,
            "data_consulta_pre": date(2026, 8, 1), "data_admissao": date(2026, 8, 10),
            "data_alta": date(2026, 8, 10 + internacao_dias), "data_consulta_pos_1": None,
            "procedimento": "", "valor": valor, "observacao": ""} | campos


def competencia(*linhas_):
    conn = banco.conectar(":memory:")
    banco.sincronizar_parametros(conn, P)
    cid = gravar(conn, Cabecalho("055041/2025", "08/2026", 8, 2026, "HUEB"), list(linhas_), P, "t.xlsx", None)
    return conn, cid


def atendimento(conn, cid, nome):
    return next(a for a in servico.atendimentos(conn, cid) if a["nome"] == nome)


def conferir(conn, at, ausentes=(), datas=None):
    docs = {d.id: {"status": "nao_se_aplica" if d.padrao else ("ausente" if d.id in ausentes else "presente")}
            for d in P.documentos_do_pacote(at["pacote_id"])}
    if docs["descricao_cirurgica"]["status"] == "presente":   # recebida sem data é bloqueio (v3, 1.4)
        docs["descricao_cirurgica"]["data_documento"] = at["data_admissao"]
    for doc, data in (datas or {}).items():
        docs[doc]["data_documento"] = data
    servico.salvar_documentos(conn, at["id"], docs)
    servico.salvar_atendimento(conn, at["id"], {"status": "conferido"})


# ------------------------------------------------------------------ N.2: "Glosar o total" a partir de um alerta
def _pro_com_alerta_glosado(valor_do_alerta):
    """Prostatectomia com internação curta (R16, alerta sem item) e anatomopatológico ausente (R05, item)."""
    conn, cid = competencia(linha("PRO", PROSTATA, 7570.78, "2", "22", internacao_dias=1))
    pro = atendimento(conn, cid, "PRO")
    conferir(conn, pro, ausentes=("anatomopatologico",))
    servico.validar_competencia(conn, cid, P, hoje=HOJE)
    total = servico.total_cobrado_atendimento(conn, pro["id"])
    for ap in servico.apontamentos(conn, pro["id"]):
        if ap["regra"] == "R16":
            servico.decidir(conn, pro["id"], ap, "glosar", valor_final=valor_do_alerta(total),
                            justificativa="decisão do auditor", p=P)
        elif ap["efeito"] != "bloqueio":
            servico.decidir(conn, pro["id"], ap, DECISAO_PROPOSTA[ap["efeito"]], p=P)
    return conn, cid, pro, total


def test_n2_alerta_glosado_no_total_vira_glosa_total_na_gacac():
    conn, cid, pro, total = _pro_com_alerta_glosado(lambda total: total)
    linhas = servico.analise(conn, cid, P)
    r = linhas[0].resultado
    assert r.glosa_total and r.glosa == pytest.approx(total) and r.aprovado == 0
    blocos = saida_gacac.montar(linhas, P, REF)
    assert sum(b.total("valor_glosado") for b in blocos) == pytest.approx(total)
    assert saida_gacac.total_aprovado(blocos) == pytest.approx(0)
    for b in blocos:   # cada item glosado inteiro; nada na linha "Glosas sem item específico"
        for lg in b.linhas:
            assert lg.valor_glosado == pytest.approx(lg.valor_apresentado), lg


def test_n2_observacao_usa_a_frase_de_glosa_total_e_nao_lista_itens():
    conn, cid, pro, total = _pro_com_alerta_glosado(lambda total: total)
    texto = servico.atualizar_rascunho(conn, pro["id"], P)
    assert "glosa total do valor cobrado (R$ 7.570,78)" in texto
    assert texto.splitlines()[0].startswith("Internação de 1 dia(s)")
    assert "anatomopatológico" not in texto and "gerando glosa" not in texto   # o item já está dentro do total


def test_n2_alerta_glosado_em_parte_continua_glosa_parcial():
    conn, cid, pro, total = _pro_com_alerta_glosado(lambda total: 300.0)
    r = servico.analise(conn, cid, P)[0].resultado
    assert not r.glosa_total and r.glosa < total


def test_n2_criterio_da_glosa_total_decidida():
    assert glosa_total_decidida({"decisao": "glosar", "regra": "R24", "valor_final": 1}, 100)
    assert glosa_total_decidida({"decisao": "glosar", "regra": "R29", "item_sigtap": None, "valor_final": 100}, 100)
    assert not glosa_total_decidida({"decisao": "glosar", "regra": "R29", "item_sigtap": None, "valor_final": 99}, 100)
    assert not glosa_total_decidida({"decisao": "aceitar", "regra": "R29", "valor_final": 100}, 100)
    # item glosado no valor total (impossível na prática) não vira glosa total
    assert not glosa_total_decidida({"decisao": "glosar", "regra": "R05", "item_sigtap": "x", "valor_final": 100}, 100)


# ------------------------------------------------------------------ N.3: duas datas na consulta pós
def test_n3_virada_do_ano_nas_duas_datas():
    from nucleo.importar import datas_da_consulta_pos
    assert datas_da_consulta_pos("31/12;05/01", 2026) == (date(2026, 12, 31), date(2027, 1, 5))
    assert datas_da_consulta_pos("31/12;05/01/2027", 2026) == (date(2026, 12, 31), date(2027, 1, 5))
    assert datas_da_consulta_pos("24/08;14/09/2026", 2026) == (date(2026, 8, 24), date(2026, 9, 14))


def test_n3_segunda_data_vai_para_o_checklist_sem_marcar_recebida():
    s = carregar("055363-2025")
    conn = banco.conectar(":memory:", "055363-2025")
    banco.sincronizar_parametros(conn, s)
    l = {"nome": "PACIENTE", "sigtap": "04.02.01.004-3", "chave_sisreg": "1", "aih": "2",
         "data_consulta_pre": date(2026, 8, 3), "data_admissao": date(2026, 8, 15), "data_alta": date(2026, 8, 16),
         "data_consulta_pos_1": date(2026, 8, 24), "data_consulta_pos_2_planilha": date(2026, 9, 14),
         "procedimento": "TIREOIDECTOMIA TOTAL", "valor": 7370.78, "observacao": ""}
    cid = gravar(conn, Cabecalho("055363/2025", "08/2026", 8, 2026, "São Mateus"), [l], s, "t.xlsx", None)
    at = servico.atendimentos(conn, cid)[0]
    v = conn.execute("SELECT status, data_documento FROM verificacao_documento WHERE atendimento_id=? AND "
                     "documento_id='consulta_pos_2'", (at["id"],)).fetchone()
    assert (v["status"], v["data_documento"]) == (None, "2026-09-14")


# ------------------------------------------------------------------ 1.1 e 1.4: data da cirurgia única
def _caso_hueb(sigtap="04.09.04.024-0", docs_datas=None, **campos):
    from nucleo.calculo import montar_caso
    pac = P.pacote_por_sigtap(sigtap)
    docs = {d.id: {"status": "presente"} for d in P.documentos_do_pacote(pac.id)}
    for doc, data in (docs_datas or {}).items():
        docs[doc]["data_documento"] = data
    at = {"id": 1, "nome": "PACIENTE FICTICIO", "chave_sisreg": "1", "aih_planilha": "2",
          "valor_cobrado": pac.valor_total, "data_autorizacao": "2026-07-01", "data_consulta_pre": "2026-07-02",
          "data_admissao": None, "data_alta": None, "data_consulta_pos_1": "2026-07-30", "status": "conferido",
          "correcoes": {}} | campos
    return montar_caso(at, pac, docs, {i.sigtap: i.qtd_prevista for i in pac.itens}, [], date(2026, 7, 1))


def _alertas_e_observacao(c):
    from nucleo import observacao
    from nucleo.regras import Contexto, aplicar_regras
    aps = aplicar_regras(c, Contexto(P, HOJE, []))
    return aps, observacao.gerar(c, aps, {}, P)


def test_1_1_sem_admissao_nem_descricao_o_prazo_conta_da_autorizacao_e_diz_isso():
    aps, texto = _alertas_e_observacao(_caso_hueb())
    r13 = [a for a in aps if a.regra == "R13"]
    assert [a.mensagem for a in r13] == ["Consulta pós 29 dias após a autorização do SISREG (sem data da cirurgia) "
                                         "(limite 15)."]
    assert "None" not in texto
    assert "29 dias após a autorização do SISREG (sem data da cirurgia)" in texto


def test_1_4_prazos_contam_da_descricao_cirurgica():
    """Descrição em 10/07 e admissão em 05/07: a consulta pós em 30/07 é 20 dias depois da cirurgia."""
    aps, texto = _alertas_e_observacao(_caso_hueb(docs_datas={"descricao_cirurgica": "2026-07-10"},
                                                  data_admissao="2026-07-05", data_alta="2026-07-10"))
    assert [a.mensagem for a in aps if a.regra == "R13"] == ["Consulta pós 20 dias após a cirurgia (limite 15)."]
    assert "realizada 20 dias após a cirurgia" in texto and "None" not in texto


def test_1_4_idade_na_data_da_cirurgia_e_nao_na_de_hoje():
    """Faz 18 anos em 01/12/2026: na cirurgia (10/07/2026) tinha 17 → glosa total, mesmo auditando depois."""
    from nucleo.parametros import carregar as carregar_p
    from nucleo.regras import Contexto, r03_menor_idade
    s = carregar_p("055157-2025")   # contrato com idade mínima (cl. 4.3.15.3)
    pac = s.pacotes[1]
    from nucleo.calculo import montar_caso
    at = {"id": 1, "nome": "X", "valor_cobrado": pac.valor_total, "data_nascimento": date(2008, 12, 1),
          "data_autorizacao": "2026-07-01", "data_admissao": None, "status": "conferido", "correcoes": {}}
    docs = {"descricao_cirurgica": {"status": "presente", "data_documento": "2026-07-10"}}
    c = montar_caso(at, pac, docs, {}, [], date(2026, 7, 1))
    assert [a.mensagem for a in r03_menor_idade(c, Contexto(s, date(2027, 1, 1), []))] == [
        "Paciente com 17 anos na data da cirurgia."]


def test_1_4_imr1_usa_a_descricao_e_tira_quem_nao_tem_data():
    from nucleo.imr import dias_consulta_cirurgia
    assert dias_consulta_cirurgia(_caso_hueb(docs_datas={"descricao_cirurgica": "2026-07-12"},
                                             data_admissao="2026-07-05")) == 10
    assert dias_consulta_cirurgia(_caso_hueb()) is None                       # sem descrição nem admissão: fora
    assert dias_consulta_cirurgia(_caso_hueb(data_admissao="2026-06-20")) == 0  # negativo conta 0


# ------------------------------------------------------------------ 1.6: valor em formato americano
def test_1_6_valores_em_varios_formatos():
    from nucleo.importar import para_valor
    for texto in ("1.213,11", "R$ 1.213,11", "1,213.11", "1213,11", "1213.11"):
        assert para_valor(texto) == 1213.11, texto
    assert para_valor("1.234.567,89") == 1234567.89 and para_valor("1,234,567.89") == 1234567.89
    assert para_valor("7.370.780") == 7370780.0 and para_valor(7370.78) == 7370.78


def test_1_6_valor_menor_que_10_por_cento_do_pacote_e_erro():
    from nucleo.importar import validar_linhas
    l = linha("PRO", PROSTATA, 7.57, "1", "2", internacao_dias=2)
    erros = [m for n, m in validar_linhas([l], P, hoje=HOJE, data_ref=REF)[0] if n == "erro"]
    assert erros and "menor que 10% do pacote" in erros[0]


# ------------------------------------------------------------------ 1.7: R27 com data incoerente vira alerta
def test_1_7_r27_data_incoerente_so_alerta():
    c = _caso_hueb(docs_datas={"descricao_cirurgica": "2026-09-10"}, data_admissao="2026-07-05",
                   data_alta="2026-07-06")
    aps, _ = _alertas_e_observacao(c)
    r27 = [a for a in aps if a.regra == "R27"]
    assert [(a.efeito, a.valor_em_risco) for a in r27] == [("alerta", 0)]
    assert "incoerente" in r27[0].mensagem
    from nucleo.calculo import consolidar
    from nucleo.servico import decisoes_propostas
    assert consolidar(c, decisoes_propostas([a.__dict__ | {"chave": a.chave} for a in aps])).glosa_total is False


# ------------------------------------------------------------------ 1.5: "não compareceu" exige justificativa
def test_1_5_nao_compareceu_sem_texto_nao_grava():
    g = carregar("058167-2026")
    assert servico.consultas_justificaveis(g) and not servico.consultas_justificaveis(P)   # só a Ginecologia
    doc = servico.consultas_justificaveis(g)[0]
    assert servico.justificativas_faltando(g, {doc: {"status": "nao_se_aplica", "observacao": "  "}}) == [
        g.documentos[doc].nome]
    assert not servico.justificativas_faltando(g, {doc: {"status": "nao_se_aplica", "observacao": "faltou; ligação"}})
    assert not servico.justificativas_faltando(g, {doc: {"status": "ausente"}})


# ------------------------------------------------------------------ 1.3: decisões do paciente, tudo ou nada
def _pro_validado():
    conn, cid = competencia(linha("PRO", PROSTATA, 7570.78, "2", "22", internacao_dias=1))
    pro = atendimento(conn, cid, "PRO")
    conferir(conn, pro, ausentes=("anatomopatologico",))
    servico.validar_competencia(conn, cid, P, hoje=HOJE)
    return conn, pro, [a for a in servico.apontamentos(conn, pro["id"]) if a["efeito"] != "bloqueio"]


def test_1_3_uma_decisao_invalida_nao_grava_nenhuma():
    conn, pro, aps = _pro_validado()
    assert len(aps) >= 2
    lote = [(a, DECISAO_PROPOSTA[a["efeito"]], None, None) for a in aps[:-1]]
    ruim = aps[-1]
    contraria = "aceitar" if DECISAO_PROPOSTA[ruim["efeito"]] == "glosar" else "glosar"
    lote.append((ruim, contraria, None, ""))                     # contraria a proposta sem justificativa
    erros, gravadas = servico.decidir_varias(conn, pro["id"], lote, P, por="a@x.gov.br")
    assert erros and gravadas == 0
    assert servico.decisoes(conn, pro["id"]) == {}


def test_1_3_salvar_sem_mudanca_mantem_autor_e_data():
    conn, pro, aps = _pro_validado()
    lote = [(a, DECISAO_PROPOSTA[a["efeito"]], None, None) for a in aps]
    assert servico.decidir_varias(conn, pro["id"], lote, P, por="maria@x.gov.br") == ([], len(aps))
    antes = {k: (d["decidido_por"], d["decidido_em"]) for k, d in servico.decisoes(conn, pro["id"]).items()}
    assert servico.decidir_varias(conn, pro["id"], lote, P, por="joao@x.gov.br") == ([], 0)
    depois = {k: (d["decidido_por"], d["decidido_em"]) for k, d in servico.decisoes(conn, pro["id"]).items()}
    assert antes == depois and {p for p, _ in depois.values()} == {"maria@x.gov.br"}


# ------------------------------------------------------------------ 1.2: "não gera glosa" não é motivo de glosa
def test_1_2_nao_gera_glosa_fica_na_analise():
    from nucleo import relatorio
    obs = ("- A Contratada encaminhou a pré.\n"
           "- A consulta pré-operatória tem data posterior à cirurgia. Como não foi cobrada, não gera glosa.\n"
           "Não foi encaminhada a pós, gerando glosa do valor deste item (R$ 100,00).")
    nao_cobrada = "A consulta pré-operatória tem data posterior à cirurgia. Como não foi cobrada, não gera glosa."
    analise, motivo = relatorio.separar_observacao(obs, 100.0, [])
    assert nao_cobrada in analise and motivo == ["Não foi encaminhada a pós, gerando glosa do valor deste item "
                                                 "(R$ 100,00)."]
    analise, motivo = relatorio.separar_observacao(obs, 0.0, [])
    assert nao_cobrada in analise and motivo == []


# ------------------------------------------------------------------ Fase 3
def test_3_4_texto_do_usuario_nao_vira_imagem_nem_link():
    from ui_comum import sem_markdown
    assert sem_markdown("![](http://site) [x](y) *a*") == r"\!\[\]\(http://site\) \[x\]\(y\) \*a\*"
    assert sem_markdown(None) == ""


def test_3_5_reabrir_competencia_que_nao_esta_fechada_nao_grava_evento():
    conn, cid = competencia(linha("PRO", PROSTATA, 7570.78, "2", "22", internacao_dias=2))
    with pytest.raises(ValueError, match="não está fechada"):
        servico.reabrir_competencia(conn, cid, "motivo qualquer")
    assert not conn.execute("SELECT 1 FROM evento_competencia WHERE tipo='reabertura'").fetchall()


def test_3_2_retencao_dos_backups(tmp_path):
    pasta = tmp_path / "backups"
    pasta.mkdir()
    for i in range(35):
        (pasta / f"fiscalizacao_202611{i // 10 + 10:02d}_{i:06d}_000000_antes_de_atualizar_v1.db").write_bytes(b"x")
    (pasta / "fiscalizacao_20250101_000000_000000_07-2026_fechada.db").write_bytes(b"x")
    (pasta / "fiscalizacao_20250101_000001_000000_07-2026_antes_de_excluir.db").write_bytes(b"x")
    (pasta / "outro_arquivo.db").write_bytes(b"x")
    apagadas = banco.podar_backups(pasta, "fiscalizacao")
    assert len(apagadas) == 5 and all("_antes_de_atualizar_" in f.name for f in apagadas)
    restantes = {f.name for f in pasta.iterdir()}
    assert len(restantes) == 30 + 3
    assert "fiscalizacao_20250101_000000_000000_07-2026_fechada.db" in restantes and "outro_arquivo.db" in restantes
    assert min(n for n in restantes if "atualizar" in n) > max(f.name for f in apagadas)   # ficam as mais novas


def test_1_4_auditor_lanca_a_data_e_o_paciente_entra():
    """Planilha sem admissão: fora do IMR 1 e prazo pela autorização. Com a data lançada pelo auditor (admissão
    corrigida na tela ou data da descrição no checklist), entra no IMR 1 e o prazo conta da cirurgia (Pedro, 26/11)."""
    from nucleo.imr import dias_consulta_cirurgia
    sem = _caso_hueb()
    assert dias_consulta_cirurgia(sem) is None
    corrigida = _caso_hueb(correcoes={"data_admissao": "2026-07-12"})
    assert dias_consulta_cirurgia(corrigida) == 10
    aps, texto = _alertas_e_observacao(corrigida)
    assert [a.mensagem for a in aps if a.regra == "R13"] == ["Consulta pós 18 dias após a cirurgia (limite 15)."]
    pela_descricao = _caso_hueb(docs_datas={"descricao_cirurgica": "2026-07-12"})
    assert dias_consulta_cirurgia(pela_descricao) == 10
    assert "autorização do SISREG (sem data" not in _alertas_e_observacao(pela_descricao)[1]
