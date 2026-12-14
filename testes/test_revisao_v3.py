"""Revisão v3 (13/11/2026), Fase 1: bancos por contrato, usuários fora dos contratos, proteção da R27 e
testes isolados do banco real. Cada teste foi escrito antes da correção e falhava no código anterior."""
import re
import sqlite3
from datetime import date
from pathlib import Path

import pytest

from nucleo import acesso, banco, servico
from nucleo.calculo import montar_caso
from nucleo.importar import gravar, ler_planilha
from nucleo.parametros import CONTRATO_PADRAO, carregar
from nucleo.regras import Contexto, aplicar_regras

VASC = "055052-2025"
V = carregar(VASC)
ADMIN, AUDITOR = "chefe@saude.df.gov.br", "fiscal@saude.df.gov.br"


def _planilha_vascular(tmp_path) -> Path:
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["CIRURGIA VASCULAR CONTRATO Nº 0550522025 - SETEMBRO 2026"])
    ws.append(["Nº", "NOME PACIENTE", "CÓDIGO SIGTAP", "Nº da Chave SISREG", "Nº da AIH",
               "Data Consulta Médica pré-cirúrgica", "Data de Admissão", "Data da Alta",
               "Data da Consulta Pós Operatória", "Procedimento", "Valor do Procedimento"])
    ws.append([1, "PACIENTE FICTICIO", "04.06.02.056-6", 111, "5326500001-1", "20/08/2026", "08/09/2026",
               "09/09/2026", "30/09/2026", "TRATAMENTO CIRÚRGICO DE VARIZES BILATERAL", 3442.81])
    arq = tmp_path / "entrada.xlsx"
    wb.save(arq)
    return arq


def _competencia_vascular(tmp_path):
    conn = banco.conectar(banco.caminho_contrato(VASC), VASC)
    banco.sincronizar_parametros(conn, V)
    lido = ler_planilha(str(_planilha_vascular(tmp_path)))
    cid = gravar(conn, lido.cabecalho, lido.linhas, V, lido.arquivo, lido.total_declarado, None, None, 0)
    return conn, cid


def _acesso_com_usuarios():
    conn = banco.conectar(banco.caminho_acesso())
    acesso.garantir_admins(conn, [ADMIN])
    acesso.adicionar(conn, AUDITOR, "auditor", "Fiscal", por=ADMIN)
    return conn


# ------------------------------------------------------------------ 1.5 testes isolados do banco real
def test_1_5_todo_teste_usa_pasta_temporaria(tmp_path):
    assert str(banco.caminho_padrao()).startswith(str(tmp_path))
    assert str(banco.caminho_acesso()).startswith(str(tmp_path))
    assert "fiscalizacao-dados" not in str(banco.caminho_contrato(VASC)).replace(str(tmp_path), "")


# ------------------------------------------------------------------ 1.1 organização dos bancos
def test_1_1_cada_contrato_na_sua_pasta_e_usuarios_fora(tmp_path):
    raiz = Path(tmp_path) / "dados"
    assert banco.caminho_contrato(CONTRATO_PADRAO) == raiz / "contratos" / CONTRATO_PADRAO / "fiscalizacao.db"
    assert banco.caminho_contrato(VASC) == raiz / "contratos" / VASC / "fiscalizacao.db"
    assert banco.caminho_acesso() == raiz / "acesso.db"
    assert not banco.organizacao_antiga()


def test_1_1_organizacao_antiga_so_com_fiscalizacao_db(monkeypatch, tmp_path):
    monkeypatch.delenv(banco.VARIAVEL_DADOS, raising=False)
    monkeypatch.setenv(banco.VARIAVEL_BANCO, str(tmp_path / "velho.db"))
    assert banco.organizacao_antiga()
    assert banco.caminho_contrato(CONTRATO_PADRAO) == tmp_path / "velho.db"
    assert banco.caminho_acesso() == tmp_path / "velho.db"
    assert banco.caminho_contrato(VASC) == tmp_path / f"velho_{VASC}.db"


def test_1_1_admin_exclui_competencia_do_vascular_e_auditor_nao(tmp_path):
    _acesso_com_usuarios()
    conn, cid = _competencia_vascular(tmp_path)
    with pytest.raises(acesso.AcessoNegado):
        servico.excluir_competencia(conn, cid, por=AUDITOR)
    servico.excluir_competencia(conn, cid, por=ADMIN)
    assert banco.linha(conn, "SELECT COUNT(*) n FROM competencia")["n"] == 0
    # o backup fica na pasta do próprio contrato
    assert list((banco.caminho_contrato(VASC).parent / "backups").glob("*.db"))


def test_1_1_desativado_perde_acesso_em_qualquer_contrato(tmp_path):
    ac = _acesso_com_usuarios()
    acesso.garantir_admins(ac, [AUDITOR + ".x"])
    acesso.alterar(ac, AUDITOR, papel="admin", por=ADMIN)
    conn, cid = _competencia_vascular(tmp_path)
    acesso.exigir(conn, AUDITOR, "excluir_competencia")      # admin ativo: pode
    acesso.alterar(ac, AUDITOR, ativo=False, por=ADMIN)
    with pytest.raises(acesso.AcessoNegado):
        acesso.exigir(conn, AUDITOR, "excluir_competencia")


def test_1_1_acao_no_vascular_vai_para_o_registro_do_acesso(tmp_path):
    ac = _acesso_com_usuarios()
    conn, cid = _competencia_vascular(tmp_path)
    regs = acesso.registros(ac, contrato=VASC)
    assert regs and regs[0]["acao"] == "importou_competencia"
    assert regs[0]["detalhe"].startswith(f"{VASC} · 09/2026")
    assert banco.linha(conn, "SELECT COUNT(*) n FROM registro")["n"] == 0   # nada fica no banco do contrato


def test_1_1_restaurar_banco_do_contrato_nao_mexe_em_usuarios(tmp_path):
    ac = _acesso_com_usuarios()
    conn, _ = _competencia_vascular(tmp_path)
    conn.close()
    for f in banco.caminho_contrato(VASC).parent.glob("fiscalizacao.db*"):
        f.unlink()                                   # "perde" o arquivo do vascular
    assert {u["email"] for u in acesso.listar(ac)} == {ADMIN, AUDITOR}


# ------------------------------------------------------------------ 1.1 script que organiza os bancos reais
def _bancos_antigos(tmp_path) -> Path:
    """Organização antiga: banco do HUEB com usuários + banco do vascular ao lado."""
    velho = tmp_path / "velho"
    velho.mkdir()
    h = banco.conectar(velho / "fiscalizacao.db")
    acesso.garantir_admins(h, [ADMIN])
    acesso.registrar(h, ADMIN, "entrou")
    h.execute("INSERT INTO competencia (mes, ano, rotulo, criado_em) VALUES (7, 2026, '07/2026', 'x')")
    h.commit()
    h.close()
    v = banco.conectar(velho / f"fiscalizacao_{VASC}.db")
    v.execute("INSERT INTO competencia (mes, ano, rotulo, criado_em) VALUES (9, 2026, '09/2026', 'x')")
    v.execute("INSERT INTO registro (em, por, acao, competencia_id) VALUES ('2026-11-13T10:00:00', ?, "
              "'importou_competencia', 1)", (ADMIN,))
    v.commit()
    v.close()
    return velho


def test_1_1_script_em_simulacao_nao_grava(tmp_path):
    from scripts.organizar_bancos import organizar
    velho = _bancos_antigos(tmp_path)
    destino = tmp_path / "novo"
    rel = organizar(velho / "fiscalizacao.db", destino, gravar=False)
    assert not destino.exists()
    assert set(rel["contratos"]) == {CONTRATO_PADRAO, VASC}


def test_1_1_script_com_gravar_copia_confere_e_nao_apaga(tmp_path):
    from scripts.organizar_bancos import organizar
    velho = _bancos_antigos(tmp_path)
    destino = tmp_path / "novo"
    rel = organizar(velho / "fiscalizacao.db", destino, gravar=True)
    assert rel["conferido"] is True
    for cid in (CONTRATO_PADRAO, VASC):
        novo = destino / "contratos" / cid / "fiscalizacao.db"
        c = sqlite3.connect(novo)
        assert c.execute("SELECT valor FROM meta WHERE chave='contrato_id'").fetchone()[0] == cid
        assert c.execute("SELECT COUNT(*) FROM competencia").fetchone()[0] == 1
        c.close()
    ac = sqlite3.connect(destino / "acesso.db")
    assert ac.execute("SELECT email FROM usuario").fetchall() == [(ADMIN,)]
    detalhes = [r[0] or "" for r in ac.execute("SELECT detalhe FROM registro WHERE acao='importou_competencia'")]
    assert detalhes == [f"{VASC} · 09/2026"]
    ac.close()
    assert (velho / "fiscalizacao.db").exists() and (velho / f"fiscalizacao_{VASC}.db").exists()   # nada apagado
    with pytest.raises(FileExistsError):
        organizar(velho / "fiscalizacao.db", destino, gravar=True)                             # não sobrescreve


# ------------------------------------------------------------------ 1.2 o banco sabe de qual contrato é
def test_1_2_banco_novo_grava_o_contrato_e_recusa_outro(tmp_path):
    caminho = banco.caminho_contrato(VASC)
    banco.conectar(caminho, VASC).close()
    c = sqlite3.connect(caminho)
    assert c.execute("SELECT valor FROM meta WHERE chave='contrato_id'").fetchone()[0] == VASC
    c.close()
    with pytest.raises(banco.ContratoErrado):
        banco.conectar(caminho, CONTRATO_PADRAO)


# ------------------------------------------------------------------ 1.4 R27 protegida contra data digitada errada
def _caso_vascular(datas: dict, **campos):
    pac = V.pacotes[1]
    docs = {d.id: {"status": "presente"} for d in V.documentos_do_pacote(1)}
    for doc, data in datas.items():
        docs[doc]["data_documento"] = data
    at = {"id": 1, "nome": "X", "chave_sisreg": "1", "aih_planilha": "2", "valor_cobrado": 3442.81,
          "data_consulta_pre": "2026-08-25", "data_admissao": "2026-09-08", "data_alta": "2026-09-09",
          "data_autorizacao": "2026-08-20", "status": "conferido", **campos}
    return montar_caso(at, pac, docs, {i.sigtap: i.qtd_prevista for i in pac.itens}, [], date(2026, 9, 1))


def test_descricao_fora_de_admissao_e_alta_nao_bloqueia_nem_glosa():
    """16/11/2026 (Pedro): a data da descrição não entra na R22 (como antes da v3); a R27 continua sem glosar
    descrição incoerente com admissão/alta."""
    ctx = Contexto(V, date(2026, 11, 16), [])
    for datas in ({"descricao_cirurgica": "2026-09-20"},      # depois da alta
                  {"descricao_cirurgica": "2026-08-30"},      # antes da admissão
                  {}):                                        # recebida sem data
        aps = aplicar_regras(_caso_vascular(datas), ctx)
        assert not any(a.regra == "R22" for a in aps), datas
        assert not any(a.efeito == "glosa_total" for a in aps), datas


# ------------------------------------------------------------------ 2.1 cláusulas de cada contrato
def _caso_com_muitos_apontamentos(p, pid):
    """Paciente com quase tudo errado: dispara o maior número possível de regras."""
    pac = p.pacotes[pid]
    docs = {d.id: {"status": "ausente"} for d in p.documentos_do_pacote(pid)}
    docs["anamnese_pre"] = {"status": "irregular", "motivo_irregularidade": "sem assinatura"}
    docs["descricao_cirurgica"] = {"status": "presente", "data_documento": "2026-07-30"}
    cob = {i.sigtap: i.qtd_prevista + 1 for i in pac.itens}
    at = {"id": 1, "nome": "X", "chave_sisreg": "", "aih_planilha": "2", "valor_cobrado": pac.valor_total + 500,
          "data_consulta_pre": "2026-08-12", "data_admissao": "2026-07-30", "data_alta": "2026-07-30",
          "data_autorizacao": "2026-01-02", "data_nascimento": "2015-01-01", "risco_cardiologista": 0,
          "risco_indicou_uti": 1, "status": "conferido", "data_consulta_pos_1": "2026-10-30",
          "correcoes": {"nome": "Y"}}
    extras = [{"id": 1, "tipo": next(iter(p.regras.get("tipos_extras") or {"tc": 1})), "qtd": 1,
               "valor_cobrado": 10.0, "tem_justificativa": 0}]
    c = montar_caso(at, pac, docs, cob, extras, date(2026, 8, 1))
    hist = [{"id": 2, "chave_sisreg": "", "aih_planilha": "2", "rotulo": "07/2026", "nome": "Z"}]
    return aplicar_regras(c, Contexto(p, date(2026, 11, 16), hist))


@pytest.mark.parametrize("contrato", ["054990-2025", "055041-2025", "055047-2025", "055050-2025", "055052-2025",
                                      "055147-2025", "055148-2025", "055157-2025", "055176-2025", "055363-2025", "055569-2026",
                                      "058167-2026"])
def test_2_1_nenhuma_clausula_de_outro_contrato(contrato):
    p = carregar(contrato)
    aps = [a for pid in p.pacotes for a in _caso_com_muitos_apontamentos(p, pid)]
    assert len({a.regra for a in aps}) >= 12
    # "Ap. I" (Apêndice I, critérios de glosa) só existe no HUEB Urologia, nos dois de cabeça e pescoço e nos quatro de
    # cirurgia geral
    com_apendice = ("055041-2025", "054990-2025", "055363-2025", "055147-2025", "055148-2025", "055157-2025",
                    "055569-2026")
    proibidos = ["HUEB", "Agosto/26"] + (["Ap. I"] if contrato not in com_apendice else [])
    ruins = {(a.regra, a.clausula) for a in aps if any(x in (a.clausula or "") for x in proibidos)}
    assert not ruins, ruins


@pytest.mark.parametrize("contrato", sorted(d.name for d in (Path(__file__).resolve().parent.parent / "parametros"
                                                              / "contratos").iterdir() if d.is_dir()))
def test_item4_prazos_todo_contrato_tem_o_trecho_citado(contrato):
    """Item 4, prazos assistenciais (Pedro, 08/12/2026): o trecho citado sai do contrato da competência. Todo prazo de
    consulta pós e todo prazo da 1ª consulta precisam do texto, para o relatório não sair em amarelo."""
    p = carregar(contrato)
    assert "**" in (p.prazos.get("citacao_encaminhamento") or "")
    for pac in p.pacotes.values():
        for cfg in pac.prazos_consulta_pos:
            assert f"{cfg['dias']}" in cfg.get("citacao_prazo", ""), (pac.nome, cfg)
            assert "**" in cfg["citacao_prazo"]


def test_2_1_clausulas_do_vascular_conferidas_no_contrato():
    aps = {a.regra: a.clausula for a in _caso_com_muitos_apontamentos(V, 1)}
    assert aps["R01"] == "cl. 4.3.3.1; 7.3.1.1 b; 7.6.1 V"
    assert aps["R04"] == "cl. 7.6.1 VI"
    assert aps["R06"] == "cl. 7.3.1.1 d e e"
    assert aps["R07"] == "cl. 4.3.4.1; 7.6.1 IV"
    assert aps["R23"] == "cl. 7.3.1.1 c"


# ------------------------------------------------------------------ 2.2 SIGTAP da consulta e da OCI por pacote
def _hueb_com_outra_consulta():
    """HUEB de mentira em que a consulta tem outro SIGTAP (como pode ser no São Mateus)."""
    from dataclasses import replace
    h = carregar()
    novo = "03.01.01.999-9"
    pacotes = {}
    for pid, pac in h.pacotes.items():
        itens = tuple(replace(i, sigtap=novo) if i.sigtap == "03.01.01.007-2" else i for i in pac.itens)
        pacotes[pid] = replace(pac, itens=itens, item_consulta=novo)
    return replace(h, pacotes=pacotes), novo


def _caso_hueb(p, pid, **campos):
    pac = p.pacotes[pid]
    docs = {d.id: {"status": "presente"} for d in p.documentos_do_pacote(pid)}
    docs["descricao_cirurgica"]["data_documento"] = "2026-08-10"
    docs.setdefault("consulta_pos_2", {"status": "presente"})
    at = {"id": 1, "nome": "X", "chave_sisreg": "1", "aih_planilha": "2", "valor_cobrado": pac.valor_total,
          "data_consulta_pre": "2026-08-01", "data_admissao": "2026-08-10", "data_alta": "2026-08-12",
          "status": "conferido", "justificativa_alta_precoce": "ok", **campos}
    return montar_caso(at, pac, docs, {i.sigtap: i.qtd_prevista for i in pac.itens}, [], date(2026, 8, 1))


def test_2_2_r14_com_outro_sigtap_de_consulta():
    p, novo = _hueb_com_outra_consulta()
    aps = aplicar_regras(_caso_hueb(p, 1, data_consulta_pre="2026-08-15"), Contexto(p, date(2026, 11, 16), []))
    r14 = [a for a in aps if a.regra == "R14"]
    assert r14 and r14[0].efeito == "glosa_item" and r14[0].item_sigtap == novo


def test_2_2_r12_com_outro_sigtap_de_consulta():
    p, novo = _hueb_com_outra_consulta()
    c = _caso_hueb(p, 2, data_consulta_pos_2="2026-08-20", data_resultado_ap="2026-08-25")
    r12 = [a for a in aplicar_regras(c, Contexto(p, date(2026, 11, 16), [])) if a.regra == "R12"]
    assert r12 and r12[0].efeito == "glosa_item" and r12[0].item_sigtap == novo


# ------------------------------------------------------------------ 2.3 relatório analítico por contrato
def test_2_3_relatorio_do_vascular_sem_textos_do_hueb(tmp_path):
    from nucleo import relatorio
    conn, cid = _competencia_vascular(tmp_path)
    at = servico.atendimentos(conn, cid)[0]
    docs = {d.id: {"status": "presente"} for d in V.documentos_do_pacote(1)}
    docs["descricao_cirurgica"]["data_documento"] = "2026-09-08"
    docs["tcle"] = {"status": "ausente"}
    servico.salvar_documentos(conn, at["id"], docs)
    servico.salvar_atendimento(conn, at["id"], {"status": "conferido"})
    servico.validar_competencia(conn, cid, V, date(2026, 11, 16))
    d = relatorio.montar(conn, cid, V)
    html = relatorio.gerar_html(d)
    for proibido in ("HUEB", "Urologia", "UROLOGIA", "79%"):
        assert proibido not in html, proibido
    assert d.imr_tabela[1][0] == V.imr[1]["nome_relatorio"]


def test_2_3_entendimento_so_de_documento_que_existe_no_contrato(tmp_path):
    from dataclasses import replace

    from nucleo import relatorio
    sem_tcle = replace(V, documentos={k: d for k, d in V.documentos.items() if k != "tcle"})
    conn, cid = _competencia_vascular(tmp_path)
    at = servico.atendimentos(conn, cid)[0]
    servico.salvar_documentos(conn, at["id"], {"tcle": {"status": "ausente"}})
    blocos = [b for b, *_ in relatorio.montar(conn, cid, sem_tcle).entendimentos]
    assert "ent_tcle" not in blocos


# ------------------------------------------------------------------ 1.5 também nas fixtures de módulo
@pytest.fixture(scope="module")
def _caminhos_no_inicio_do_modulo():
    """Fixtures de módulo rodam ANTES das fixtures por teste: foi por aqui que o gabarito do vascular gravou
    uma linha de registro no banco real (16/11/2026). O conftest agora troca as variáveis ao carregar."""
    return banco.caminho_acesso(), banco.caminho_contrato(VASC)


def test_1_5_fixture_de_modulo_tambem_fora_do_banco_real(_caminhos_no_inicio_do_modulo):
    for caminho in _caminhos_no_inicio_do_modulo:
        assert not banco.dados_reais(caminho), caminho
        assert "fiscalizacao-testes-" in str(caminho)


# ------------------------------------------------------------------ admissão vazia: vale a autorização do SISREG
def test_admissao_vazia_usa_a_autorizacao_nas_datas_impossiveis_e_nos_prazos():
    """Cliente (16/11/2026): a admissão é a data da autorização do SISREG. O campo continua; preenchido, vale ele;
    vazio, as comparações de data impossível e os prazos admissão × consulta usam a autorização."""
    ctx = Contexto(V, date(2026, 11, 16), [])
    # alta antes da autorização, sem admissão: data impossível
    c = _caso_vascular({"descricao_cirurgica": "2026-08-18"}, data_admissao=None, data_alta="2026-08-18")
    assert any(a.regra == "R22" and "alta antes da admissão" in a.mensagem for a in aplicar_regras(c, ctx))
    # consulta pré → admissão (autorização) acima de 30 dias: alerta R15
    c = _caso_vascular({"descricao_cirurgica": "2026-09-08"}, data_admissao=None, data_consulta_pre="2026-07-01",
                       data_autorizacao="2026-08-20")
    assert any(a.regra == "R15" and a.detalhe == "cir" for a in aplicar_regras(c, ctx))
    # com a admissão preenchida, vale ela (descrição 08/09 depois da admissão 08/09: nada)
    c = _caso_vascular({"descricao_cirurgica": "2026-09-08"})
    assert not any(a.regra == "R22" for a in aplicar_regras(c, ctx))


INTERC_24H = ("Comunicar ao Fiscal do contrato, no prazo de 24 (vinte e quatro) horas, qualquer ocorrência anormal ou "
              "acidente que se verifique no local dos serviços.")
INTERC_EVENTOS = ("Notificar eventos adversos e complicações graves, seguindo os protocolos de segurança do paciente e "
                  "de notificação obrigatória da SES/DF.")


@pytest.mark.parametrize("contrato", sorted(d.name for d in (Path(__file__).resolve().parent.parent / "parametros"
                                                              / "contratos").iterdir() if d.is_dir()))
def test_item4_intercorrencia_todo_contrato_tem_as_clausulas(contrato):
    """Item 4, intercorrência grave não comunicada (Pedro, 08/12/2026): as cláusulas citadas saem do contrato.yaml,
    com o número de cada contrato (conferido nos PDFs). A Ginecologia e o Otorrino (Edital 03/2026, cl. 11.18.26) não
    têm a das 24 horas."""
    cl = carregar(contrato).contrato.get("citacao_intercorrencia") or []
    textos = [c.split(". ", 1)[1] if ". " in c else c for c in cl]
    so_eventos = contrato in ("058167-2026", "057933-2026")
    assert textos == ([INTERC_EVENTOS] if so_eventos else [INTERC_24H, INTERC_EVENTOS])
    assert all(re.match(r"^11\.\d+\.\d+\. ", c) for c in cl), cl
