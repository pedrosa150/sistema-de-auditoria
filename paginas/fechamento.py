"""Tela 4 — Fechamento: IMR, totais, conferência cruzada e exportação (seção 7.4)."""
import pandas as pd
import streamlit as st

from nucleo import observacao, relatorio, saida_analise, saida_gacac, servico
from ui_comum import brl, cabecalho, cartoes, competencia_ativa, conexao, mensagem, params, por, secao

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
nome_base = f"{P.contrato.get('prefixo_arquivos') or P.contrato_id}_{comp['rotulo'].replace('/', '-')}"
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
        destino = servico.fechar_competencia(conn, cid, por=por(), p=P)
        st.session_state["_aviso_fech"] = ("Competência fechada." +
                                           (f" Cópia do banco em {destino.name}." if destino else ""))
        st.rerun()
else:
    with c3.popover("Reabrir competência", width="stretch", icon=":material/lock_open:"):
        st.markdown("A reabertura fica registrada com a justificativa.")
        motivo = st.text_input("Por que reabrir?", key="motivo_reabrir", placeholder="Ex.: hospital reenviou o laudo")
        if st.button("Confirmar reabertura", type="primary", disabled=not motivo.strip(), icon=":material/lock_open:"):
            try:
                servico.reabrir_competencia(conn, cid, motivo, por=por())
            except ValueError as e:   # outra aba já reabriu
                st.session_state["_aviso_fech"] = str(e)
            else:
                st.session_state["_aviso_fech"] = "Competência reaberta."
            st.rerun()
eventos = servico.eventos_competencia(conn, cid)
if eventos:
    st.caption("Histórico: " + " · ".join(
        f"{'fechada' if e['tipo'] == 'fechamento' else 'reaberta'} em {e['em'].replace('T', ' ')[:16]}"
        f"{' por ' + e['por'] if e.get('por') else ''}"
        f"{' (' + e['justificativa'] + ')' if e['justificativa'] else ''}" for e in eventos))
if msg := st.session_state.pop("_aviso_fech", None):
    mensagem(msg, "sucesso")
if comp["status"] == "fechada":
    st.page_link("paginas/recurso.py", label="Recurso de glosa desta competência", icon=":material/undo:")

# ------------------------------------------------------------------ relatório analítico
secao("Relatório analítico (texto para o SEI)", "description")
st.caption("O texto-base é fixo (parametros/relatorio_base.html). O sistema preenche com os dados da auditoria; "
           "os números SEI abaixo você informa. Campo vazio sai em amarelo no relatório.")

dados_con = servico.dados_relatorio_contrato(conn, P)
padrao = relatorio.padroes_contrato(P)
with st.expander("Dados do contrato (preencher uma vez)", icon=":material/contract:",
                 expanded=any(not dados_con.get(k) for k in relatorio.CAMPOS_CONTRATO)):
    with st.form("rel_contrato", border=False):
        dica = {"vigencia": f"Ex.: 15/08/2025 a {padrao.get('vigencia_fim') or 'dd/mm/aaaa'}",
                "servico": "Ex.: serviços de cirurgias eletivas de Urologia"}
        cols = st.columns(2)
        novos_con = {}
        for i, (chave, rotulo) in enumerate(relatorio.CAMPOS_CONTRATO.items()):
            novos_con[chave] = cols[i % 2].text_input(rotulo, dados_con.get(chave) or "", placeholder=dica.get(chave, ""),
                                                      key=f"rel_con_{chave}")
        if st.form_submit_button("Salvar dados do contrato", icon=":material/save:"):
            servico.salvar_dados_relatorio_contrato(conn, novos_con)
            st.rerun()

with st.form("rel_comp", border=True):
    st.markdown(f"**Números SEI da competência {comp['rotulo']}**")
    cols = st.columns(2)
    novos_comp = {}
    for i, (chave, rotulo) in enumerate(relatorio.CAMPOS_COMPETENCIA.items()):
        novos_comp[chave] = cols[i % 2].text_input(rotulo, comp.get(chave) or "", key=f"rel_comp_{chave}_{cid}")
    st.caption("O SEI da Planilha de Análise só existe depois que você sobe a saída 1 no SEI: exporte, suba, "
               "informe o número aqui e gere o relatório.")
    if st.form_submit_button("Salvar números SEI", icon=":material/save:"):
        servico.salvar_dados_relatorio_competencia(conn, cid, novos_comp)
        st.rerun()

if P.opcoes_relatorio.get("pontos_esclarecimento"):
    # Otorrino (Pedro, 14/12/2026; RA de Outubro/26, itens 5.1 a 5.5): tópicos que pedem esclarecimento à Contratada,
    # no início do item 5. Vazio = relatório padrão. O botão só preenche o campo: revise e salve.
    chave_pontos = f"rel_pontos_{cid}"
    if chave_pontos not in st.session_state:
        st.session_state[chave_pontos] = servico.pontos_esclarecimento(conn, cid)
    anterior = servico.pontos_da_competencia_anterior(conn, cid)

    def copiar_pontos(texto=(anterior or ("", ""))[1], chave=chave_pontos):
        st.session_state[chave] = texto

    with st.container(border=True):
        st.markdown("**Pontos para esclarecimento (início do item 5)**")
        st.caption("Uma linha = um parágrafo. Linha que começa com o número do tópico (\"5.1. Título\") sai em negrito. "
                   "O relatório já põe a abertura (\"Da análise dos prontuários...\") e o pedido de resposta no fim. "
                   "Deixe vazio quando não houver pontos: o relatório sai no padrão.")
        st.text_area("Pontos para esclarecimento", key=chave_pontos, height=220, label_visibility="collapsed",
                     placeholder="5.1. Registro de raquianestesia em cirurgias otorrinolaringológicas\n"
                                 "Os boletins de anestesia dos pacientes ... Solicita-se que a Contratada ...")
        b1, b2 = st.columns([1, 1.4])
        if b1.button("Salvar pontos", icon=":material/save:", key=f"rel_pontos_salvar_{cid}"):
            servico.salvar_pontos_esclarecimento(conn, cid, st.session_state[chave_pontos])
            st.session_state["_aviso_fech"] = "Pontos para esclarecimento salvos."
            st.rerun()
        b2.button(f"Copiar da competência anterior ({anterior[0]})" if anterior else "Copiar da competência anterior",
                  icon=":material/content_copy:", key=f"rel_pontos_copiar_{cid}", disabled=anterior is None,
                  on_click=copiar_pontos, help="Só preenche o campo com os pontos da última competência que tinha; "
                                               "revise o texto e clique em Salvar pontos.")
        if (st.session_state[chave_pontos] or "").strip() != servico.pontos_esclarecimento(conn, cid).strip():
            st.caption(":orange[Texto ainda não salvo: o relatório abaixo usa a versão salva.]")

if pode:
    dados_rel = relatorio.montar(conn, cid, P, rascunho=not liberado)
    soma_pac = round(sum(p.glosa for p in dados_rel.pacientes), 2)
    if abs(dados_rel.glosado - t.glosado) > 0.005 or abs(soma_pac - t.glosado) > 0.005:
        mensagem(f"<b>Relatório não confere com o Fechamento:</b> glosa total {brl(dados_rel.glosado)}, soma por "
                 f"paciente {brl(soma_pac)}, Fechamento {brl(t.glosado)}. Avise o suporte antes de usar.", "erro")
    texto_rel = relatorio.gerar_html(dados_rel)
    falta = relatorio.campos_faltando(dados_rel)
    if falta:
        mensagem("<b>Campos em amarelo no relatório</b> (preencha acima se já tiver o número):", "alerta", falta)
    r1, r2 = st.columns([1, 2], vertical_alignment="center")
    r1.download_button("Baixar relatório (.html)", texto_rel.encode("utf-8"), type="primary",
                       file_name=f"{nome_base}_relatorio_analitico{sufixo}.html", mime="text/html",
                       icon=":material/download:", width="stretch")
    r2.caption(f"{len(dados_rel.pacientes)} pacientes · {len(dados_rel.entendimentos)} entendimento(s) no item 4 · "
               f"glosa {brl(dados_rel.glosado)} · a pagar {brl(imr.a_pagar)}")
    with st.expander("Ver o relatório", icon=":material/visibility:"):
        with st.container(height=650):
            st.html(relatorio.previa(texto_rel))
    with st.expander("Código para colar no SEI (botão de copiar no canto do quadro)", icon=":material/code:"):
        st.caption("No SEI: abra o documento, clique em Código-fonte, apague o texto abaixo do cabeçalho e cole.")
        st.code(texto_rel, language="html")
else:
    st.caption("Com pendências na auditoria, ligue \"Gerar mesmo com pendências\" acima para ver o relatório em rascunho.")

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
