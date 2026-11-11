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

from nucleo import banco, saida_gacac, servico   # noqa: E402
from nucleo.parametros import carregar   # noqa: E402

ROTULO = "07/2026"
BASE = ROTULO.replace("/", "-")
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
        for a in servico.atendimentos(conn, cid):
            if a["status"] != "nao_iniciado":
                servico.validar_atendimento(conn, a["id"], p, hist)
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
            if esperado["observacao"] != l.observacao:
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
    assert not difs, "Diferenças em relação ao gabarito:\n" + "\n".join(difs)


if __name__ == "__main__":
    pasta = Path(sys.argv[1]) if len(sys.argv) > 1 else _pasta()
    difs = diferencas(pasta)
    print("\n".join(difs) if difs else "Sem diferenças em relação ao gabarito.")
