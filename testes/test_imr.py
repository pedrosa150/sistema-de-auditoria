"""Seção 5: IMR em percentual (sem o erro fração × percentual)."""
from datetime import date

import pytest

from nucleo.imr import calcular
from nucleo.parametros import carregar
from testes.test_regras import caso

P = carregar()


def test_indicador_2_dispara_com_uma_reclamacao_em_15():
    casos = [caso(3) for _ in range(15)]
    r = calcular(casos, 10000.0, reclamacoes=1, p=P)
    i2 = r.indicadores[1]
    assert i2.resultado == pytest.approx(6.67) and not i2.conforme and i2.desconto == 0.03


def test_indicador_3_faixas():
    # Agosto/26: 357 de 630 = 56,7% -> 2%
    ok = calcular([caso(3)], 1000.0, 0, P).indicadores[2]
    assert ok.resultado == 100 and ok.desconto == 0
    c = caso(3, docs={"espermograma": {"status": "ausente"}})
    i3 = calcular([c] * 10, 1000.0, 0, P).indicadores[2]
    assert i3.resultado == pytest.approx(80.0) and i3.desconto == 0.01
    c2 = caso(3, docs={"espermograma": {"status": "ausente"}, "consulta_pos_1": {"status": "ausente"}})
    assert calcular([c2], 1000.0, 0, P).indicadores[2].desconto == 0.02


def test_indicador_1_e_arredondamento():
    c = caso(3, data_consulta_pre="2026-06-01", data_admissao="2026-08-10", data_alta="2026-08-10")
    r = calcular([c], 369524.45, 0, P)
    assert not r.indicadores[0].conforme
    assert r.percentual == pytest.approx(0.04)
    assert r.desconto == pytest.approx(14780.98)
    assert r.a_pagar == pytest.approx(369524.45 - 14780.98)


def test_desconto_agosto_26():
    # 2% sobre 369.524,45 = 7.390,49 (valor da planilha Agosto/26)
    assert round(369524.45 * 0.02, 2) == pytest.approx(7390.49)


def test_indicador_4():
    cs = [caso(3, houve_complicacao=1)] + [caso(3) for _ in range(5)]
    i4 = calcular(cs, 1000.0, 0, P).indicadores[3]
    assert i4.resultado == pytest.approx(16.67) and i4.desconto == 0.05
