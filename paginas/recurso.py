"""Etapa 5 — Recurso de glosa de uma competência fechada (Pedro, 11/12/2026).

Abrir o recurso → importar a planilha do hospital → analisar cada paciente pelos documentos do recurso → fechar e
baixar a planilha e o relatório do SEI. A conta regular não muda.

Abre pela etapa 5 ou pelo botão Recurso do cartão da competência; só com a competência fechada.
"""
import pandas as pd
import streamlit as st

from nucleo import recurso, relatorio, saida_recurso, servico
from nucleo.calculo import para_data
from nucleo.regras import EFEITOS, nome_regra
from ui_comum import brl, cabecalho, cartoes, competencia_ativa, conexao, mensagem, params, por, secao, tag

conn, P = conexao(), params()
comp = competencia_ativa()
cid = comp["id"]
MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
TAG_STATUS = {"nao_iniciado": "neutro", "em_conferencia": "alerta", "conferido": "ok"}

cabecalho(5, f"Recurso de glosa · {comp['rotulo']}",
          "O hospital reapresenta documentos dos pacientes glosados. O sistema refaz as regras com os documentos do "
          "recurso, mantém a decisão regular onde nada mudou e recalcula o IMR da competência inteira. A conta "
          "regular fechada não muda.")

if toast := st.session_state.pop("_toast_rec", None):
    st.toast(toast[0], icon=f":material/{toast[1]}:")
if msg := st.session_state.pop("_aviso_rec", None):
    mensagem(msg, "sucesso")


def avisar(texto: str, icone: str = "check_circle") -> None:
    """Confirmação depois de gravar: aparece no canto da tela (toast) depois do rerun."""
    st.session_state["_toast_rec"] = (texto, icone)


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
                st.session_state["_aviso_rec"] = "Recurso aberto. Importe a planilha do hospital na aba Importar."
                avisar("Recurso aberto")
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
if fechado:
    mensagem("<b>Recurso fechado.</b> Só consulta: para alterar, reabra na aba Fechar e baixar.", "alerta")

ABA_IMP, ABA_PAC = ":material/upload_file: Importar", ":material/groups: Pacientes"
# na ordem do trabalho; abre em Importar enquanto não há pacientes e em Pacientes depois da importação
aba_imp, aba_pac, aba_saidas, aba_imr = st.tabs(
    [ABA_IMP, ABA_PAC, ":material/ios_share: Fechar e baixar", ":material/speed: IMR do recurso"],
    default=ABA_PAC if analise.linhas else ABA_IMP)


# ------------------------------------------------------------------ importar
def tela_importar() -> None:
    if fechado:
        st.caption("Recurso fechado: reabra para importar ou acrescentar pacientes.")
        return
    secao("Planilha de recurso do hospital", "upload_file")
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
                st.session_state["_aviso_rec"] = (f"Planilha importada: {n} paciente(s) recorrem. Analise cada um "
                                                  "na aba Pacientes.")
                avisar(f"Planilha importada: {n} paciente(s)")
                st.rerun()
    secao("Acrescentar paciente à mão", "person_add")
    ja = {l.at["id"] for l in analise.linhas}
    opcoes = {l.at["id"]: f"nº {l.at['ordem']} – {l.at['nome']} · glosa {brl(l.resultado.glosa)}"
              for l in servico.analise(conn, cid, P) if l.at["id"] not in ja and l.resultado.glosa > 0}
    if opcoes:
        at_id = st.selectbox("Paciente glosado", list(opcoes), format_func=opcoes.get)
        if st.button("Acrescentar ao recurso", icon=":material/add:"):
            recurso.acrescentar(conn, rid, at_id, P, por=por())
            avisar("Paciente acrescentado ao recurso")
            st.rerun()
    else:
        st.caption("Todos os pacientes glosados já estão no recurso.")


# ------------------------------------------------------------------ pacientes
SEL = f"rec_paciente_{rid}"          # paciente aberto (selectbox)
IR_PARA = f"_rec_ir_para_{rid}"      # próximo paciente pedido por "Concluir e próximo" (aplicado antes do selectbox)
OPC = ["(como no regular)", "presente", "ausente", "irregular", "nao_se_aplica"]
TXT = {"presente": "recebido", "ausente": "não recebido", "irregular": "irregular", "nao_se_aplica": "não se aplica",
       None: "não conferido"}
ORIGEM = {"regular": "decisão da conta regular", "recurso": "decidido no recurso",
          "proposta": "proposta do sistema", "pendente": "BLOQUEIO"}


def rotulo(l) -> str:
    situacao = recurso.STATUS_PACIENTE[l.rp["status"]].lower() if l.recorre else "não recorre"
    return f"nº {l.numero} – {l.iniciais} · {situacao}"


def proximo(atual_id: int) -> int | None:
    """Depois de concluir: o próximo que recorre e ainda não foi concluído (na ordem da lista, dando a volta);
    se todos estiverem concluídos, None."""
    ids = [l.rp["id"] for l in analise.linhas]
    i = ids.index(atual_id)
    for l in analise.linhas[i + 1:] + analise.linhas[:i]:
        if l.recorre and l.rp["status"] != "conferido":
            return l.rp["id"]
    return None


def ir(rp_id: int) -> None:
    st.session_state[SEL] = rp_id


def tela_pacientes() -> None:
    if not analise.linhas:
        mensagem("Nenhum paciente no recurso ainda. Importe a planilha do hospital na aba <b>Importar</b>, à esquerda.")
        return
    feitos = sum(1 for l in analise.recorrem if l.rp["status"] == "conferido")
    st.progress(feitos / max(1, len(analise.recorrem)),
                text=f"Análise do recurso: {feitos} de {len(analise.recorrem)} paciente(s) concluído(s)")
    st.dataframe(pd.DataFrame([{
        "Nº": l.numero, "Paciente": l.iniciais, "Recorre": "sim" if l.recorre else "não",
        "Glosa inicial": brl(l.glosa_regular), "Recursado": brl(l.valor_recursado),
        "Glosa mantida": brl(l.mantida) if l.recorre else "—", "Aprovado": brl(l.revertido) if l.recorre else "—",
        "Situação": recurso.STATUS_PACIENTE[l.rp["status"]] if l.recorre else "fora do recurso",
    } for l in analise.linhas]), hide_index=True, width="stretch")

    ids = [l.rp["id"] for l in analise.linhas]
    if (destino := st.session_state.pop(IR_PARA, None)) in ids:
        st.session_state[SEL] = destino
    if st.session_state.get(SEL) not in ids:   # primeiro que falta analisar
        st.session_state[SEL] = next((l.rp["id"] for l in analise.recorrem if l.rp["status"] != "conferido"), ids[0])
    idx = ids.index(st.session_state[SEL])

    secao("Analisar paciente", "person")
    c1, c2, c3 = st.columns([3.4, 1, 1], vertical_alignment="bottom")
    rotulos = {l.rp["id"]: rotulo(l) for l in analise.linhas}
    c1.selectbox("Paciente", ids, format_func=rotulos.get, key=SEL)
    c2.button("Anterior", disabled=idx == 0, width="stretch", icon=":material/chevron_left:",
              on_click=ir, args=(ids[max(0, idx - 1)],), help="Paciente anterior (sem salvar)")
    c3.button("Próximo", disabled=idx == len(ids) - 1, width="stretch", icon=":material/chevron_right:",
              icon_position="right", on_click=ir, args=(ids[min(len(ids) - 1, idx + 1)],),
              help="Próximo paciente (sem salvar)")
    painel(analise.linhas[idx])


def painel(l) -> None:
    rp_id = l.rp["id"]
    k = lambda nome: f"{nome}__rp{rp_id}"   # noqa: E731  (sufixo próprio: limpo depois de salvar)
    concluido = l.rp["status"] == "conferido"
    st.markdown(f'<div class="gx-paciente-sub">'
                f'{tag(recurso.STATUS_PACIENTE[l.rp["status"]] if l.recorre else "Não recorre", TAG_STATUS[l.rp["status"]] if l.recorre else "neutro")}'
                f'<span><b>nº {l.numero} – {l.iniciais}</b></span> · <span>{l.caso.pacote.nome}</span> · '
                f'<span>glosa inicial <b>{brl(l.glosa_regular)}</b></span> · '
                f'<span>mantida <b>{brl(l.mantida) if l.recorre else "—"}</b></span> · '
                f'<span>aprovado <b>{brl(l.revertido) if l.recorre else "—"}</b></span></div>',
                unsafe_allow_html=True)
    for a in l.avisos:
        mensagem(a, "alerta")

    with st.form(k("paciente"), border=True):
        secao("Dados do recurso", "receipt_long")
        c1, c2 = st.columns([1, 2])
        recorre = c1.toggle("Recorre", value=l.recorre, disabled=fechado)
        valor = c1.number_input("Valor recursado (R$)", 0.0, value=float(l.valor_recursado), step=0.01,
                                format="%.2f", disabled=fechado)
        c1.caption(f"Glosa da conta regular: {brl(l.glosa_regular)}")
        inicial = c2.text_area("Análise Técnica Inicial", l.rp.get("analise_inicial") or "", height=110,
                               disabled=fechado)
        justif = c2.text_area("Recurso de Glosa (o que o hospital diz)", l.rp.get("justificativa_hospital") or "",
                              height=80, disabled=fechado)

        novos = {}
        if l.recorre:
            secao("Documentos no recurso", "description")
            st.caption("Marque como cada documento ficou com o que chegou no recurso. \"Como no regular\" mantém a "
                       "conferência da conta regular.")
            for d in P.documentos_do_pacote(l.caso.pacote.id):
                reg = l.caso_regular.docs.get(d.id) or {}
                atual = l.caso.docs.get(d.id) or {}
                mudou = (atual.get("status") != reg.get("status")
                         or atual.get("data_documento") != reg.get("data_documento"))
                d1, d2, d3, d4 = st.columns([2.2, 1.3, 1.2, 2])
                d1.markdown(f"**{d.nome}**  \n<small>regular: {TXT.get(reg.get('status'), reg.get('status'))}"
                            f"{' · ' + str(reg.get('data_documento')) if reg.get('data_documento') else ''}</small>",
                            unsafe_allow_html=True)
                escolha = d2.selectbox(
                    "Situação no recurso", OPC, key=k(f"st_{d.id}"), label_visibility="collapsed", disabled=fechado,
                    index=OPC.index(atual.get("status")) if mudou and atual.get("status") in OPC else 0,
                    format_func=lambda o: TXT.get(o, o))
                dt = d3.date_input("Data", para_data(atual.get("data_documento")), format="DD/MM/YYYY",
                                   key=k(f"dt_{d.id}"), label_visibility="collapsed", disabled=fechado)
                motivo = d4.text_input("Motivo (se irregular)", atual.get("motivo_irregularidade") or "",
                                       key=k(f"mo_{d.id}"), label_visibility="collapsed",
                                       placeholder="motivo, se irregular", disabled=fechado)
                if escolha == OPC[0]:
                    novos[d.id] = {c: reg.get(c) for c in ("status", "data_documento", "motivo_irregularidade",
                                                           "observacao")}
                else:
                    novos[d.id] = {"status": escolha, "data_documento": dt.isoformat() if dt else None,
                                   "motivo_irregularidade": motivo if escolha == "irregular" else None,
                                   "observacao": reg.get("observacao")}

            secao("Análise Técnica do Recurso de Glosa", "edit_note")
            if l.texto_desatualizado:
                mensagem("O texto editado foi feito sobre um rascunho que mudou depois (documentos ou decisões). "
                         "Revise.", "alerta")
            manual = l.rp.get("observacao_final") is not None
            st.caption(("Texto escrito à mão. " if manual else "Texto automático: acompanha os documentos e as "
                        "decisões até você editar. ") + f"Rascunho atual: {l.rascunho}")
            texto = st.text_area("Texto que vai na planilha e no relatório", l.texto_recurso, height=140,
                                 disabled=fechado, key=k("texto"))
            voltar_auto = st.checkbox("Descartar o texto escrito à mão e voltar ao automático", key=k("auto"),
                                      disabled=fechado) if manual else False
        else:
            texto, voltar_auto = l.texto_recurso, False
            st.caption("Paciente fora do recurso (aceitou a glosa). Ligue \"Recorre\" e salve para analisar.")

        # barra fixa no pé da tela: mostra o paciente aberto e grava sem precisar rolar
        with st.container(key="gx_acoes"):
            s0, s1, s2 = st.columns([1.9, 0.9, 1.5], vertical_alignment="center")
            s0.markdown(f"**nº {l.numero} – {l.iniciais}**  \n<small>{rotulo(l).split(' · ')[-1]} · paciente "
                        f"{[x.rp['id'] for x in analise.linhas].index(rp_id) + 1} de {len(analise.linhas)}</small>",
                        unsafe_allow_html=True)
            salvar = s1.form_submit_button("Salvar", width="stretch", icon=":material/save:", disabled=fechado)
            if concluido:
                reabrir = s2.form_submit_button("Reabrir análise", width="stretch", icon=":material/lock_open:",
                                                disabled=fechado)
                concluir = False
            else:
                concluir = s2.form_submit_button("Concluir e próximo", type="primary", width="stretch",
                                                 icon=":material/arrow_forward:", icon_position="right",
                                                 disabled=fechado or not l.recorre,
                                                 help="Grava, marca como concluído e abre o próximo que falta")
                reabrir = False

    if salvar or concluir or reabrir:
        recurso.salvar_paciente(conn, rp_id, {"recorre": int(recorre), "valor_recursado": valor,
                                              "analise_inicial": inicial, "justificativa_hospital": justif},
                                por=por())
        if l.recorre:
            recurso.salvar_documentos(conn, rp_id, novos, por=por())
            if voltar_auto:
                recurso.salvar_texto(conn, rp_id, None, l.rascunho, por=por())
            elif texto.strip() != l.texto_recurso.strip():   # editou: passa a ser texto à mão
                recurso.salvar_texto(conn, rp_id, texto if texto.strip() != l.rascunho.strip() else None,
                                     l.rascunho, por=por())
        if concluir:
            status = "conferido"
        elif reabrir:
            status = "em_conferencia"
        else:
            status = "em_conferencia" if l.rp["status"] == "nao_iniciado" else l.rp["status"]
        recurso.salvar_paciente(conn, rp_id, {"status": status}, por=por())
        for chave in [c for c in st.session_state if isinstance(c, str) and c.endswith(f"__rp{rp_id}")]:
            del st.session_state[chave]   # os campos voltam a mostrar o que foi gravado
        if concluir:
            seguinte = proximo(rp_id)
            if seguinte is None:
                st.session_state["_aviso_rec"] = ("Todos os pacientes do recurso estão concluídos. Feche o recurso "
                                                  "na aba Fechar e baixar.")
            else:
                st.session_state[IR_PARA] = seguinte
            avisar(f"nº {l.numero} – {l.iniciais}: concluído")
        else:
            avisar(f"nº {l.numero} – {l.iniciais}: {'análise reaberta' if reabrir else 'salvo'}")
        st.rerun()

    if not l.recorre:
        return
    secao("Apontamentos com os documentos do recurso", "rule")
    st.dataframe(pd.DataFrame([{
        "Regra": nome_regra(d.ap.regra, P), "Efeito": EFEITOS.get(d.ap.efeito, d.ap.efeito), "Mensagem": d.ap.mensagem,
        "Em risco": brl(d.ap.valor_em_risco), "Decisão": d.decisao or "—", "Valor": brl(d.valor_final),
        "Origem": ORIGEM[d.origem],
    } for d in l.decisoes]), hide_index=True, width="stretch")
    st.caption(f"Glosa recalculada: {brl(l.glosa_recalculada)} · glosa mantida: {brl(l.mantida)} · "
               f"aprovado no recurso: {brl(l.revertido)}. Os apontamentos mudam depois de salvar os documentos.")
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
                        avisar("Decisão gravada")
                        st.rerun()
                if b2.form_submit_button("Voltar à decisão regular/proposta", icon=":material/undo:"):
                    recurso.desfazer_decisao(conn, rp_id, decidiveis[i].ap.chave, por=por())
                    avisar("Decisão desfeita")
                    st.rerun()


# ------------------------------------------------------------------ fechar e saídas
def tela_saidas() -> None:
    secao("Planilha e fechamento", "ios_share")
    pend = analise.pendencias
    if pend and not fechado:
        mensagem("<b>Para fechar o recurso:</b>", "alerta", pend)
    nome_base = (f"{P.contrato.get('prefixo_arquivos') or P.contrato_id}_{comp['rotulo'].replace('/', '-')}_recurso"
                 f"{'' if fechado or not pend else '_RASCUNHO'}")
    c1, c2, c3 = st.columns(3)
    c1.download_button("Baixar planilha do recurso", saida_recurso.exportar(analise, P),
                       file_name=f"{nome_base}.xlsx", mime=MIME, type="primary", icon=":material/download:",
                       width="stretch", disabled=not analise.recorrem)
    if not fechado:
        if c3.button("Fechar recurso", disabled=bool(pend), icon=":material/lock:", width="stretch",
                     help="Trava o recurso e faz cópia do banco"):
            try:
                destino = recurso.fechar(conn, rid, P, por=por())
            except ValueError as e:
                mensagem(str(e), "erro")
            else:
                st.session_state["_aviso_rec"] = "Recurso fechado." + (f" Cópia do banco em {destino.name}."
                                                                       if destino else "")
                avisar("Recurso fechado", "lock")
                st.rerun()
        with c2.popover("Excluir recurso", icon=":material/delete:", width="stretch"):
            st.markdown("Exclui o recurso e tudo o que foi feito nele (com cópia do banco antes). "
                        "A conta regular não muda.")
            if st.button("Confirmar exclusão", type="primary", icon=":material/delete:"):
                recurso.excluir(conn, rid, por=por())
                st.session_state["_aviso_rec"] = "Recurso excluído."
                avisar("Recurso excluído", "delete")
                st.rerun()
    else:
        with c3.popover("Reabrir recurso", icon=":material/lock_open:", width="stretch"):
            motivo = st.text_input("Por que reabrir?", key=f"mot_rec_{rid}")
            if st.button("Confirmar reabertura", type="primary", disabled=not motivo.strip()):
                recurso.reabrir(conn, rid, motivo, por=por())
                st.session_state["_aviso_rec"] = "Recurso reaberto."
                avisar("Recurso reaberto", "lock_open")
                st.rerun()

    secao("Relatório do recurso (texto para o SEI)", "description")
    dados = recurso.dados_relatorio(rec)
    with st.form(f"rel_rec_{rid}", border=True):
        cols = st.columns(2)
        novos_rel = {}
        for i, (chave, rot) in enumerate(relatorio.CAMPOS_RECURSO.items()):
            padrao = dados.get(chave) or (comp.get("processo_sei") if chave == "processo_sigiloso" else "") or ""
            novos_rel[chave] = cols[i % 2].text_input(rot, padrao, disabled=fechado)
        novos_rel[relatorio.CAMPO_INCONSISTENCIAS] = st.text_area(
            "Parágrafo opcional depois da planilha de análise (ex.: planilha do hospital com inconsistências)",
            dados.get(relatorio.CAMPO_INCONSISTENCIAS) or "", disabled=fechado)
        c1, c2 = st.columns(2)
        numero = c1.text_input("Ofício/nº do recurso", rec["numero"] or "", disabled=fechado)
        sei = c2.text_input("SEI do recurso", rec["sei"] or "", disabled=fechado)
        if st.form_submit_button("Salvar dados do relatório", icon=":material/save:", disabled=fechado):
            recurso.salvar_dados(conn, rid, numero, sei, novos_rel)
            avisar("Dados do relatório salvos")
            st.rerun()

    if analise.recorrem:
        dados_rel = relatorio.montar_recurso(conn, rid, P, rascunho=bool(pend) and not fechado, analise=analise)
        texto_rel = relatorio.gerar_html_recurso(dados_rel)
        falta = relatorio.campos_faltando_recurso(dados_rel)
        if falta:
            mensagem("<b>Campos em amarelo no relatório</b>:", "alerta", falta)
        st.download_button("Baixar relatório do recurso (.html)", texto_rel.encode("utf-8"), type="primary",
                           file_name=f"{nome_base}_relatorio_analitico.html", mime="text/html",
                           icon=":material/download:")
        with st.expander("Ver o relatório", icon=":material/visibility:"):
            with st.container(height=650):
                st.html(relatorio.previa(texto_rel))
        with st.expander("Código para colar no SEI (botão de copiar no canto do quadro)", icon=":material/code:"):
            st.code(texto_rel, language="html")


# ------------------------------------------------------------------ IMR do recurso
def tela_imr() -> None:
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


with aba_pac:
    tela_pacientes()
with aba_imp:
    tela_importar()
with aba_saidas:
    tela_saidas()
with aba_imr:
    tela_imr()
