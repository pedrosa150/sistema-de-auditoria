"""Revisão v4 (24/11/2026): um teste por item corrigido (plano revisao_v4_sistema.md)."""
import shutil
import sqlite3
from datetime import date
from pathlib import Path

import pytest
import yaml

from nucleo import acesso, banco, calendario, parametros, relatorio, servico
from nucleo.calculo import montar_caso
from nucleo.parametros import carregar
from nucleo.regras import Contexto, aplicar_regras
from testes.test_importar import leitura  # noqa: F401  (fixture)
from testes.test_relatorio import dados, texto

H = carregar()
G = carregar("058167-2026")


# ------------------------------------------------------------------ 0.3 só a variável antiga com a organização nova
def test_0_3_variavel_antiga_com_organizacao_nova_para_sem_abrir_banco(monkeypatch, tmp_path):
    (tmp_path / "dados" / "contratos").mkdir(parents=True)
    monkeypatch.delenv("FISCALIZACAO_DADOS")
    monkeypatch.setenv("FISCALIZACAO_DB", str(tmp_path / "fiscalizacao.db"))
    with pytest.raises(banco.OrganizacaoNovaJaExiste, match="FISCALIZACAO_DADOS"):
        banco.caminho_padrao()
    assert not (tmp_path / "fiscalizacao.db").exists()        # nenhum banco aberto/criado


def test_0_3_acesso_db_ao_lado_tambem_para(monkeypatch, tmp_path):
    (tmp_path / "acesso.db").write_bytes(b"")
    monkeypatch.delenv("FISCALIZACAO_DADOS")
    monkeypatch.setenv("FISCALIZACAO_DB", str(tmp_path / "fiscalizacao.db"))
    with pytest.raises(banco.OrganizacaoNovaJaExiste):
        banco.caminho_acesso()


def test_0_3_organizacao_antiga_sozinha_continua_aceita(monkeypatch, tmp_path):
    monkeypatch.delenv("FISCALIZACAO_DADOS")
    monkeypatch.setenv("FISCALIZACAO_DB", str(tmp_path / "fiscalizacao.db"))
    assert banco.organizacao_antiga() and banco.caminho_padrao() == tmp_path / "fiscalizacao.db"


# ------------------------------------------------------------------ 0.4 esvaziar as cópias antigas de usuário/registro
def _organizacao_nova(raiz: Path, registro_no_acesso: bool = True) -> Path:
    ac = banco.conectar(raiz / "acesso.db")
    hueb = banco.conectar(raiz / "contratos" / "055041-2025" / "fiscalizacao.db", "055041-2025")
    for c in (ac, hueb):
        with c:
            c.execute("INSERT INTO usuario (email, nome, papel, ativo, criado_em) VALUES "
                      "('fiscal@saude.df.gov.br', 'Fiscal', 'auditor', 1, '2026-11-01T10:00:00')")
    with hueb:
        hueb.execute("INSERT INTO registro (em, por, acao, competencia_id, detalhe) VALUES "
                     "('2026-11-10T12:00:00', 'fiscal@saude.df.gov.br', 'fechou_competencia', 1, NULL)")
    if registro_no_acesso:
        with ac:
            ac.execute("INSERT INTO registro (em, por, acao, detalhe) VALUES "
                       "('2026-11-10T12:00:00', 'fiscal@saude.df.gov.br', 'fechou_competencia', '055041-2025 · 07/2026')")
    ac.close()
    hueb.close()
    return raiz


def test_0_4_simulacao_nao_altera_e_gravar_esvazia_com_backup(tmp_path):
    from scripts.limpar_copias_acesso import limpar
    raiz = _organizacao_nova(tmp_path / "dados")
    rel = limpar(raiz)
    assert rel["055041-2025"]["usuario"] == 1 and rel["055041-2025"]["registro"] == 1
    db = raiz / "contratos" / "055041-2025" / "fiscalizacao.db"
    def contar(arq=db, tabelas=("usuario", "registro")):
        c = sqlite3.connect(arq)
        try:
            return [c.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in tabelas]
        finally:
            c.close()
    assert contar() == [1, 1]                                   # simulação: nada mudou
    rel = limpar(raiz, gravar=True)
    assert contar() == [0, 0]
    bk = Path(rel["055041-2025"]["backup"])
    assert bk.is_file() and contar(bk) == [1, 1]
    assert contar(raiz / "acesso.db", ("registro",)) == [1]


def test_0_4_registro_que_nao_esta_no_acesso_impede(tmp_path):
    from scripts.limpar_copias_acesso import limpar
    raiz = _organizacao_nova(tmp_path / "dados", registro_no_acesso=False)
    with pytest.raises(SystemExit, match="não estão no acesso.db"):
        limpar(raiz, gravar=True)
    db = raiz / "contratos" / "055041-2025" / "fiscalizacao.db"
    assert sqlite3.connect(db).execute("SELECT count(*) FROM registro").fetchone()[0] == 1


# ------------------------------------------------------------------ 1.1 relatório: IMR 3 por consultas pós
def test_1_1_relatorio_da_ginecologia_fala_de_consultas_pos():
    t = texto(relatorio.gerar_html(dados(imr3_base="consultas_pos")))
    assert "consultas pós-operatórias previstas" in t and "itens previstos" not in t
    assert "Percentual de quantidade dos itens do pacote executados" not in t


def test_1_1_hueb_e_vascular_continuam_com_itens_do_pacote():
    t = texto(relatorio.gerar_html(dados()))
    assert "itens previstos" in t and "consultas pós-operatórias previstas" not in t


def test_1_1_base_do_imr3_vem_do_contrato():
    assert G.imr[3].get("base") == "consultas_pos" and H.imr[3].get("base") is None


# ------------------------------------------------------------------ 1.2 feriado novo muda a assinatura e o calendário
def test_1_2_feriado_avulso_revalida(monkeypatch, tmp_path):
    copia = tmp_path / "feriados.yaml"
    shutil.copy(parametros.ARQUIVO_FERIADOS, copia)
    monkeypatch.setattr(parametros, "ARQUIVO_FERIADOS", copia)
    antes_ass = carregar("058167-2026").assinatura
    antes = calendario.dias_uteis(date(2026, 12, 7), date(2026, 12, 11))     # seg → sex: 4 dias úteis
    cfg = yaml.safe_load(copia.read_text(encoding="utf-8"))
    cfg["avulsos"] = {"2026-12-08": "ponto facultativo de teste"}
    copia.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    assert carregar("058167-2026").assinatura != antes_ass               # atualizar_regras vai revalidar
    assert calendario.dias_uteis(date(2026, 12, 7), date(2026, 12, 11)) == antes - 1


def test_1_2_assinatura_entra_na_revalidacao(monkeypatch, tmp_path):
    conn = banco.conectar(":memory:")
    servico.atualizar_regras(conn, G)
    assert servico.atualizar_regras(conn, G) == 0                       # nada mudou
    copia = tmp_path / "feriados.yaml"
    shutil.copy(parametros.ARQUIVO_FERIADOS, copia)
    copia.write_text(copia.read_text(encoding="utf-8") + "\n# feriado novo\navulsos: {2026-12-24: véspera}\n",
                     encoding="utf-8")
    monkeypatch.setattr(parametros, "ARQUIVO_FERIADOS", copia)
    novo = carregar("058167-2026")
    ver = conn.execute("SELECT valor FROM meta WHERE chave='assinatura_regras'").fetchone()[0]
    assert servico.assinatura_regras(novo) != ver


# ------------------------------------------------------------------ 1.3 R14 com a data da cirurgia
def _caso_hueb(pre, adm, descricao=None, cobrada=True):
    pac = H.pacotes[3]   # vasectomia: 3 consultas
    docs = {d.id: {"status": "presente"} for d in H.documentos_do_pacote(3)}
    docs["descricao_cirurgica"]["data_documento"] = descricao
    docs["anamnese_pre"]["data_documento"] = pre
    cob = {i.sigtap: i.qtd_prevista for i in pac.itens}
    at = {"id": 1, "nome": "X", "chave_sisreg": "1", "aih_planilha": "2", "valor_cobrado": pac.valor_total,
          "data_consulta_pre": pre, "data_admissao": adm, "data_alta": adm, "data_autorizacao": "2026-06-01",
          "status": "conferido", "risco_cardiologista": 1}
    c = montar_caso(at, pac, docs, cob, [], date(2026, 7, 1))
    if not cobrada:
        c.docs_cobrados[pac.item_consulta] = ["pre_anestesica", "consulta_pos_1"]
    return c


def _r14(c):
    return [a for a in aplicar_regras(c, Contexto(H, date(2026, 11, 24), [])) if a.regra == "R14"]


def test_1_3_pre_depois_da_descricao_e_antes_da_admissao_glosa():
    r = _r14(_caso_hueb(pre="2026-07-17", adm="2026-07-19", descricao="2026-07-16"))
    assert len(r) == 1 and r[0].efeito == "glosa_item" and r[0].valor_em_risco == 100.0
    assert r[0].mensagem == "Consulta pré-op (17/07/2026) posterior à cirurgia (16/07/2026, descrição cirúrgica)."


def test_1_3_descricao_sem_data_usa_a_admissao():
    r = _r14(_caso_hueb(pre="2026-07-20", adm="2026-07-19"))
    assert len(r) == 1 and "(19/07/2026, admissão)" in r[0].mensagem
    assert _r14(_caso_hueb(pre="2026-07-18", adm="2026-07-19")) == []


def test_1_3_descricao_vale_mais_que_a_admissao():
    # pré depois da admissão (digitada errada), mas antes da cirurgia da descrição: não glosa
    assert _r14(_caso_hueb(pre="2026-07-20", adm="2026-07-19", descricao="2026-07-22")) == []


def test_1_3_nunca_usa_a_autorizacao():
    r = _r14(_caso_hueb(pre="2026-06-10", adm=None))     # sem descrição e sem admissão: autorização 01/06 não conta
    assert r == []


def test_1_3_consulta_nao_cobrada_so_observacao():
    r = _r14(_caso_hueb(pre="2026-07-17", adm="2026-07-19", descricao="2026-07-16", cobrada=False))
    assert len(r) == 1 and r[0].efeito == "observacao"


# ------------------------------------------------------------------ 1.4 exclusão: registro só depois do DELETE
def test_1_4_backup_que_falha_nao_registra_exclusao(monkeypatch, tmp_path, leitura):
    from nucleo.importar import gravar
    conn = banco.conectar(banco.caminho_contrato("055041-2025"), "055041-2025")
    banco.sincronizar_parametros(conn, H)
    cid = gravar(conn, leitura.cabecalho, leitura.linhas, H, "x.xlsx", leitura.total_declarado, reclamacoes=0)
    monkeypatch.setattr(banco, "backup", lambda *a, **k: (_ for _ in ()).throw(OSError("disco cheio")))
    with pytest.raises(OSError):
        servico.excluir_competencia(conn, cid)
    assert servico.competencia(conn, cid) is not None
    assert not [r for r in acesso.registros(conn) if r["acao"] == "excluiu_competencia"]
    monkeypatch.undo()
    monkeypatch.setenv("FISCALIZACAO_DADOS", str(tmp_path / "dados"))   # o undo também desfez a do conftest
    monkeypatch.setenv("FISCALIZACAO_DB", str(tmp_path / "dados" / "antigo.db"))
    destino = servico.excluir_competencia(conn, cid)
    regs = [r for r in acesso.registros(conn) if r["acao"] == "excluiu_competencia"]
    assert len(regs) == 1 and destino.name in regs[0]["detalhe"] and servico.competencia(conn, cid) is None


# ------------------------------------------------------------------ 1.5 conexão de acesso reaproveitada
def test_1_5_registrar_usa_a_conexao_de_acesso_da_tela(monkeypatch):
    conn = banco.conectar(banco.caminho_contrato("055041-2025"), "055041-2025")
    ac = banco.conectar(banco.caminho_acesso())
    abrir = banco.conectar
    monkeypatch.setattr(banco, "conectar", lambda *a, **k: (_ for _ in ()).throw(AssertionError("abriu de novo")))
    acesso.registrar(conn, None, "fechou_competencia", detalhe="teste", conn_acesso=ac)
    assert [r["detalhe"] for r in acesso.registros(conn, conn_acesso=ac)] == ["055041-2025 · teste"]
    monkeypatch.setattr(banco, "conectar", abrir)


def test_1_5_abertura_leve_de_banco_na_versao_atual(monkeypatch, tmp_path):
    caminho = tmp_path / "x.db"
    banco.conectar(caminho).close()                       # cria (esquema + migrações)
    chamadas = []
    original = sqlite3.Connection.executescript
    monkeypatch.setattr(banco, "migrar", lambda c: chamadas.append("migrar") or [])
    c = banco.conectar(caminho)                            # já na versão atual: abertura leve
    assert chamadas == [] and c.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert c.execute("SELECT count(*) FROM competencia").fetchone()[0] == 0
    assert original is sqlite3.Connection.executescript
