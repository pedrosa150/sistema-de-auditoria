"""Seção 3: os itens de cada pacote somam o valor da cl. 5.1."""
from datetime import date

import pytest

from nucleo.parametros import carregar

P = carregar()


@pytest.mark.parametrize("pid,valor,qtd_itens", [(1, 8459.84, 6), (2, 7570.78, 7), (3, 1213.11, 5)])
def test_soma_dos_itens_bate_com_o_pacote(pid, valor, qtd_itens):
    pac = P.pacotes[pid]
    assert pac.valor_contratual(date(2026, 8, 1)) == pytest.approx(valor, abs=0.001)
    assert pac.valor_total == pytest.approx(valor, abs=0.001)
    assert pac.qtd_itens == qtd_itens


def test_total_anual_dos_pacotes():
    # Σ qtd anual × valor = 4.557.697,45. O planejamento cita 5.013.467,20 (cl. 5.1),
    # que é exatamente 10% maior — ver dúvida 25 no README.
    soma = sum(p.qtd_anual * p.valor_total for p in P.pacotes.values())
    assert round(soma, 2) == pytest.approx(4557697.45, abs=0.01)
    assert round(soma * 1.10, 2) == pytest.approx(P.contrato["valor_total_cl_5_1"], abs=0.01)


def test_vasectomia_nao_tem_oci():
    assert not P.pacotes[3].tem_oci
    assert P.pacotes[3].item("09.02.01.001-8") is None


def test_todo_item_tem_documento_que_comprova():
    for pac in P.pacotes.values():
        for it in pac.itens:
            assert len(it.documentos) == it.qtd_prevista, (pac.id, it.sigtap)
            for d in it.documentos:
                assert d in P.documentos and pac.id in P.documentos[d].pacotes


def test_preco_com_vigencia():
    from nucleo.parametros import Item, Preco
    it = Item("x", "x", 1, (Preco(100.0, date(2025, 1, 1), date(2026, 12, 31)), Preco(110.0, date(2027, 1, 1))), (), "")
    assert it.valor(date(2026, 8, 1)) == 100.0
    assert it.valor(date(2027, 2, 1)) == 110.0
