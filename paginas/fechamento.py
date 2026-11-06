"""Tela 4 — Fechamento: IMR, totais, conferência cruzada e exportação (seção 7.4)."""
import pandas as pd
import streamlit as st

from nucleo import banco, saida_analise, saida_gacac, servico
from ui_comum import brl, competencia_ativa, conexao, params

conn, P = conexao(), params()
comp = competencia_ativa()
cid = comp["id"]

st.title("📤 Fechamento e saídas")
st.caption("Passo 5: com todos os apontamentos decididos, o sistema calcula o IMR e gera a saída 1 (análise) e a saída 2 (GACAC).")

linhas = servico.analise(conn, cid, P)
t = servico.totais(linhas, conn, cid)
imr = servico.calcular_imr(conn, cid, P, linhas)
blocos = saida_gacac.montar(linhas, P, servico.data_ref(comp))
aprov_gacac = saida_gacac.total_aprovado(blocos)

# ------------------------------------------------------------------ totais
m = st.columns(3) + st.columns(3)
m[0].metric("Cobrado", brl(t.cobrado))
m[1].metric("Glosado", brl(t.glosado))
m[2].metric("Sobrestado", brl(t.sobrestado))
m[3].metric("Aprovado", brl(t.aprovado))
m[4].metric(f"Desconto IMR ({imr.percentual * 100:.1f}%)".replace(".", ","), brl(imr.desconto))
m[5].metric("A pagar", brl(imr.a_pagar))

# ------------------------------------------------------------------ pendências
cruzada_ok = abs(aprov_gacac - t.aprovado) < 0.005
problemas = []
if not t.validada:
    problemas.append("A competência ainda não foi validada (tela 3).")
if t.bloqueios:
    problemas.append(f"{t.bloqueios} bloqueio(s): paciente não conferido ou datas impossíveis.")
if t.pendentes:
    problemas.append(f"{t.pendentes} apontamento(s) sem decisão.")
if t.orfas:
    problemas.append(f"{t.orfas} decisão(ões) órfã(s) para revisar.")
if not cruzada_ok:
    problemas.append(f"Conferência cruzada falhou: saída 1 = {brl(t.aprovado)} × GACAC = {brl(aprov_gacac)}. "
                     "Geralmente é valor final editado à mão ou itens cobrados que não somam o valor cobrado (alerta R08).")

if problemas:
    st.warning("**Exportação bloqueada:**\n\n" + "\n".join(f"- {p}" for p in problemas))
else:
    st.success(f"Tudo decidido. Conferência cruzada OK: saída 1 e GACAC aprovam {brl(t.aprovado)}.")

# ------------------------------------------------------------------ IMR
st.subheader("IMR — cl. 7.1.3")
st.dataframe(pd.DataFrame([{
    "#": i.id, "Indicador": i.nome, "Resultado": f"{i.resultado:.2f} {i.unidade}".replace(".", ","),
    "Meta": i.meta, "Conforme": "✅" if i.conforme else "❌", "Desconto": f"{i.desconto * 100:.0f}%",
    "Memória de cálculo": i.memoria,
} for i in imr.indicadores]), hide_index=True, use_container_width=True)
st.caption(f"Desconto = aprovado × Σ percentuais não conformes = {brl(imr.aprovado)} × {imr.percentual * 100:.1f}% = "
           f"{brl(imr.desconto)} · A pagar = round(aprovado, 2) − round(desconto, 2) = {brl(imr.a_pagar)}. "
           f"Reclamações da ouvidoria vêm dos dados da competência (tela 1): {comp['reclamacoes_ouvidoria'] or 0}.")

# ------------------------------------------------------------------ GACAC
st.subheader("Resumo por pacote (GACAC)")
for b in blocos:
    st.markdown(f"<div style='background:#fff3a0;color:#222;padding:4px 8px;font-weight:600'>{b.titulo}</div>",
                unsafe_allow_html=True)
    df = pd.DataFrame([{
        "SIGTAP": l.sigtap, "Especificação": l.descricao, "Valor apresentado": brl(l.valor_apresentado),
        "Qtd apresentada": l.qtd_apresentada, "Qtd glosada": l.qtd_glosada, "Valor glosado": brl(l.valor_glosado),
        "Qtd aprovada": l.qtd_aprovada, "Valor aprovado": brl(l.valor_aprovado),
    } for l in b.linhas] + [{
        "SIGTAP": "TOTAL", "Especificação": "", "Valor apresentado": brl(b.total("valor_apresentado")),
        "Qtd apresentada": int(b.total("qtd_apresentada")), "Qtd glosada": int(b.total("qtd_glosada")),
        "Valor glosado": brl(b.total("valor_glosado")), "Qtd aprovada": int(b.total("qtd_aprovada")),
        "Valor aprovado": brl(b.total("valor_aprovado")),
    }])
    st.dataframe(df, hide_index=True, use_container_width=True)

# ------------------------------------------------------------------ prévia da saída 1
with st.expander("Prévia da saída 1 (planilha de análise)"):
    st.dataframe(pd.DataFrame([{
        "Nº": n, "Nome": l.caso.at["nome"], "Pacote": l.caso.pacote.nome, "Itens": f"{l.realizados}/{l.previstos}",
        "Valor empresa": brl(l.resultado.total_cobrado), "Glosa": brl(l.resultado.glosa),
        "Aprovado": brl(l.resultado.aprovado), "Observações": l.observacao,
    } for n, l in enumerate(linhas, start=1)]), hide_index=True, use_container_width=True, height=400)

# ------------------------------------------------------------------ exportação
st.subheader("Exportar")
liberado = not problemas
forcar = st.toggle("Gerar mesmo com pendências (rascunho, não é a versão oficial)", value=False, disabled=liberado)
pode = liberado or forcar
nome_base = f"HUEB_{comp['rotulo'].replace('/', '-')}"
c1, c2, c3 = st.columns(3)
if pode:
    c1.download_button("⬇️ Saída 1 — Análise (.xlsx)",
                       saida_analise.exportar(linhas, comp, imr, P, conn),
                       file_name=f"{nome_base}_analise{'_RASCUNHO' if not liberado else ''}.xlsx", type="primary",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    c2.download_button("⬇️ Saída 2 — GACAC (.xlsx)",
                       saida_gacac.exportar(blocos, f"{P.contrato['hospital']} · {P.contrato['especialidade']} · "
                                                    f"Competência {comp['rotulo']}"),
                       file_name=f"{nome_base}_GACAC{'_RASCUNHO' if not liberado else ''}.xlsx", type="primary",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
else:
    c1.button("⬇️ Saída 1 — Análise", disabled=True)
    c2.button("⬇️ Saída 2 — GACAC", disabled=True)

if comp["status"] != "fechada":
    if c3.button("🔒 Fechar competência", disabled=not liberado, help="Marca como fechada e faz cópia do banco"):
        with conn:
            conn.execute("UPDATE competencia SET status='fechada' WHERE id=?", (cid,))
        destino = banco.backup(sufixo=f"_{comp['rotulo'].replace('/', '-')}")
        st.success(f"Competência fechada. Cópia do banco em `{destino}`.")
        st.rerun()
else:
    c3.success("Competência fechada.")
    if c3.button("Reabrir"):
        with conn:
            conn.execute("UPDATE competencia SET status='em_analise' WHERE id=?", (cid,))
        st.rerun()
