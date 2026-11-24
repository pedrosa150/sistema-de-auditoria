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


# ---- M4: preço vigente (plano 3.3)
def _item(*precos):
    from nucleo.parametros import Item, Preco
    return Item("x", "x", 1, tuple(Preco(v, date.fromisoformat(i), date.fromisoformat(f) if f else None)
                                   for v, i, f in precos), (), "")


def test_sem_preco_vigente_usa_o_mais_recente_ja_iniciado():
    it = _item((90.0, "2024-01-01", "2024-12-31"), (100.0, "2025-01-01", "2025-12-31"), (110.0, "2027-01-01", None))
    assert it.valor(date(2026, 6, 1)) == 100.0          # buraco entre 2025 e 2027: vale o último que começou
    assert not it.tem_preco_vigente(date(2026, 6, 1))
    assert it.tem_preco_vigente(date(2027, 2, 1))


def test_competencia_anterior_ao_primeiro_preco_usa_o_primeiro():
    it = _item((100.0, "2025-01-01", None))
    assert it.valor(date(2024, 6, 1)) == 100.0 and not it.tem_preco_vigente(date(2024, 6, 1))


def test_pacote_lista_itens_sem_preco_vigente():
    assert P.pacotes[3].itens_sem_preco_vigente(date(2026, 8, 1)) == []
    assert [i.sigtap for i in P.pacotes[3].itens_sem_preco_vigente(date(2024, 6, 1))] == \
        [i.sigtap for i in P.pacotes[3].itens]


def test_importacao_compara_com_o_preco_da_competencia():
    import dataclasses
    from nucleo.importar import validar_linhas
    from nucleo.parametros import Preco
    pac = P.pacotes[3]
    consulta = pac.itens[0]
    reaj = dataclasses.replace(consulta, precos=(dataclasses.replace(consulta.precos[0], fim=date(2026, 12, 31)),
                                                 Preco(110.0, date(2027, 1, 1))))
    P2 = dataclasses.replace(P, pacotes={**P.pacotes, 3: dataclasses.replace(pac, itens=(reaj,) + pac.itens[1:])})
    linha = {"nome": "A", "sigtap": pac.sigtap_principal, "chave_sisreg": "1", "aih": "1",
             "data_consulta_pre": date(2027, 1, 2), "data_admissao": date(2027, 1, 5), "data_alta": date(2027, 1, 5),
             "valor": 1243.11}   # 3 consultas a R$ 110 em 2027
    msgs = [m for _, m in validar_linhas([linha], P2, hoje=date(2027, 3, 1), data_ref=date(2027, 1, 1))[0]]
    assert not any("Valor diferente" in m for m in msgs)


def test_carregar_de_outra_pasta_nao_muda_o_padrao(tmp_path):
    import shutil
    from nucleo import parametros
    for f in parametros.pasta_contrato(parametros.CONTRATO_PADRAO).glob("*.yaml"):
        shutil.copy(f, tmp_path / f.name)
    antes = parametros.PASTA_PARAMETROS
    assert carregar(tmp_path).pacotes[3].valor_total == pytest.approx(1213.11)
    assert parametros.PASTA_PARAMETROS == antes
