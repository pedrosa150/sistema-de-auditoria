"""Tela 4 — Fechamento: IMR, totais, conferência cruzada e exportação (seção 7.4)."""
import pandas as pd
import streamlit as st

from nucleo import observacao, saida_analise, saida_gacac, servico
from ui_comum import brl, cabecalho, cartoes, competencia_ativa, conexao, mensagem, params, secao

conn, P = conexao(), params()
comp = competencia_ativa()
cid = comp["id"]

cabecalho(4, "Fechamento e saídas",
          "Com todos os apontamentos decididos, o sistema calcula o IMR e gera a saída 1 (planilha de análise) "
          "e a saída 2 (resumo por pacote da GACAC).")

linhas = servico.analise(conn, cid, P)
t = servico.totais(linhas, conn, cid)
imr = servico.calcular_imr(conn, cid, P, linhas)
blocos = saida_gacac.montar(linhas, P, servico.data_ref(comp))
aprov_gacac = saida_gacac.total_aprovado(blocos)
pct = f"{imr.percentual * 100:.1f}%".replace(".", ",")

# ------------------------------------------------------------------ totais
st.markdown('<style>.gx-cards{grid-template-columns:repeat(3,1fr) !important}</style>', unsafe_allow_html=True)
cartoes([
    ("Cobrado", brl(t.cobrado), f"{t.n} pacientes", "neutro", "receipt_long"),
    ("Glosado", brl(t.glosado),
     f"decidido pelo auditor · + {brl(t.glosa_pendente)} proposto aguardando decisão" if t.glosa_pendente
     else "decidido pelo auditor", "erro" if t.glosado else "ok", "content_cut"),
    ("Sobrestado", brl(t.sobrestado), "aguardando documento", "alerta" if t.sobrestado else "neutro", "pause_circle"),
    ("Aprovado", brl(t.aprovado), "antes do IMR", "", "verified"),
    (f"Desconto IMR ({pct})", brl(imr.desconto), "indicadores fora da meta" if imr.desconto else "metas cumpridas",
     "alerta" if imr.desconto else "ok", "percent"),
    ("A pagar", brl(imr.a_pagar), "aprovado − desconto", "ok", "payments"),
])

# ------------------------------------------------------------------ pendências
cruzada_ok = abs(aprov_gacac - t.aprovado) < 0.005
problemas = []
atalhos = []   # (rótulo, página, ícone) para resolver cada pendência
if not t.validada:
    problemas.append("A competência ainda não foi validada.")
    atalhos.append(("Validar agora", "paginas/validacao.py", "gavel"))
if t.bloqueios:
    problemas.append(f"{t.bloqueios} bloqueio(s): paciente com conferência não concluída ou dado a corrigir.")
    atalhos.append(("Ver pacientes na Conferência", "paginas/conferencia.py", "fact_check"))
if t.pendentes:
    problemas.append(f"{t.pendentes} apontamento(s) sem decisão.")
    atalhos.append(("Decidir na Validação", "paginas/validacao.py", "gavel"))
if t.orfas:
    problemas.append(f"{t.orfas} decisão(ões) órfã(s) para revisar.")
    atalhos.append(("Revisar órfãs na Validação", "paginas/validacao.py", "link_off"))
if not cruzada_ok:
    problemas.append(f"Conferência cruzada falhou: saída 1 = {brl(t.aprovado)} e GACAC = {brl(aprov_gacac)}. "
                     "Em geral é valor final editado à mão ou itens cobrados que não somam o valor cobrado (alerta R08).")

n_texto_velho = sum(1 for l in linhas if observacao.texto_final_desatualizado(l.at))
if n_texto_velho:
    mensagem(f"<b>{n_texto_velho} paciente(s) com texto final editado à mão sobre um rascunho que mudou.</b> "
             "Revise a aba Observação desses pacientes (não bloqueia a exportação).", "alerta")
if problemas:
    mensagem("<b>Exportação bloqueada.</b> Resolva os itens abaixo:", "alerta", problemas)
    vistos = []
    cols = st.columns(3)
    for (rot, pag, ic) in atalhos:
        if pag in vistos:
            continue
        cols[len(vistos)].page_link(pag, label=rot, icon=f":material/{ic}:")
        vistos.append(pag)
else:
    mensagem(f"<b>Tudo decidido.</b> Conferência cruzada OK: a saída 1 e a GACAC aprovam {brl(t.aprovado)}.",
             "sucesso")

# ------------------------------------------------------------------ exportar e fechar (logo no topo)
secao("Exportar e fechar", "ios_share")
liberado = not problemas
forcar = st.toggle("Gerar mesmo com pendências (rascunho, não é a versão oficial)", value=False, disabled=liberado)
pode = liberado or forcar
nome_base = f"HUEB_{comp['rotulo'].replace('/', '-')}"
sufixo = "" if liberado else "_RASCUNHO"
MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
c1, c2, c3 = st.columns(3)
if pode:
    c1.download_button("Baixar saída 1 — Análise", saida_analise.exportar(linhas, comp, imr, P, conn),
                       file_name=f"{nome_base}_analise{sufixo}.xlsx", type="primary", mime=MIME, icon=":material/download:",
                       width="stretch")
    c2.download_button("Baixar saída 2 — GACAC",
                       saida_gacac.exportar(blocos, f"{P.contrato['hospital']} · {P.contrato['especialidade']} · "
                                                    f"Competência {comp['rotulo']}"),
                       file_name=f"{nome_base}_GACAC{sufixo}.xlsx", type="primary", mime=MIME, icon=":material/download:",
                       width="stretch")
else:
    c1.button("Baixar saída 1 — Análise", disabled=True, width="stretch", icon=":material/download:")
    c2.button("Baixar saída 2 — GACAC", disabled=True, width="stretch", icon=":material/download:")

if comp["status"] != "fechada":
    if c3.button("Fechar competência", disabled=not liberado, width="stretch", icon=":material/lock:",
                 help="Trava a competência contra alterações e faz cópia do banco"):
        destino = servico.fechar_competencia(conn, cid)
        st.session_state["_aviso_fech"] = ("Competência fechada." +
                                           (f" Cópia do banco em {destino.name}." if destino else ""))
        st.rerun()
else:
    with c3.popover("Reabrir competência", width="stretch", icon=":material/lock_open:"):
        st.markdown("A reabertura fica registrada com a justificativa.")
        motivo = st.text_input("Por que reabrir?", key="motivo_reabrir", placeholder="Ex.: hospital reenviou o laudo")
        if st.button("Confirmar reabertura", type="primary", disabled=not motivo.strip(), icon=":material/lock_open:"):
            servico.reabrir_competencia(conn, cid, motivo)
            st.session_state["_aviso_fech"] = "Competência reaberta."
            st.rerun()
eventos = servico.eventos_competencia(conn, cid)
if eventos:
    st.caption("Histórico: " + " · ".join(
        f"{'fechada' if e['tipo'] == 'fechamento' else 'reaberta'} em {e['em'].replace('T', ' ')[:16]}"
        f"{' (' + e['justificativa'] + ')' if e['justificativa'] else ''}" for e in eventos))
if msg := st.session_state.pop("_aviso_fech", None):
    mensagem(msg, "sucesso")

# ------------------------------------------------------------------ IMR
secao("IMR — Instrumento de Medição de Resultado (cl. 7.1.3)", "speed")
st.dataframe(pd.DataFrame([{
    "Nº": i.id, "Indicador": i.nome, "Resultado": f"{i.resultado:.2f} {i.unidade}".replace(".", ","),
    "Meta": i.meta, "Conforme": "Sim" if i.conforme else "Não", "Desconto": f"{i.desconto * 100:.0f}%",
    "Memória de cálculo": i.memoria,
} for i in imr.indicadores]), hide_index=True, width="stretch",
    column_config={"Nº": st.column_config.NumberColumn(width=40)})
st.caption(f"Desconto = aprovado × soma dos percentuais não conformes = {brl(imr.aprovado)} × {pct} = "
           f"{brl(imr.desconto)}. A pagar = round(aprovado, 2) − round(desconto, 2) = {brl(imr.a_pagar)}. "
           f"Reclamações da ouvidoria informadas na etapa Competências: {comp['reclamacoes_ouvidoria'] or 0}.")

# ------------------------------------------------------------------ GACAC
secao("Resumo por pacote (GACAC)", "table_chart")
for b in blocos:
    st.markdown(f'<div class="gx-faixa">{b.titulo}</div>', unsafe_allow_html=True)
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
    st.dataframe(df, hide_index=True, width="stretch")

# ------------------------------------------------------------------ prévia da saída 1
with st.expander("Prévia da saída 1 (planilha de análise)"):
    st.dataframe(pd.DataFrame([{
        "Nº": n, "Nome": l.caso.at["nome"], "Pacote": l.caso.pacote.nome, "Itens": f"{l.realizados}/{l.previstos}",
        "Valor empresa": brl(l.resultado.total_cobrado), "Glosa": brl(l.resultado.glosa),
        "Aprovado": brl(l.resultado.aprovado), "Observações": l.observacao,
    } for n, l in enumerate(linhas, start=1)]), hide_index=True, width="stretch", height=400)
