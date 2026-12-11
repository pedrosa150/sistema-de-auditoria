"""Recurso de glosa de uma competência fechada (Pedro, 11/12/2026).

Abrir o recurso → importar a planilha do hospital → analisar cada paciente pelos documentos do recurso → fechar e
baixar a planilha e o relatório do SEI. A conta regular não muda.
"""
import pandas as pd
import streamlit as st

from nucleo import recurso, relatorio, saida_recurso, servico
from nucleo.calculo import para_data
from nucleo.regras import EFEITOS, nome_regra
from ui_comum import brl, cartoes, competencia_ativa, conexao, mensagem, params, por, secao

conn, P = conexao(), params()
comp = competencia_ativa()
cid = comp["id"]
MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

st.title("Recurso de glosa")
st.caption("O hospital reapresenta documentos dos pacientes glosados. O sistema refaz as regras com os documentos do "
           "recurso, mantém a decisão regular onde nada mudou e recalcula o IMR da competência inteira. "
           "A conta regular fechada não muda.")

if msg := st.session_state.pop("_aviso_rec", None):
    mensagem(msg, "sucesso")

if comp["status"] != "fechada":
    mensagem(f"A competência {comp['rotulo']} ainda não está fechada. O recurso de glosa só é aberto depois do "
             "fechamento da conta regular.", "alerta")
    st.page_link("paginas/fechamento.py", label="Ir para Fechamento e saídas", icon=":material/task_alt:")
    st.stop()

rec = recurso.do_competencia(conn, cid)

# ------------------------------------------------------------------ abrir
if rec is None:
    pct, aprov, gravado = recurso.base_regular(conn, cid, P)
    secao("Abrir o recurso", "gavel")
    if not gravado:
        mensagem("Esta competência foi fechada antes do sistema guardar o IMR aplicado. Os valores abaixo foram "
                 "<b>recalculados hoje</b>: confira com o ofício da GACAC (desconto IMR e valor a pagar) e corrija "
                 "se preciso.", "alerta")
    with st.form("abrir_recurso"):
        c1, c2 = st.columns(2)
        numero = c1.text_input("Ofício/nº do recurso do hospital")
        sei = c2.text_input("SEI do recurso")
        c3, c4 = st.columns(2)
        pct_txt = c3.number_input("Desconto do IMR aplicado na conta regular (%)", 0.0, 99.0, round(pct * 100, 2),
                                  step=0.5, format="%.2f")
        aprov_in = c4.number_input("Aprovado na conta regular (R$)", 0.0, value=float(aprov), step=0.01,
                                   format="%.2f")
        st.caption(f"Com esses valores, o desconto regular foi de {brl(round(aprov_in * pct_txt / 100, 2))}. "
                   "É a base do valor ressarcido de IMR, quando o % do recurso for menor.")
        if st.form_submit_button("Abrir recurso de glosa", type="primary", icon=":material/add:"):
            try:
                recurso.abrir(conn, cid, P, numero, sei, pct_txt / 100, aprov_in, por=por())
            except ValueError as e:
                mensagem(str(e), "erro")
            else:
                st.session_state["_aviso_rec"] = "Recurso aberto. Importe a planilha do hospital."
                st.rerun()
    st.stop()

rid = rec["id"]
fechado = recurso.esta_fechado(rec)
analise = recurso.analise(conn, rid, P)

# ------------------------------------------------------------------ totais
cartoes([
    ("Recursado", brl(analise.recursado), f"{len(analise.recorrem)} paciente(s) recorrem", "neutro", "receipt_long"),
    ("Glosa mantida", brl(analise.mantida), f"de {brl(analise.glosado_inicial)} glosados na conta regular",
     "erro" if analise.mantida else "ok", "content_cut"),
    ("Aprovado no recurso", brl(analise.aprovado), "glosa revertida", "", "verified"),
    (f"Desconto IMR ({analise.percentual * 100:.2f}%)".replace(".", ","), brl(analise.desconto),
     f"regular: {analise.imr_percentual_regular * 100:.2f}%".replace(".", ","),
     "alerta" if analise.desconto else "ok", "percent"),
    ("A pagar", brl(analise.a_pagar),
     f"inclui {brl(analise.ressarcimento)} de IMR ressarcido" if analise.ressarcimento else "aprovado − desconto",
     "ok", "payments"),
])
st.caption(f"Recurso {rec['numero'] or 's/ nº'}{' · SEI ' + rec['sei'] if rec['sei'] else ''} · "
           f"{'FECHADO em ' + rec['fechado_em'][:16].replace('T', ' ') if fechado else 'aberto'}"
           f"{' · planilha ' + rec['arquivo'] if rec['arquivo'] else ''}")

# ------------------------------------------------------------------ importar
if not fechado:
    with st.expander("Importar a planilha de recurso do hospital", icon=":material/upload_file:",
                     expanded=not analise.linhas):
        st.caption("Formatos aceitos: com a coluna \"Valor do recurso\" (São Mateus) ou a lista dos glosados com "
                   "\"Valor glosado\" e a justificativa (Lago Sul; \"Glosa aceita...\" = não recorre). "
                   "Cada linha é achada na competência pela chave SISREG, depois pela AIH e pelas iniciais.")
        arq = st.file_uploader("Planilha do hospital (.xlsx)", type=["xlsx"], key=f"up_rec_{rid}")
        if arq is not None:
            try:
                leitura = recurso.ler_planilha(arq, arq.name)
                casados = recurso.casar(conn, cid, P, leitura)
            except ValueError as e:
                mensagem(str(e), "erro")
            else:
                erros = [e for c in casados for e in c.erros]
                alertas = leitura.avisos + [a for c in casados for a in c.alertas]
                st.dataframe(pd.DataFrame([{
                    "Linha": c.linha.linha, "Paciente": c.rotulo or (c.linha.iniciais or c.linha.nome or ""),
                    "Achado pela": c.como or "—", "Recorre": "não (glosa aceita)" if c.linha.aceita_glosa else "sim",
                    "Valor pedido": brl(c.linha.valor_pedido or 0), "Glosa no sistema": brl(c.glosa_regular),
                    "Justificativa": c.linha.justificativa or "",
                } for c in casados]), hide_index=True, width="stretch")
                if erros:
                    mensagem("<b>Importação bloqueada.</b>", "erro", erros)
                if alertas:
                    mensagem("Confira:", "alerta", alertas)
                if st.button("Importar estas linhas", type="primary", disabled=bool(erros), icon=":material/download:"):
                    n = recurso.importar(conn, rid, P, casados, arq.name, por=por())
                    st.session_state["_aviso_rec"] = f"Planilha importada: {n} paciente(s) recorrem."
                    st.rerun()
    with st.expander("Acrescentar paciente à mão", icon=":material/person_add:"):
        ja = {l.at["id"] for l in analise.linhas}
        opcoes = {l.at["id"]: f"nº {l.at['ordem']} – {l.at['nome']} · glosa {brl(l.resultado.glosa)}"
                  for l in servico.analise(conn, cid, P) if l.at["id"] not in ja and l.resultado.glosa > 0}
        if opcoes:
            at_id = st.selectbox("Paciente glosado", list(opcoes), format_func=opcoes.get)
            if st.button("Acrescentar ao recurso", icon=":material/add:"):
                recurso.acrescentar(conn, rid, at_id, P, por=por())
                st.rerun()
        else:
            st.caption("Todos os pacientes glosados já estão no recurso.")

if not analise.linhas:
    st.stop()

# ------------------------------------------------------------------ pacientes
secao("Pacientes do recurso", "groups")
st.dataframe(pd.DataFrame([{
    "Nº": l.numero, "Paciente": l.iniciais, "Recorre": "sim" if l.recorre else "não",
    "Glosa inicial": brl(l.glosa_regular), "Recursado": brl(l.valor_recursado),
    "Glosa mantida": brl(l.mantida) if l.recorre else "—", "Aprovado": brl(l.revertido) if l.recorre else "—",
    "Situação": recurso.STATUS_PACIENTE[l.rp["status"]] if l.recorre else "fora do recurso",
} for l in analise.linhas]), hide_index=True, width="stretch")

rotulos = {l.rp["id"]: f"nº {l.numero} – {l.iniciais}{'' if l.recorre else ' (não recorre)'}" for l in analise.linhas}
rp_id = st.selectbox("Analisar o paciente", list(rotulos), format_func=rotulos.get, key=f"rp_sel_{rid}")
l = next(x for x in analise.linhas if x.rp["id"] == rp_id)
k = lambda nome: f"{nome}_{rp_id}"   # noqa: E731

for a in l.avisos:
    mensagem(a, "alerta")

with st.form(k("dados")):
    c1, c2 = st.columns([1, 2])
    recorre = c1.toggle("Recorre", value=l.recorre, disabled=fechado)
    valor = c1.number_input("Valor recursado (R$)", 0.0, value=float(l.valor_recursado), step=0.01, format="%.2f",
                            disabled=fechado)
    c1.caption(f"Glosa da conta regular: {brl(l.glosa_regular)}")
    inicial = c2.text_area("Análise Técnica Inicial", l.rp.get("analise_inicial") or "", height=110, disabled=fechado)
    justif = c2.text_area("Recurso de Glosa (o que o hospital diz)", l.rp.get("justificativa_hospital") or "",
                          height=80, disabled=fechado)
    if st.form_submit_button("Salvar dados do paciente", icon=":material/save:", disabled=fechado):
        recurso.salvar_paciente(conn, rp_id, {"recorre": int(recorre), "valor_recursado": valor,
                                              "analise_inicial": inicial, "justificativa_hospital": justif}, por=por())
        st.rerun()

if l.recorre:
    secao("Documentos no recurso", "description")
    st.caption("Marque como cada documento ficou com o que chegou no recurso. \"Como no regular\" mantém a "
               "conferência da conta regular.")
    OPC = ["(como no regular)", "presente", "ausente", "irregular", "nao_se_aplica"]
    TXT = {"presente": "recebido", "ausente": "não recebido", "irregular": "irregular", "nao_se_aplica": "não se aplica",
           None: "não conferido"}
    with st.form(k("docs")):
        novos = {}
        for d in P.documentos_do_pacote(l.caso.pacote.id):
            reg = l.caso_regular.docs.get(d.id) or {}
            atual = l.caso.docs.get(d.id) or {}
            mudou = atual.get("status") != reg.get("status") or atual.get("data_documento") != reg.get("data_documento")
            c1, c2, c3, c4 = st.columns([2.2, 1.3, 1.2, 2])
            c1.markdown(f"**{d.nome}**  \n<small>regular: {TXT.get(reg.get('status'), reg.get('status'))}"
                        f"{' · ' + str(reg.get('data_documento')) if reg.get('data_documento') else ''}</small>",
                        unsafe_allow_html=True)
            escolha = c2.selectbox("Situação no recurso", OPC, index=OPC.index(atual.get("status")) if mudou and atual.get("status") in OPC else 0,
                                   key=k(f"st_{d.id}"), label_visibility="collapsed", disabled=fechado,
                                   format_func=lambda o: TXT.get(o, o) if o in TXT else o)
            dt = c3.date_input("Data", para_data(atual.get("data_documento")), format="DD/MM/YYYY", key=k(f"dt_{d.id}"),
                               label_visibility="collapsed", disabled=fechado)
            motivo = c4.text_input("Motivo (se irregular)", atual.get("motivo_irregularidade") or "",
                                   key=k(f"mo_{d.id}"), label_visibility="collapsed", placeholder="motivo, se irregular",
                                   disabled=fechado)
            if escolha == OPC[0]:
                novos[d.id] = {c: reg.get(c) for c in ("status", "data_documento", "motivo_irregularidade",
                                                       "observacao")}
            else:
                novos[d.id] = {"status": escolha, "data_documento": dt.isoformat() if dt else None,
                               "motivo_irregularidade": motivo if escolha == "irregular" else None,
                               "observacao": reg.get("observacao")}
        if st.form_submit_button("Salvar documentos do recurso", type="primary", icon=":material/save:",
                                 disabled=fechado):
            recurso.salvar_documentos(conn, rp_id, novos, por=por())
            st.rerun()

    secao("Apontamentos com os documentos do recurso", "rule")
    ORIGEM = {"regular": "decisão da conta regular", "recurso": "decidido no recurso",
              "proposta": "proposta do sistema", "pendente": "BLOQUEIO"}
    st.dataframe(pd.DataFrame([{
        "Regra": nome_regra(d.ap.regra, P), "Efeito": EFEITOS.get(d.ap.efeito, d.ap.efeito), "Mensagem": d.ap.mensagem,
        "Em risco": brl(d.ap.valor_em_risco), "Decisão": d.decisao or "—", "Valor": brl(d.valor_final),
        "Origem": ORIGEM[d.origem],
    } for d in l.decisoes]), hide_index=True, width="stretch")
    st.caption(f"Glosa recalculada: {brl(l.glosa_recalculada)} · glosa mantida: {brl(l.mantida)} · "
               f"aprovado no recurso: {brl(l.revertido)}")
    decidiveis = [d for d in l.decisoes if d.decisao is not None]
    if decidiveis and not fechado:
        with st.expander("Decidir um apontamento no recurso", icon=":material/gavel:"):
            with st.form(k("decidir")):
                i = st.selectbox("Apontamento", range(len(decidiveis)),
                                 format_func=lambda j: f"{nome_regra(decidiveis[j].ap.regra, P)} — "
                                                       f"{decidiveis[j].ap.mensagem[:90]}")
                c1, c2 = st.columns(2)
                dec = c1.radio("Decisão", ["glosar", "aceitar"], horizontal=True)
                val = c2.number_input("Valor da glosa (vazio = valor em risco)", 0.0, value=None, step=0.01)
                just = st.text_input("Justificativa (obrigatória quando contraria a proposta)")
                b1, b2 = st.columns(2)
                if b1.form_submit_button("Gravar decisão", type="primary", icon=":material/check:"):
                    try:
                        recurso.decidir(conn, rp_id, decidiveis[i].ap, dec, val, just, l.caso.total_cobrado,
                                        por=por())
                    except ValueError as e:
                        mensagem(str(e), "erro")
                    else:
                        st.rerun()
                if b2.form_submit_button("Voltar à decisão regular/proposta", icon=":material/undo:"):
                    recurso.desfazer_decisao(conn, rp_id, decidiveis[i].ap.chave, por=por())
                    st.rerun()

    secao("Análise Técnica do Recurso de Glosa", "edit_note")
    if l.texto_desatualizado:
        mensagem("O texto editado foi feito sobre um rascunho que mudou depois (documentos ou decisões). Revise.",
                 "alerta")
    st.caption(f"Rascunho automático: {l.rascunho}")
    with st.form(k("texto")):
        texto = st.text_area("Texto que vai na planilha e no relatório", l.texto_recurso, height=140,
                             disabled=fechado)
        b1, b2, b3 = st.columns(3)
        if b1.form_submit_button("Salvar texto", icon=":material/save:", disabled=fechado):
            recurso.salvar_texto(conn, rp_id, texto if texto.strip() != l.rascunho.strip() else None, l.rascunho,
                                 por=por())
            st.rerun()
        if b2.form_submit_button("Voltar ao rascunho", icon=":material/restart_alt:", disabled=fechado):
            recurso.salvar_texto(conn, rp_id, None, l.rascunho, por=por())
            st.rerun()
        concluido = l.rp["status"] == "conferido"
        if b3.form_submit_button("Reabrir análise" if concluido else "Concluir análise do paciente",
                                 type="secondary" if concluido else "primary",
                                 icon=":material/task_alt:", disabled=fechado):
            recurso.salvar_paciente(conn, rp_id, {"status": "em_conferencia" if concluido else "conferido"}, por=por())
            st.rerun()

# ------------------------------------------------------------------ fechar e saídas
secao("Fechar e baixar", "ios_share")
pend = analise.pendencias
if pend and not fechado:
    mensagem("<b>Para fechar o recurso:</b>", "alerta", pend)
nome_base = (f"{P.contrato.get('prefixo_arquivos') or P.contrato_id}_{comp['rotulo'].replace('/', '-')}_recurso"
             f"{'' if fechado or not pend else '_RASCUNHO'}")
c1, c2, c3 = st.columns(3)
c1.download_button("Baixar planilha do recurso", saida_recurso.exportar(analise, P), file_name=f"{nome_base}.xlsx",
                   mime=MIME, type="primary", icon=":material/download:", width="stretch",
                   disabled=not analise.recorrem)
if not fechado:
    if c3.button("Fechar recurso", disabled=bool(pend), icon=":material/lock:", width="stretch",
                 help="Trava o recurso e faz cópia do banco"):
        try:
            destino = recurso.fechar(conn, rid, P, por=por())
        except ValueError as e:
            mensagem(str(e), "erro")
        else:
            st.session_state["_aviso_rec"] = "Recurso fechado." + (f" Cópia do banco em {destino.name}." if destino
                                                                   else "")
            st.rerun()
    with c2.popover("Excluir recurso", icon=":material/delete:", width="stretch"):
        st.markdown("Exclui o recurso e tudo o que foi feito nele (com cópia do banco antes). A conta regular não muda.")
        if st.button("Confirmar exclusão", type="primary", icon=":material/delete:"):
            recurso.excluir(conn, rid, por=por())
            st.session_state["_aviso_rec"] = "Recurso excluído."
            st.rerun()
else:
    with c3.popover("Reabrir recurso", icon=":material/lock_open:", width="stretch"):
        motivo = st.text_input("Por que reabrir?", key=f"mot_rec_{rid}")
        if st.button("Confirmar reabertura", type="primary", disabled=not motivo.strip()):
            recurso.reabrir(conn, rid, motivo, por=por())
            st.session_state["_aviso_rec"] = "Recurso reaberto."
            st.rerun()

# ------------------------------------------------------------------ relatório do recurso
secao("Relatório do recurso (texto para o SEI)", "description")
dados = recurso.dados_relatorio(rec)
with st.form(f"rel_rec_{rid}", border=True):
    cols = st.columns(2)
    novos_rel = {}
    for i, (chave, rotulo) in enumerate(relatorio.CAMPOS_RECURSO.items()):
        padrao = dados.get(chave) or (comp.get("processo_sei") if chave == "processo_sigiloso" else "") or ""
        novos_rel[chave] = cols[i % 2].text_input(rotulo, padrao, disabled=fechado)
    novos_rel[relatorio.CAMPO_INCONSISTENCIAS] = st.text_area(
        "Parágrafo opcional depois da planilha de análise (ex.: planilha do hospital com inconsistências)",
        dados.get(relatorio.CAMPO_INCONSISTENCIAS) or "", disabled=fechado)
    c1, c2 = st.columns(2)
    numero = c1.text_input("Ofício/nº do recurso", rec["numero"] or "", disabled=fechado)
    sei = c2.text_input("SEI do recurso", rec["sei"] or "", disabled=fechado)
    if st.form_submit_button("Salvar dados do relatório", icon=":material/save:", disabled=fechado):
        recurso.salvar_dados(conn, rid, numero, sei, novos_rel)
        st.rerun()

if analise.recorrem:
    dados_rel = relatorio.montar_recurso(conn, rid, P, rascunho=bool(pend) and not fechado, analise=analise)
    texto_rel = relatorio.gerar_html_recurso(dados_rel)
    falta = relatorio.campos_faltando_recurso(dados_rel)
    if falta:
        mensagem("<b>Campos em amarelo no relatório</b>:", "alerta", falta)
    st.download_button("Baixar relatório do recurso (.html)", texto_rel.encode("utf-8"), type="primary",
                       file_name=f"{nome_base}_relatorio_analitico.html", mime="text/html", icon=":material/download:")
    with st.expander("Ver o relatório", icon=":material/visibility:"):
        with st.container(height=650):
            st.html(relatorio.previa(texto_rel))
    with st.expander("Código para colar no SEI (botão de copiar no canto do quadro)", icon=":material/code:"):
        st.code(texto_rel, language="html")

# ------------------------------------------------------------------ IMR do recurso
secao("IMR do recurso (competência inteira, com os documentos do recurso)", "speed")
st.dataframe(pd.DataFrame([{
    "Nº": i.id, "Indicador": i.nome, "Resultado": f"{i.resultado:.2f} {i.unidade}".replace(".", ","),
    "Meta": i.meta, "Desconto": f"{i.desconto * 100:.0f}%", "Memória de cálculo": i.memoria,
} for i in analise.imr.indicadores]), hide_index=True, width="stretch")
st.caption(f"Desconto = aprovado no recurso × {analise.percentual * 100:.2f}% = {brl(analise.desconto)}. "
           f"Conta regular: {analise.imr_percentual_regular * 100:.2f}% sobre {brl(analise.aprovado_regular)}. "
           + (f"Valor ressarcido de IMR = ({analise.imr_percentual_regular * 100:.2f}% − "
              f"{analise.percentual * 100:.2f}%) × {brl(analise.aprovado_regular)} = {brl(analise.ressarcimento)}."
              if analise.ressarcimento else "O % não caiu: sem ressarcimento de IMR."))
