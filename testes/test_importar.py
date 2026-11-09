"""Seção 8.1: a entrada 08/2026 importa 83 pacientes e total R$ 393.761,51."""
from datetime import date
from pathlib import Path

import pytest

from nucleo import banco, servico
from nucleo.importar import (conferir_total, gravar, inferir_cobrados, itens_declarados, ler_planilha,
                             validar_linhas)
from nucleo.parametros import carregar

P = carregar()
EXEMPLO = Path(__file__).resolve().parent.parent / "exemplos" / "entrada_exemplo_08-2026.xlsx"


@pytest.fixture(scope="module")
def leitura():
    if not EXEMPLO.exists():
        import subprocess, sys
        subprocess.run([sys.executable, str(EXEMPLO.parent.parent / "scripts" / "gerar_exemplo.py")], check=True)
    return ler_planilha(str(EXEMPLO))


def test_cabecalho(leitura):
    assert leitura.cabecalho.rotulo == "08/2026"
    assert leitura.cabecalho.contrato == "055041/2025"


def test_83_pacientes_e_total(leitura):
    assert len(leitura.linhas) == 83
    por_pacote = {}
    for l in leitura.linhas:
        pid = P.pacote_por_sigtap(l["sigtap"]).id
        por_pacote[pid] = por_pacote.get(pid, 0) + 1
    assert por_pacote == {3: 39, 2: 29, 1: 15}
    soma, ok = conferir_total(leitura.linhas, leitura.total_declarado)
    assert soma == pytest.approx(393761.51, abs=0.001) and ok


def test_validacao_aponta_erros():
    linhas = [
        {"nome": "A", "sigtap": "99.99.99.999-9", "chave_sisreg": "1", "aih": "1", "data_consulta_pre": date(2026, 8, 1),
         "data_admissao": date(2026, 8, 5), "data_alta": date(2026, 8, 3), "valor": 10.0},
        {"nome": "B", "sigtap": "04.09.04.024-0", "chave_sisreg": "1", "aih": "2", "data_consulta_pre": date(2026, 8, 1),
         "data_admissao": date(2026, 8, 5), "data_alta": date(2026, 8, 5), "valor": 1213.11},
    ]
    prob = validar_linhas(linhas, P, hoje=date(2026, 11, 6))
    msgs0 = " ".join(m for _, m in prob[0])
    assert "SIGTAP fora do contrato" in msgs0 and "Alta antes da admissão" in msgs0
    assert any("repetida" in m for _, m in prob[1])


def test_itens_declarados_vasectomia():
    pac = P.pacotes[3]
    decl = itens_declarados("Foi cobrado consulta pre cirurgica e procedimento", pac)
    assert decl == {"03.01.01.007-2": 1, "04.09.04.024-0": 1}
    # valor cheio = todos os itens (dúvida 10)
    assert inferir_cobrados(1213.11, "Foi cobrado consulta pre cirurgica e procedimento", pac, date(2026, 8, 1)) == \
        {"03.01.01.007-2": 3, "04.09.04.024-0": 1, "02.02.09.026-4": 1}
    # valor menor (jul/26: 1.008,31) = o que a observação declara
    assert inferir_cobrados(1008.31, "Foi cobrado consulta pre cirurgica e procedimento", pac, date(2026, 8, 1)) == decl


def test_gravar(leitura):
    conn = banco.conectar(":memory:")
    banco.sincronizar_parametros(conn, P)
    cid = gravar(conn, leitura.cabecalho, leitura.linhas, P, "x.xlsx", leitura.total_declarado)
    ats = servico.atendimentos(conn, cid)
    assert len(ats) == 83
    assert [a["nome"] for a in ats] == sorted(a["nome"] for a in ats)


def test_aih_repetida_no_arquivo_e_alerta():
    base = {"nome": "A", "sigtap": "04.09.04.024-0", "aih": "999", "data_consulta_pre": date(2026, 8, 1),
            "data_admissao": date(2026, 8, 5), "data_alta": date(2026, 8, 5), "valor": 1213.11}
    prob = validar_linhas([{**base, "chave_sisreg": "1"}, {**base, "nome": "B", "chave_sisreg": "2"}], P,
                          hoje=date(2026, 11, 6))
    assert not prob[0] and any("AIH repetida (linha 1)" in m for n, m in prob[1] if n == "alerta")


def test_valor_em_duas_colunas_como_no_pdf_convertido(tmp_path):
    """Entrada 07/2026: 'VALOR DO PROCEDIMENTO' mesclado em K:L, com 'R$' em K e o número em L."""
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws["A1"] = "055041/2025 - 07/2026"
    ws.append(["N°", "NOME DO PACIENTE", "CODIGO SIGTAP", "N° DA CHAVE SISREG", "N° DA AIH",
               "DATA CONSULTA MÉDICA PRE CIRURGICA", "DATA DE ADMISSÃO", "DATA DA ALTA",
               "DATA DA CONSULTA PÓS OPERATORIA", "PROCEDIMENTO", "VALOR DO PROCEDIMENTO", None, "OBSERVAÇÃO"])
    ws.merge_cells("K2:L2")
    ws.append([1, "FULANO", "04.09.04.024-0", 58513, "5326-4", date(2026, 7, 18), date(2026, 7, 18), None, None,
               "VASECTOMIA", "R$", 1008.31, "Foi cobrado consulta pre cirurgica e procedimento."])
    ws.append([None] * 10 + ["R$", 1008.31, None])
    arq = tmp_path / "jul.xlsx"
    wb.save(arq)
    l = ler_planilha(str(arq))
    assert l.linhas[0]["valor"] == 1008.31 and l.total_declarado == 1008.31
    prob = validar_linhas(l.linhas, P, hoje=date(2026, 11, 9))
    assert not [m for n, m in prob[0] if n == "erro"]          # alta vazia é alerta, não trava
    assert any("alta vazia" in m for n, m in prob[0] if n == "alerta")
