"""Contrato 055050/2025 — Hospital Lago Sul S/A, Cirurgia Vascular (docs/plano_contrato_vascular_lagosul.md).

Mesmo Edital 04/2025 e mesmo texto do 055052/2025 (HC Ceilândia): as regras são as mesmas e já estão testadas em
testes/test_vascular.py. Aqui: o que é próprio deste contrato (cabeçalho, quantidade, valor, preços, banco), um caso de
cada regra que muda valor e o formato da planilha de entrada do Lago Sul (dados fictícios).
"""
from datetime import date

import openpyxl
import pytest

from nucleo import banco, imr
from nucleo.calculo import consolidar, montar_caso
from nucleo.importar import ler_competencia_sozinha, ler_contrato_competencia, ler_contrato_sozinho, ler_planilha
from nucleo.parametros import carregar, contratos_disponiveis
from nucleo.regras import Contexto, aplicar_regras
from nucleo.servico import decisoes_propostas

V = carregar("055050-2025")
HC = carregar("055052-2025")
PAC = V.pacotes[1]
HOJE = date(2026, 11, 25)
REF = date(2026, 8, 1)


def caso(docs=None, cobrados=None, lado=None, **campos):
    d = {doc.id: {"status": "presente"} for doc in V.documentos_do_pacote(1)}
    d["declaracao_obito"] = {"status": "nao_se_aplica"}
    d["descricao_cirurgica"]["data_documento"] = "2026-08-20"
    for k, v in (docs or {}).items():
        d[k] = {**d.get(k, {}), **v}
    at = {"id": 1, "nome": "PACIENTE FICTICIA", "chave_sisreg": "123", "aih_planilha": "999", "valor_cobrado": 3442.81,
          "data_autorizacao": "2026-07-25", "data_consulta_pre": "2026-08-05", "data_admissao": "2026-08-20",
          "data_alta": "2026-08-20", "data_consulta_pos_1": "2026-09-02", "risco_cardiologista": 1,
          "status": "conferido", "correcoes": {"lateralidade": lado} if lado else {}}
    at.update(campos)
    cob = cobrados if cobrados is not None else {i.sigtap: i.qtd_prevista for i in PAC.itens}
    return montar_caso(at, PAC, d, cob, [], REF)


def regras(c):
    return aplicar_regras(c, Contexto(V, HOJE, []))


def proposta(c):
    return consolidar(c, decisoes_propostas([a.__dict__ | {"chave": a.chave} for a in regras(c)]))


# ------------------------------------------------------------------ parâmetros (cl. 3.1 e 5.1)
def test_contrato_cadastrado_com_nome_proprio():
    assert "055050-2025" in contratos_disponiveis()
    assert V.contrato["numero"] == "055050/2025" and V.contrato["hospital"] == "HOSPITAL LAGO SUL S/A"
    assert V.contrato["hospital_curto"] == "Lago Sul - Vascular" and V.contrato["prefixo_arquivos"] == "LagoSul-Vascular"
    assert V.contrato["linha_edital"] == "Edital de Credenciamento nº 04/2025 - Contrato Nº 055050/2025"


def test_pacote_e_valor_do_contrato():
    assert PAC.valor_contratual(REF) == pytest.approx(3442.81) == PAC.valor_total
    assert PAC.qtd_anual == 600 and PAC.qtd_itens == 7
    anual = round(PAC.valor_total * PAC.qtd_anual, 2)
    assert anual == pytest.approx(2065686.00)
    assert round(anual + round(anual * 0.10, 2), 2) == pytest.approx(V.contrato["valor_total_cl_5_1"]) == 2272254.60


def test_precos_desde_a_ultima_assinatura():
    assert {p.inicio for it in PAC.itens for p in it.precos} == {date(2025, 8, 18)}


def test_regras_iguais_as_do_hc_ceilandia():
    assert V.prazos == HC.prazos and V.regras == HC.regras and V.imr == HC.imr
    assert [d.id for d in V.documentos.values()] == [d.id for d in HC.documentos.values()]
    assert PAC.variante_unilateral == HC.pacotes[1].variante_unilateral


def test_banco_proprio():
    outros = {banco.caminho_contrato(c) for c in ("055041-2025", "055047-2025", "055052-2025", "058167-2026")}
    assert banco.caminho_contrato("055050-2025") not in outros


# ------------------------------------------------------------------ regras que mudam valor
def test_caso_limpo_sem_apontamento():
    assert regras(caso()) == []


def test_doppler_cobrado_sem_comprovante_glosa_231_22():
    c = caso(docs={"doppler_direita": {"status": "ausente"}, "doppler_esquerda": {"status": "ausente"}})
    assert proposta(c).glosa == pytest.approx(231.22)


def test_doppler_e_consulta_pos_sem_comprovante_glosa_331_22():
    c = caso(docs={"doppler_direita": {"status": "ausente"}, "doppler_esquerda": {"status": "ausente"},
                   "consulta_pos_1": {"status": "ausente"}})
    assert proposta(c).glosa == pytest.approx(331.22)


def test_unilateral_glosa_2089_40():
    assert proposta(caso(lado="esquerda")).glosa == pytest.approx(2089.40)


def test_consulta_pre_depois_da_cirurgia_glosa_a_consulta():
    c = caso(data_consulta_pre="2026-08-22", docs={"anamnese_pre": {"data_documento": "2026-08-22"}})
    assert [a.regra for a in regras(c) if a.efeito == "glosa_item"] == ["R14"]


def test_aih_repetida_so_avisa_nos_dois_pacientes():
    """Pedro, 25/11/2026: AIH repetida = aviso no paciente (R04), regra geral, sem glosa."""
    hist = [{"id": 1, "nome": "PACIENTE UM", "chave_sisreg": "111", "aih_planilha": "5326500000001", "rotulo": "08/2026"},
            {"id": 2, "nome": "PACIENTE DOIS", "chave_sisreg": "222", "aih_planilha": "5326500000001", "rotulo": "08/2026"}]
    for este, outro in ((hist[0], hist[1]), (hist[1], hist[0])):
        c = caso(id=este["id"], chave_sisreg=este["chave_sisreg"], aih_planilha=este["aih_planilha"])
        aps = aplicar_regras(c, Contexto(V, HOJE, hist))
        r04 = [a for a in aps if a.regra == "R04"]
        assert [(a.efeito, a.mensagem) for a in r04] == [
            ("alerta", f"Mesma AIH 5326500000001 em {outro['nome']} (competência 08/2026).")]
        assert consolidar(c, decisoes_propostas([a.__dict__ | {"chave": a.chave} for a in aps])).glosa == 0


def test_imr3_abaixo_de_85_desconta_2():
    sem_doppler = caso(docs={"doppler_direita": {"status": "ausente"}, "doppler_esquerda": {"status": "ausente"}})
    r = imr.calcular([sem_doppler] * 4 + [caso()] * 3, 10000.0, 0, V).indicadores[2]
    assert (r.numerador, r.denominador, r.desconto) == (41, 49, 0.02)


# ------------------------------------------------------------------ planilha de entrada no formato do Lago Sul
def test_cabecalho_com_hifen_e_competencia_em_linha_propria():
    assert ler_contrato_sozinho("CONTRATO:  Nº 055050-2025") == "055050/2025"
    assert ler_competencia_sozinha("08/2026") == (8, 2026)
    assert ler_competencia_sozinha("13/2026") is None and ler_competencia_sozinha("Total 08/2026 itens") is None
    assert ler_contrato_competencia("055050-2025 - 08/2026") == ("055050/2025", 8, 2026)
    # os formatos de antes continuam iguais
    assert ler_contrato_competencia("055041/2025 - 08/2026") == ("055041/2025", 8, 2026)
    assert ler_contrato_competencia("CIRURGIA VASCULAR CONTRATO Nº 0550522025 - SETEMBRO 2026") == ("055052/2025", 9, 2026)


def test_planilha_do_lago_sul(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["HOSPITAL DAHER LAGO SUL"])
    ws.append(["CONTRATO:  Nº 055050-2025"])
    ws.append(["08/2026"])
    ws.append(["Nº", "NOME PACIENTE", "Código SIGTAP", "Chave", "N ºAIH", "Admissão", "Data da Alta",
               "Data Consulta Pré- Cirurgica", "Data Consulta Pós- Cirurgica", "PROCEDIMENTO", "VALOR DO PROCEDIMENTO"])
    ws.append([1, "PACIENTE FICTICIA UM", "04.06.02.056-6", 11111, "5326500000001", "20/08/2026", "20/08/2026",
               "05/08/2026", "02/09/2026", "TRATAMENTO DE VARIZES  / 3 Consultas", "R$ 3.442,81"])
    ws.append([None, None, None, None, None, None, None, None, None, "TOTAL", "R$ 3.442,81"])
    arq = tmp_path / "entrada.xlsx"
    wb.save(arq)
    l = ler_planilha(str(arq))
    assert (l.cabecalho.contrato, l.cabecalho.rotulo) == ("055050/2025", "08/2026") and not l.avisos
    li = l.linhas[0]
    assert (li["chave_sisreg"], li["aih"], li["valor"]) == ("11111", "5326500000001", 3442.81)
    assert (li["data_consulta_pre"], li["data_admissao"], li["data_consulta_pos_1"]) == (
        date(2026, 8, 5), date(2026, 8, 20), date(2026, 9, 2))
    assert V.pacote_por_sigtap(li["sigtap"]) is PAC and l.total_declarado == pytest.approx(3442.81)


def test_texto_no_lugar_da_data_so_avisa_e_grava_vazio(tmp_path):
    """Pedro, 25/11/2026: "Sem consulta pos" na coluna de data detecta a inconsistência sem travar o auditor.
    Texto com números que não forma data continua erro (pode ser data de verdade digitada errado)."""
    from nucleo.importar import gravar, validar_linhas
    linha = {"nome": "PACIENTE FICTICIA", "sigtap": "04.06.02.056-6", "chave_sisreg": "1", "aih": "2",
             "data_consulta_pre": "05/08/2026", "data_admissao": "20/08/2026", "data_alta": "20/08/2026",
             "data_consulta_pos_1": "Sem consulta pos", "procedimento": "VARIZES", "valor": 3442.81,
             "observacao": None}
    probs = validar_linhas([linha], V, hoje=HOJE, data_ref=REF)[0]
    assert ("alerta", "Data de consulta pós com texto no lugar da data: 'Sem consulta pos' (será gravada vazia; "
                      "confira no prontuário)") in probs
    assert not [m for n, m in probs if n == "erro"]
    assert [n for n, m in validar_linhas([linha | {"data_consulta_pos_1": "31/02/2026"}], V, hoje=HOJE,
                                         data_ref=REF)[0] if "inválida" in m] == ["erro"]
    conn = banco.conectar(tmp_path / "x.db", "055050-2025")
    banco.sincronizar_parametros(conn, V)
    from nucleo.importar import Cabecalho
    gravar(conn, Cabecalho("055050/2025", "08/2026", 8, 2026, "X"), [linha], V, "x.xlsx", 3442.81, None, None, 0)
    assert conn.execute("SELECT data_consulta_pos_1 FROM atendimento").fetchone()[0] is None
