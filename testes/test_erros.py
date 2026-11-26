"""Erros na tela sem detalhes internos (revisão v6, 0.3)."""
from pathlib import Path

from nucleo import banco, erros
from nucleo.acesso import AcessoNegado
from nucleo.servico import CompetenciaFechada


def test_erros_esperados_viram_mensagem_propria():
    assert "Competência fechada" in erros.mensagem_esperada(CompetenciaFechada("A competência 07/2026 está fechada."))
    assert "Acesso negado" in erros.mensagem_esperada(AcessoNegado("Você não tem permissão."))
    assert "bancos de dados" in erros.mensagem_esperada(banco.ContratoErrado("Este banco é do contrato X"))


def test_erro_inesperado_nao_tem_mensagem_propria():
    assert erros.mensagem_esperada(ZeroDivisionError("x")) is None


def test_detalhe_vai_para_o_log_e_nao_para_a_tela(tmp_path):
    try:
        raise KeyError("dado_de_paciente_JOSE_DA_SILVA")
    except KeyError as e:
        codigo = erros.registrar_erro(e, tmp_path)
    log = (tmp_path / "erros.log").read_text(encoding="utf-8")
    assert f"===== {codigo} =====" in log and "Traceback" in log and "JOSE_DA_SILVA" in log
    assert len(codigo) == len("20261126-151500") and "JOSE" not in codigo


def test_log_fica_fora_do_repositorio():
    raiz_projeto = Path(__file__).resolve().parent.parent
    assert raiz_projeto not in erros.pasta_logs().resolve().parents


def test_falha_ao_gravar_o_log_nao_quebra(tmp_path):
    arquivo = tmp_path / "nao_e_pasta"
    arquivo.write_text("x")
    assert erros.registrar_erro(ValueError("x"), arquivo)   # devolve o código mesmo sem conseguir gravar
