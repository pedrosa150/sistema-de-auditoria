"""Gabarito Julho/26 (plano geral, etapa 2.2).

Compara o sistema com o retrato da competência auditada pelo Pedro, centavo a centavo:
revalida uma cópia do banco do retrato com as regras atuais e confere apontamentos,
resultado por paciente, observação, totais, IMR e GACAC.

O retrato tem dados de saúde e fica fora do repositório. Aponte a pasta com a variável
FISCALIZACAO_GABARITO (a que contém retrato_07-2026.json e banco_07-2026.db). Sem ela, o teste é pulado.

Para listar as diferenças de forma legível:  python testes/test_gabarito.py <pasta do retrato>
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import banco, observacao, saida_gacac, servico   # noqa: E402
from nucleo.parametros import carregar   # noqa: E402

ROTULO = "07/2026"
BASE = ROTULO.replace("/", "-")
# Regras novas depois do retrato, com o efeito esperado em cada paciente (nº da ordem). Nenhum valor muda: o alerta é
# aceito, como o auditor faria, e a observação ganha só a linha do alerta aceito.
#   R29 (26/11/2026, Pedro: em todos os contratos): nº 30, consulta pré 13/02/2026 × autorização 03/07/2026.
ALERTAS_NOVOS_ACEITOS = {30: {"R29"}}
# Diferenças da revisão v6, 1.4 (data da cirurgia = descrição cirúrgica → admissão em R02, R13, R15 e IMR 1),
# APROVADAS PELO PEDRO em 26/11/2026 sobre o retrato v2. Nenhum valor de glosa muda. Cada item é (nº, trecho);
# None = total da competência. Todas precisam aparecer (se sumirem, algo mudou de novo) e nenhuma outra pode aparecer.
DIFERENCAS_APROVADAS = [
    (22, "apontamento deixou de existir R15||cir (Cirurgia 52 dias após a consulta pré"),   # pela descrição: ≤ 30
    (22, "orfas: 0 -> 1"),                                                                    # a decisão do R15 sobra
    (22, "observação mudou"),                                                                 # sai a linha do R15
    (30, "R15||cir mensagem: 'Cirurgia 146 dias após a consulta pré (limite 30: exames + cirurgia).' -> "
         "'Cirurgia 143 dias após a consulta pré"),
    (30, "observação mudou"),                                                                 # 146 → 143 dias
    (None, "TOTAL orfas: 0 -> 1"),
    (None, "IMR 1 numerador: 913 -> 864"),
    (None, "IMR 1 resultado: 20.29 -> 19.2"),                                                # tempo médio, sem desconto
]
CAMPOS_RESULTADO = ["total_cobrado", "glosa", "aprovado", "glosa_total", "glosa_qtd",
                    "realizados", "previstos", "pendentes", "bloqueios", "orfas"]


def _pasta() -> Path | None:
    v = os.environ.get("FISCALIZACAO_GABARITO")
    return Path(v) if v else None


def diferencas(pasta: Path) -> list[str]:
    """Revalida a cópia do banco do retrato com as regras atuais e devolve as diferenças."""
    retrato = json.loads((pasta / f"retrato_{BASE}.json").read_text(encoding="utf-8"))
    out: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        copia = Path(tmp) / "gabarito.db"
        shutil.copy2(pasta / f"banco_{BASE}.db", copia)
        conn = banco.conectar(copia)
        p = carregar()
        comp = banco.linha(conn, "SELECT * FROM competencia WHERE rotulo=? ORDER BY id DESC", (ROTULO,))
        cid = comp["id"]
        hist = servico._historico_efetivo(conn)
        linhas_extras: dict[int, list[str]] = {}
        antes_por_id = {e["atendimento"]["id"]: e for e in retrato["atendimentos"]}
        for a in servico.atendimentos(conn, cid):
            if a["status"] != "nao_iniciado":
                servico.validar_atendimento(conn, a["id"], p, hist)
            esperado = antes_por_id.get(a["id"])
            regras_novas = ALERTAS_NOVOS_ACEITOS.get(a["ordem"], set())
            chaves_antes = {x["chave"] for x in esperado["apontamentos"]} if esperado else set()
            for ap in servico.apontamentos(conn, a["id"]):
                if ap["chave"] not in chaves_antes and ap["regra"] in regras_novas and ap["efeito"] == "alerta":
                    servico.decidir(conn, a["id"], ap, "aceitar", p=p)
                    esperado["apontamentos"].append(ap)       # já conferido acima: não conta como diferença
                    linhas_extras.setdefault(a["id"], []).append(ap["regra"])
        linhas = servico.analise(conn, cid, p)
        por_id = {l.at["id"]: l for l in linhas}

        for esperado in retrato["atendimentos"]:
            at = esperado["atendimento"]
            rot = f"{at['ordem']}. {at['nome']}"
            l = por_id.get(at["id"])
            if l is None:
                out.append(f"{rot}: atendimento sumiu")
                continue
            aps_atuais = {a["chave"]: a for a in servico.apontamentos(conn, at["id"])}
            aps_antes = {a["chave"]: a for a in esperado["apontamentos"]}
            for chave in sorted(aps_antes.keys() - aps_atuais.keys()):
                out.append(f"{rot}: apontamento deixou de existir {chave} ({aps_antes[chave]['mensagem']})")
            for chave in sorted(aps_atuais.keys() - aps_antes.keys()):
                out.append(f"{rot}: apontamento novo {chave} ({aps_atuais[chave]['mensagem']})")
            novos_aceitos = ALERTAS_NOVOS_ACEITOS.get(at["ordem"], set()) - set(linhas_extras.get(at["id"], []))
            for regra in sorted(novos_aceitos):
                out.append(f"{rot}: alerta {regra} esperado e não encontrado")
            for chave in sorted(aps_antes.keys() & aps_atuais.keys()):
                for campo in ("efeito", "item_sigtap", "qtd", "valor_em_risco", "mensagem"):
                    if aps_antes[chave][campo] != aps_atuais[chave][campo]:
                        out.append(f"{rot}: {chave} {campo}: {aps_antes[chave][campo]!r} -> {aps_atuais[chave][campo]!r}")
            r = l.resultado
            atual = {"total_cobrado": r.total_cobrado, "glosa": r.glosa,
                     "aprovado": r.aprovado, "glosa_total": r.glosa_total, "glosa_qtd": r.glosa_qtd,
                     "realizados": l.realizados, "previstos": l.previstos,
                     "pendentes": l.pendentes, "bloqueios": l.bloqueios, "orfas": l.orfas}
            for campo in CAMPOS_RESULTADO:
                if esperado["resultado"][campo] != atual[campo]:
                    out.append(f"{rot}: {campo}: {esperado['resultado'][campo]!r} -> {atual[campo]!r}")
            obs_atual = l.observacao
            if "R29" in linhas_extras.get(at["id"], []):     # alerta aceito: a observação ganha uma linha
                linha_r29 = [x for x in obs_atual.splitlines() if "anterior à autorização do SISREG" in x]
                if len(linha_r29) != 1:
                    out.append(f"{rot}: observação sem a linha do alerta R29 aceito")
                obs_atual = "\n".join(x for x in obs_atual.splitlines() if x not in linha_r29)
            # Pedro, 04/12/2026: a observação lista também os itens do pacote não cobrados ("- Pré-anestésica: não
            # cobrada."). O retrato é anterior: só essas linhas, exatamente as calculadas para o paciente, são aceitas.
            nao_cobrados = observacao.linhas_itens_nao_cobrados(l.caso, p)
            linhas_obs = obs_atual.splitlines()
            if [x for x in linhas_obs if x in nao_cobrados] != nao_cobrados:
                out.append(f"{rot}: observação sem as linhas dos itens não cobrados {nao_cobrados!r}")
            obs_atual = "\n".join(x for x in linhas_obs if x not in nao_cobrados)
            if esperado["observacao"] != obs_atual:
                out.append(f"{rot}: observação mudou\n    antes: {esperado['observacao']!r}\n    agora: {l.observacao!r}")

        t = servico.totais(linhas, conn, cid)
        for campo, valor in retrato["totais"].items():
            if campo == "sobrestado":   # retratos antigos: o sobrestado saiu do sistema (dúvida 23)
                if valor:
                    out.append(f"TOTAL sobrestado era {valor!r} e não existe mais")
                continue
            if getattr(t, campo) != valor:
                out.append(f"TOTAL {campo}: {valor!r} -> {getattr(t, campo)!r}")
        imr = servico.calcular_imr(conn, cid, p, linhas)
        for campo in ("percentual", "desconto", "a_pagar"):
            if retrato["imr"][campo] != getattr(imr, campo):
                out.append(f"IMR {campo}: {retrato['imr'][campo]!r} -> {getattr(imr, campo)!r}")
        for antes, ind in zip(retrato["imr"]["indicadores"], imr.indicadores):
            for campo in ("numerador", "denominador", "resultado", "conforme", "desconto"):
                if antes[campo] != getattr(ind, campo):
                    out.append(f"IMR {ind.id} {campo}: {antes[campo]!r} -> {getattr(ind, campo)!r}")
        blocos = saida_gacac.montar(linhas, p, servico.data_ref(comp))
        atual_g = {(b.pacote_id, x.sigtap): x for b in blocos for x in b.linhas}
        for b in retrato["gacac"]:
            for x in b["linhas"]:
                y = atual_g.get((b["pacote"], x["sigtap"]))
                if y is None:
                    out.append(f"GACAC pacote {b['pacote']} {x['sigtap']}: linha sumiu")
                    continue
                for campo, valor in x.items():
                    if campo != "sigtap" and getattr(y, campo) != valor:
                        out.append(f"GACAC pacote {b['pacote']} {x['sigtap']} {campo}: {valor!r} -> {getattr(y, campo)!r}")
        conn.close()
    return out


@pytest.mark.skipif(_pasta() is None or not (_pasta() / f"retrato_{BASE}.json").exists(),
                    reason="retrato de Julho/26 não configurado (variável FISCALIZACAO_GABARITO)")
def test_gabarito_julho_2026():
    difs = diferencas(_pasta())

    def pendente(dif: str, ordem, trecho) -> bool:
        return (dif.startswith(f"{ordem}. ") if ordem is not None else not dif[:1].isdigit()) and trecho in dif

    faltando = [(o, tr) for o, tr in DIFERENCAS_APROVADAS if not any(pendente(d, o, tr) for d in difs)]
    outras = [d for d in difs if not any(pendente(d, o, tr) for o, tr in DIFERENCAS_APROVADAS)]
    assert not faltando, f"Diferenças aprovadas (26/11) que não apareceram: {faltando}"
    assert not outras, "Diferenças em relação ao gabarito:\n" + "\n".join(outras)


if __name__ == "__main__":
    pasta = Path(sys.argv[1]) if len(sys.argv) > 1 else _pasta()
    difs = diferencas(pasta)
    print("\n".join(difs) if difs else "Sem diferenças em relação ao gabarito.")
