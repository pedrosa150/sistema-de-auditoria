"""Contrato 055052/2025 — HC Ceilândia, Cirurgia Vascular (docs/plano_contrato_vascular.md).

Cada regra do vascular tem um caso que dispara e um que não dispara. Os números vêm do contrato e das
respostas do cliente (13/11/2026).
"""
from datetime import date

import openpyxl
import pytest

from nucleo import banco, imr, observacao
from nucleo.calculo import calculo_base, consolidar, montar_caso
from nucleo.importar import ler_planilha
from nucleo.parametros import CONTRATO_PADRAO, carregar, contratos_disponiveis
from nucleo.regras import Contexto, aplicar_regras
from nucleo.servico import decisoes_propostas

V = carregar("055052-2025")
H = carregar()
HOJE = date(2026, 11, 13)
REF = date(2026, 9, 1)
PAC = V.pacotes[1]
SIG_PROC, SIG_DOPPLER, SIG_OCI = "04.06.02.056-6", "02.05.01.004-0", "09.02.01.001-8"


def docs_presentes(datas: dict | None = None):
    d = {doc.id: {"status": "presente"} for doc in V.documentos_do_pacote(1)}
    d["descricao_cirurgica"]["data_documento"] = "2026-09-08"
    for doc, data in (datas or {}).items():
        d[doc]["data_documento"] = data
    return d


def caso(docs=None, cobrados=None, extras=None, corr=None, datas=None, **campos):
    at = {"id": 1, "nome": "PACIENTE FICTICIO", "chave_sisreg": "123", "aih_planilha": "999",
          "valor_cobrado": 3442.81, "data_consulta_pre": "2026-08-20", "data_admissao": "2026-09-08",
          "data_alta": "2026-09-09", "data_consulta_pos_1": "2026-09-30", "risco_cardiologista": 1,
          "status": "conferido", "correcoes": corr or {}}
    at.update(campos)
    d = docs_presentes(datas)
    for k, v in (docs or {}).items():
        d[k] = {**d.get(k, {}), **v}
    cob = cobrados if cobrados is not None else {i.sigtap: i.qtd_prevista for i in PAC.itens}
    return montar_caso(at, PAC, d, cob, extras or [], REF)


def regras(c, p=V):
    return aplicar_regras(c, Contexto(p, HOJE, []))


def glosa_proposta(c, p=V):
    aps = regras(c, p)
    return consolidar(c, decisoes_propostas([a.__dict__ | {"chave": a.chave} for a in aps]))


# ------------------------------------------------------------------ parâmetros
def test_contratos_cadastrados():
    assert {"055041-2025", "055052-2025"} <= set(contratos_disponiveis())   # + HUEB Vascular e Ginecologia
    assert H.contrato_id == CONTRATO_PADRAO and V.contrato_id == "055052-2025"
    assert V.contrato["numero"] == "055052/2025"


def test_pacote_vascular_soma_3442_81_com_7_itens():
    assert PAC.valor_contratual(REF) == pytest.approx(3442.81)
    assert PAC.valor_total == pytest.approx(3442.81)
    assert PAC.qtd_itens == 7          # 1 OCI + 3 consultas + 1 cirurgia + 2 Doppler (IMR 3)
    assert round(PAC.valor_total * PAC.qtd_anual, 2) == pytest.approx(3997102.41)
    assert PAC.item(SIG_DOPPLER).documentos == ("doppler_direita", "doppler_esquerda")


def test_sem_lacre_de_opme_e_sem_comprovante_de_exames():
    ids = {d.id for d in V.documentos_do_pacote(1)}
    assert not any("opme" in i or "lacre" in i for i in ids)
    assert "doppler_direita" in ids and "doppler_esquerda" in ids


def test_banco_de_cada_contrato():
    assert banco.caminho_contrato(CONTRATO_PADRAO) == banco.caminho_padrao()
    vasc = banco.caminho_contrato("055052-2025")
    assert vasc.parent.name == "055052-2025" and vasc.parent.parent == banco.caminho_padrao().parent.parent


# ------------------------------------------------------------------ caso limpo
def test_caso_limpo_nao_gera_apontamento():
    assert regras(caso()) == []


# ------------------------------------------------------------------ Doppler (R05)
def test_sem_os_dois_dopplers_glosa_231_22():
    c = caso(docs={"doppler_direita": {"status": "ausente"}, "doppler_esquerda": {"status": "ausente"}})
    aps = [a for a in regras(c) if a.regra == "R05"]
    assert sum(a.valor_em_risco for a in aps) == pytest.approx(231.22)
    assert glosa_proposta(c).glosa == pytest.approx(231.22)


def test_cobrou_dois_e_comprovou_um_glosa_115_61():
    c = caso(docs={"doppler_esquerda": {"status": "ausente"}})
    assert glosa_proposta(c).glosa == pytest.approx(115.61)


def test_doppler_nao_feito_conta_como_item_nao_executado_no_imr():
    c = caso(docs={"doppler_esquerda": {"status": "ausente"}})
    itens, _, _ = calculo_base(c)
    assert sum(i.realizada for i in itens) == 6


def test_sem_oci_glosa_130():
    c = caso(docs={"risco_cirurgico": {"status": "ausente"}})
    assert glosa_proposta(c).glosa == pytest.approx(130.00)


# ------------------------------------------------------------------ unilateral (R26) e nenhum lado (R28)
def test_unilateral_glosa_a_diferenca_2089_40():
    c = caso(corr={"lateralidade": "direita"})
    aps = [a for a in regras(c) if a.regra == "R26"]
    assert len(aps) == 1 and aps[0].efeito == "glosa_item"
    assert aps[0].valor_em_risco == pytest.approx(2089.40)
    r = glosa_proposta(c)
    assert r.glosa == pytest.approx(2089.40)
    assert r.aprovado == pytest.approx(1353.41)       # o pacote unilateral, como os auditores calculam


def test_bilateral_nao_dispara_unilateral():
    assert not [a for a in regras(caso(corr={"lateralidade": "bilateral"})) if a.regra in ("R26", "R28")]


def test_unilateral_sem_descricao_cirurgica_glosa_so_o_item_pela_r05():
    c = caso(corr={"lateralidade": "esquerda"}, docs={"descricao_cirurgica": {"status": "ausente"}})
    assert "R26" not in {a.regra for a in regras(c)}
    assert glosa_proposta(c).glosa == pytest.approx(2781.59)


def test_unilateral_com_um_doppler_soma_as_duas_glosas():
    c = caso(corr={"lateralidade": "direita"}, docs={"doppler_esquerda": {"status": "ausente"}})
    assert glosa_proposta(c).glosa == pytest.approx(2089.40 + 115.61)


def test_nenhum_lado_comprovado_glosa_total():
    c = caso(corr={"lateralidade": "nenhuma"})
    aps = [a for a in regras(c) if a.regra == "R28"]
    assert aps and aps[0].efeito == "glosa_total"
    r = glosa_proposta(c)
    assert r.glosa_total and r.glosa == pytest.approx(3442.81)


def test_hueb_nao_tem_variante_unilateral():
    assert all(p.variante_unilateral is None for p in H.pacotes.values())


# ------------------------------------------------------------------ fora da competência (R27, todos os contratos)
def test_cirurgia_fora_da_competencia_glosa_total():
    c = caso(datas={"descricao_cirurgica": "2026-08-31"}, data_admissao="2026-08-31", data_alta="2026-09-01")
    aps = [a for a in regras(c) if a.regra == "R27"]
    assert aps and aps[0].efeito == "glosa_total" and "31/08/2026" in aps[0].mensagem
    assert glosa_proposta(c).glosa == pytest.approx(3442.81)


def test_descricao_irregular_glosa_so_a_cirurgia_e_nao_o_total():
    # Pedro, 11/12/2026: descrição irregular (ex.: paciente impedido de operar por segurança) glosa só o item da
    # cirurgia; a data dela não vale como data da cirurgia, então não há R27 nem glosa das consultas
    c = caso(datas={"descricao_cirurgica": "2026-08-31"}, data_admissao="2026-09-08",
             docs={"descricao_cirurgica": {"status": "irregular", "motivo_irregularidade": "paciente não operado"}})
    assert c.at["data_cirurgia"] is None
    regras_ = {a.regra: a for a in regras(c)}
    assert "R27" not in regras_ and regras_["R06"].efeito == "glosa_item"
    r = glosa_proposta(c)
    assert not r.glosa_total and r.glosa == pytest.approx(2781.59)


def test_descricao_ausente_continua_glosando_so_a_cirurgia():
    c = caso(docs={"descricao_cirurgica": {"status": "ausente", "data_documento": None}})
    r = glosa_proposta(c)
    assert not r.glosa_total and r.glosa == pytest.approx(2781.59)


def test_vale_a_data_da_descricao_cirurgica_e_nao_a_admissao():
    # admissão em agosto, mas a descrição cirúrgica é de setembro: não dispara
    assert "R27" not in {a.regra for a in regras(caso(data_admissao="2026-08-31"))}


def test_r27_tambem_vale_no_hueb():
    pac = H.pacotes[3]
    docs = {d.id: {"status": "presente"} for d in H.documentos_do_pacote(3)}
    docs["descricao_cirurgica"]["data_documento"] = "2026-07-30"
    at = {"id": 1, "nome": "X", "chave_sisreg": "1", "aih_planilha": "2", "valor_cobrado": pac.valor_total,
          "data_consulta_pre": "2026-07-20", "data_admissao": "2026-07-30", "data_alta": "2026-07-30",
          "status": "conferido"}
    c = montar_caso(at, pac, docs, {i.sigtap: i.qtd_prevista for i in pac.itens}, [], date(2026, 8, 1))
    assert "R27" in {a.regra for a in aplicar_regras(c, Contexto(H, HOJE, []))}


# ------------------------------------------------------------------ prazos
def test_consulta_pos_ate_30_dias_so_alerta():
    assert "R13" not in {a.regra for a in regras(caso(data_consulta_pos_1="2026-10-08"))}    # 30 dias
    aps = [a for a in regras(caso(data_consulta_pos_1="2026-10-09")) if a.regra == "R13"]  # 31 dias
    assert aps and aps[0].efeito == "alerta" and "limite 30" in aps[0].mensagem


def test_doppler_ate_15_dias_apos_a_1a_consulta_alerta():
    ok = caso(datas={"doppler_direita": "2026-09-04", "doppler_esquerda": "2026-09-04"})          # 15 dias
    assert not [a for a in regras(ok) if a.regra == "R15"]
    tarde = caso(datas={"doppler_direita": "2026-09-05", "doppler_esquerda": "2026-09-04"})       # 16 dias
    aps = [a for a in regras(tarde) if a.regra == "R15"]
    assert len(aps) == 1 and aps[0].efeito == "alerta" and aps[0].detalhe == "exame-doppler_direita"


def test_risco_indicou_internacao_ambulatorial_ou_uti_alerta():
    aps = [a for a in regras(caso(risco_indicou_uti=1)) if a.regra == "R20"]
    assert aps and aps[0].efeito == "alerta" and "internação ambulatorial ou UTI" in aps[0].mensagem
    assert aps[0].clausula == "cl. 4.3.4.1.14"


def test_regras_do_hueb_desligadas_no_vascular():
    for r in ("R09", "R11", "R12", "R16", "R19"):
        assert not V.regra_ligada(r) and H.regra_ligada(r)
    # exame extra com exame prévio recente: no HUEB seria R19; no vascular, não
    extra = [{"id": 1, "tipo": "exame", "qtd": 1, "valor_cobrado": 50.0, "tem_justificativa": 1,
              "data_exame_previo": "2026-09-01", "data_exame": "2026-09-08"}]
    assert "R19" not in {a.regra for a in regras(caso(extras=extra, valor_cobrado=3442.81))}


def test_exame_complementar_sem_justificativa_glosa():
    extra = [{"id": 1, "tipo": "exame", "qtd": 1, "valor_cobrado": 50.0, "tem_justificativa": 0}]
    aps = [a for a in regras(caso(extras=extra)) if a.regra == "R18"]
    assert aps and aps[0].mensagem.startswith("Exame complementar")


# ------------------------------------------------------------------ IMR 3: faixa de 85%
def _casos_imr(faltando_doppler: int, faltando_oci: int, n: int = 20):
    out = []
    for i in range(n):
        docs = {}
        if i < faltando_doppler:
            docs.update({"doppler_direita": {"status": "ausente"}, "doppler_esquerda": {"status": "ausente"}})
        if faltando_doppler <= i < faltando_doppler + faltando_oci:
            docs["risco_cirurgico"] = {"status": "ausente"}
        out.append(caso(docs=docs))
    return out


def test_imr3_85_por_cento_exato_e_parcialmente_conforme():
    r = imr.calcular(_casos_imr(10, 1), 1000.0, 0, V)      # 119 de 140 = 85,00%
    i3 = r.indicadores[2]
    assert i3.resultado == pytest.approx(85.0) and i3.desconto == pytest.approx(0.01)


def test_imr3_abaixo_de_85_e_totalmente_inconforme():
    r = imr.calcular(_casos_imr(10, 2), 1000.0, 0, V)      # 118 de 140 = 84,29% (no HUEB seria 1%)
    assert r.indicadores[2].desconto == pytest.approx(0.02)
    assert H.imr[3]["faixa_intermediaria_minimo"] == 79 and not H.imr[3].get("faixa_intermediaria_inclui_minimo")


# ------------------------------------------------------------------ observação
def test_observacao_unilateral_e_doppler():
    c = caso(corr={"lateralidade": "direita"}, docs={"doppler_esquerda": {"status": "ausente"}})
    aps = regras(c)
    texto = observacao.gerar(c, aps, {}, V)
    assert "laudo do Doppler da perna direita" in texto
    assert "R$ 2.089,40" in texto and "R$ 115,61" in texto


def test_observacao_fora_da_competencia():
    c = caso(datas={"descricao_cirurgica": "2026-08-31"}, data_admissao="2026-08-31", data_alta="2026-09-01")
    texto = observacao.gerar(c, regras(c), {}, V)
    assert texto.startswith("- Envio fora da competência: cirurgia realizada em 31/08/2026")
    assert "R$ 3.442,81" in texto


def test_observacao_lista_cada_documento_geral():
    c = caso(docs={"apac_risco": {"status": "ausente"},
                   "tcle": {"status": "irregular", "motivo_irregularidade": "sem assinatura"}})
    linhas = observacao.gerar(c, regras(c), {}, V).splitlines()
    assert "- Folha de rosto do SISREG: recebida." in linhas
    assert "- Espelho da AIH: recebido." in linhas
    assert "- APAC do risco cirúrgico: não recebida." in linhas
    assert "- TCLE: irregular (sem assinatura)." in linhas
    assert not any("Declaração de óbito" in l for l in linhas)       # sem óbito, não entra
    assert not any("Relatório de internação" in l for l in linhas)   # saiu do checklist


def test_observacao_traz_alertas_de_prazo_aceitos():
    c = caso(data_consulta_pos_1="2026-10-09", data_autorizacao="2026-07-01", risco_indicou_uti=1,
             datas={"doppler_direita": "2026-09-05"})
    texto = observacao.gerar(c, regras(c), {}, V)
    assert "- Consulta pós-operatória realizada 31 dias após a cirurgia, fora do prazo do contrato (30 dias)." in texto
    assert "- 1ª consulta realizada 50 dias após a autorização do SISREG, acima do prazo do contrato (15 dias)." in texto
    assert ("- O laudo do Doppler da perna direita foi emitido 16 dias após a 1ª consulta, acima do prazo do contrato "
            "(15 dias).") in texto
    assert "- O risco cirúrgico indicou internação ambulatorial ou UTI." in texto


def test_alerta_glosado_nao_repete_como_informativo():
    c = caso(data_consulta_pos_1="2026-10-09")
    aps = regras(c)
    r13 = next(a for a in aps if a.regra == "R13")
    texto = observacao.gerar(c, aps, {r13.chave: {"decisao": "glosar", "valor_final": 100.0}}, V)
    assert "fora do prazo do contrato" not in texto and "R$ 100,00" in texto


def test_sem_campo_de_encaminhamento_prazo_conta_da_autorizacao():
    assert "relatorio_internacao" not in V.documentos and "relatorio_internacao" not in H.documentos
    aps = [a for a in regras(caso(data_autorizacao="2026-08-01")) if a.regra == "R15"]   # 19 dias até a consulta
    assert aps and "autorização do SISREG" in aps[0].mensagem


# ------------------------------------------------------------------ importação no formato do HC Ceilândia
def test_le_a_planilha_de_entrada_do_vascular(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["HOSPITAL DAS CLÍNICAS E PRONTO SOCORRO DE FRATURAS"])
    ws.append(["CIRURGIA VASCULAR CONTRATO Nº 0550522025 - SETEMBRO 2026"])
    ws.append(["Nº", "NOME PACIENTE", "CÓDIGO SIGTAP", "Nº da Chave SISREG", "Nº da AIH",
               "Data Consulta Médica pré-cirúrgica", "Data de Admissão", "Data da Alta",
               "Data da Consulta Pós Operatória", "Procedimento", "Valor do Procedimento"])
    ws.append([1, "PACIENTE FICTICIO", "04.06.02.056-6", 12345, "532650000000-1", "20/08/2026", "08/09/2026",
               "09/09/2026", None, "TRATAMENTO CIRÚRGICO DE VARIZES BILATERAL", "3.442,81"])
    ws.append([None, None, None, None, None, None, None, None, None, "TOTAL GERAL:", "R$ 3.442,81"])
    arq = tmp_path / "entrada.xlsx"
    wb.save(arq)
    lido = ler_planilha(str(arq))
    assert (lido.cabecalho.contrato, lido.cabecalho.rotulo) == ("055052/2025", "09/2026")
    assert not lido.avisos
    l = lido.linhas[0]
    assert l["nome"] == "PACIENTE FICTICIO" and l["valor"] == pytest.approx(3442.81)
    assert l["data_consulta_pre"] == date(2026, 8, 20) and l["data_consulta_pos_1"] is None
    assert lido.total_declarado == pytest.approx(3442.81)
    assert V.pacote_por_sigtap(l["sigtap"]) is PAC
