"""Texto da coluna OBSERVAÇÕES (plano 4.6, M7)."""
import re
from pathlib import Path

from nucleo import observacao
from nucleo.parametros import carregar
from testes.test_regras import caso, regras

P = carregar()
RAIZ = Path(__file__).resolve().parent.parent


def texto(c, decisoes=None):
    aps = regras(c)
    return observacao.gerar(c, aps, decisoes or {}, P), aps


def glosar(ap, valor, justificativa="x"):
    return {ap.chave: {"decisao": "glosar", "valor_final": valor, "orfa": 0, "desatualizada": 0,
                       "justificativa": justificativa}}


def test_toda_decisao_glosar_gera_frase_com_o_valor():
    # alerta "itens não somam o cobrado" (R08 soma_itens) glosado pelo auditor: não tinha frase
    c = caso(3, cobrados={"03.01.01.007-2": 2, "04.09.04.024-0": 1, "02.02.09.026-4": 1})
    _, aps = texto(c)
    alerta = next(a for a in aps if a.regra == "R08" and a.detalhe == "soma_itens")
    t, _ = texto(c, glosar(alerta, 50.0))
    assert "R$ 50,00" in t


def test_alerta_glosado_usa_frase_generica():
    c = caso(2, data_alta="2026-08-11")                 # internação curta
    _, aps = texto(c)
    r16 = next(a for a in aps if a.regra == "R16")
    t, _ = texto(c, glosar(r16, 300.0))
    assert "R$ 300,00" in t and "Internação" in t


def test_nomes_dos_documentos_vem_do_yaml_com_genero():
    nomes = P.frases["nomes_documentos"]
    t, _ = texto(caso(2, docs={"anatomopatologico": {"status": "ausente"}}))
    assert f"Não foi encaminhado {nomes['anatomopatologico']['texto']}" in t        # masculino
    t, _ = texto(caso(1, docs={"pre_anestesica": {"status": "ausente"}}))
    assert f"Não foi encaminhada {nomes['pre_anestesica']['texto']}" in t           # feminino
    # o mesmo nome na lista "A Contratada encaminhou..." e na frase de glosa
    t, _ = texto(caso(1))
    assert nomes["pre_anestesica"]["texto"] in t


def test_varios_itens_com_masculino_usa_plural_masculino():
    t, _ = texto(caso(2, docs={"anatomopatologico": {"status": "ausente"}, "consulta_pos_2": {"status": "ausente"}}))
    assert "Não foram encaminhados" in t


def test_nao_ha_dicionario_de_nomes_duplicado_no_codigo():
    assert not hasattr(observacao, "FALTANTES")


def test_toda_frase_do_yaml_e_usada():
    fonte = (RAIZ / "nucleo" / "observacao.py").read_text(encoding="utf-8")
    sem_uso = [k for k in P.frases if k not in ("nomes_documentos", "variantes_encaminhou")
               and not re.search(rf'["\']{k}["\']', fonte)]
    assert sem_uso == []


def test_texto_final_manual_desatualizado():
    rasc = "- texto A"
    at = {"observacao_final": "meu texto", "observacao_rascunho": rasc, "observacao_base": observacao.assinatura(rasc)}
    assert not observacao.texto_final_desatualizado(at)
    at["observacao_rascunho"] = "- texto B"          # nova decisão mudou o rascunho
    assert observacao.texto_final_desatualizado(at)
    at["observacao_final"] = None                     # usando o rascunho automático: nunca desatualiza
    assert not observacao.texto_final_desatualizado(at)


def test_mensagem_escapa_texto_digitado_e_mantem_negrito():
    import ui_comum
    saida = ui_comum._seguro("<b>Chave</b> <script>alert(1)</script> <img src=x onerror=y>")
    assert "<b>Chave</b>" in saida
    assert "<script>" not in saida and "<img" not in saida and "&lt;script&gt;" in saida
