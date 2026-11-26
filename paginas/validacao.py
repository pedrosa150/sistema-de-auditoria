"""Tela 3 — Validação: regras e decisões do auditor (seção 7.3)."""
import html
import json

import pandas as pd
import streamlit as st

from nucleo import servico
from nucleo.banco import linhas as q
from nucleo.regras import DECISAO_PROPOSTA, EFEITOS, nome_regra
from nucleo.saida_analise import MESES
from nucleo import acesso
from ui_comum import (aviso_fechada, brl, cabecalho, cartoes, competencia_ativa, conexao, conexao_acesso, mensagem,
                      params, por, secao, sem_markdown)

conn, P = conexao(), params()
comp = competencia_ativa()
cid = comp["id"]

cabecalho(3, "Validação",
          "O sistema aplica as regras do contrato e propõe um efeito para cada apontamento. "
          "Você glosa ou aceita. Decidir diferente do proposto exige justificativa.")

fechada = aviso_fechada(comp)
validada_em = comp.get("validada_em")
b1, b2 = st.columns([1.2, 3], vertical_alignment="center")
if b1.button("Revalidar competência" if validada_em else "Validar competência",
             type="secondary" if validada_em else "primary", width="stretch", disabled=fechada,
             icon=":material/refresh:" if validada_em else ":material/play_arrow:",
             help="Roda as regras de novo em todos os pacientes (as decisões já tomadas são mantidas)"):
    with st.spinner("Aplicando regras..."):
        n = servico.validar_competencia(conn, cid, P)
    st.session_state["_aviso_val"] = f"Validação concluída: {n} apontamentos gerados."
    st.rerun()

b2.caption(f"Última validação: {validada_em[:16].replace('T', ' às ')}" if validada_em else
           "Ainda não validada: confira os pacientes e clique em Validar.")

if msg := st.session_state.pop("_aviso_val", None):
    mensagem(msg, "sucesso")
if erros_val := st.session_state.pop("_erros_val", None):
    mensagem(f"<b>{len(erros_val)} apontamento(s) não foram decididos:</b>", "erro", erros_val[:20])

todos = q(conn, "SELECT ap.*, a.nome, a.ordem, a.pacote_id, a.correcoes FROM apontamento ap"
                " JOIN atendimento a ON a.id = ap.atendimento_id WHERE a.competencia_id=? ORDER BY a.ordem, ap.regra", (cid,))
decs = {(d["atendimento_id"], d["chave_apontamento"]): d for d in
        q(conn, "SELECT d.* FROM decisao d JOIN atendimento a ON a.id=d.atendimento_id WHERE a.competencia_id=?", (cid,))}
if not todos:
    mensagem("Competência ainda não validada. Confira os pacientes na etapa <b>Conferência</b> e clique em "
             "<b>Validar competência</b>.")
    st.stop()


def decisao_de(ap):
    """Decisão que vale para o apontamento (órfã ou desatualizada não vale)."""
    d = decs.get((ap["atendimento_id"], ap["chave"]))
    return d if servico.decisao_vigente(d) else None


def desatualizada_de(ap):
    d = decs.get((ap["atendimento_id"], ap["chave"]))
    return d if d and not d["orfa"] and d["desatualizada"] else None


pend = [a for a in todos if a["efeito"] != "bloqueio" and not decisao_de(a)]
bloq = [a for a in todos if a["efeito"] == "bloqueio"]
orfas = [d for d in decs.values() if d["orfa"]]
glosa_dec = sum(d["valor_final"] or 0 for d in decs.values() if d["decisao"] == "glosar" and not d["orfa"])
n_desat = sum(1 for d in decs.values() if not d["orfa"] and d["desatualizada"])

cartoes([
    ("Apontamentos", len(todos), "", "neutro", "flag"),
    ("Sem decisão", len(pend), (f"{n_desat} desatualizada(s)" if n_desat else "a decidir") if pend
     else "tudo decidido", "alerta" if pend else "ok", "pending_actions"),
    ("Bloqueios", len(bloq), "corrigir na conferência" if bloq else "nenhum", "erro" if bloq else "ok", "block"),
    ("Decisões órfãs", len(orfas), "revisar" if orfas else "nenhuma", "alerta" if orfas else "ok", "link_off"),
    ("Glosa decidida", brl(glosa_dec), "soma das decisões", "", "content_cut"),
])

# ------------------------------------------------------------------ confirmar todos
# Decisão desatualizada (o apontamento mudou depois de decidido) fica de fora: pede olhar caso a caso.
confirmaveis = [a for a in pend if not desatualizada_de(a)]
if confirmaveis:
    glosa_conf = sum(a["valor_em_risco"] or 0 for a in confirmaveis if DECISAO_PROPOSTA[a["efeito"]] != "aceitar")
    nome_comp = f"{MESES[int(comp['mes']) - 1].capitalize()}/{comp['ano']}"
    n_total = len({a["atendimento_id"] for a in confirmaveis if a["efeito"] == "glosa_total"})
    with st.popover(f"Confirmar o proposto em todos sem decisão de {nome_comp} ({len(confirmaveis)})",
                    icon=":material/done_all:", disabled=fechada):
        st.markdown(f"### Competência {nome_comp}")
        st.markdown(f"Grava a decisão proposta pelo sistema em **{len(confirmaveis)} apontamento(s)** sem decisão "
                    f"(glosa de até **{brl(glosa_conf)}**). As decisões que você já salvou não mudam.")
        if n_total:
            mensagem(f"<b>{n_total} paciente(s) com glosa total proposta</b> (documento geral ausente, por exemplo). "
                     "Confira se é isso mesmo antes de confirmar.", "alerta")
        if len(pend) > len(confirmaveis):
            st.caption(f"{len(pend) - len(confirmaveis)} decisão(ões) desatualizada(s) ficam de fora: decida caso a caso.")
        if st.button("Confirmar", type="primary", key="conf_todos", icon=":material/check:"):
            ok, erros = 0, []
            with st.spinner("Gravando decisões..."):
                for a in confirmaveis:
                    try:
                        servico.decidir(conn, a["atendimento_id"], a, DECISAO_PROPOSTA[a["efeito"]], None, None, P,
                                        por=por())
                        ok += 1
                    except ValueError as e:
                        erros.append(f"{a['ordem']}. {a['nome']}: {e}")
            acesso.registrar(conn, por(), "decidiu_em_lote", competencia_id=cid,
                             detalhe=f"{ok} confirmados com a decisão proposta", conn_acesso=conexao_acesso())
            st.session_state["_aviso_val"] = f"{ok} apontamento(s) confirmados com a decisão proposta."
            if erros:
                st.session_state["_erros_val"] = erros
            st.rerun()

# ------------------------------------------------------------------ resumo por regra
por_regra = {}
for a in todos:
    r = por_regra.setdefault(a["regra"], {"n": 0, "pend": 0, "valor": 0.0, "efeito": a["efeito"]})
    r["n"] += 1
    r["valor"] += a["valor_em_risco"] or 0
    if a in pend:
        r["pend"] += 1
with st.expander("Resumo por regra", icon=":material/bar_chart:"):
    st.dataframe(pd.DataFrame([{"Regra": nome_regra(k), "Efeito proposto": EFEITOS.get(v["efeito"]), "Apontamentos": v["n"],
                                "Sem decisão": v["pend"], "Valor em risco": brl(v["valor"])}
                               for k, v in sorted(por_regra.items())]),
                 hide_index=True, width="stretch")

# ------------------------------------------------------------------ ação em lote
with st.expander("Decidir em lote (ex.: espermograma ausente em todas as vasectomias)", icon=":material/done_all:"):
    regras_pend = sorted({a["regra"] for a in pend})
    if not regras_pend:
        st.caption("Nada pendente.")
    else:
        # Regra e filtro ficam fora do formulário: mudam na hora e a lista de alvos acompanha (plano A7).
        c1, c2 = st.columns(2)
        regra = c1.selectbox("Regra", regras_pend, key="lote_regra",
                             format_func=lambda r: f"{nome_regra(r)} — {por_regra[r]['pend']} pendentes")
        grupo = lambda a: a["mensagem"].split(":")[0]
        alvo_regra = [a for a in pend if a["regra"] == regra]
        msgs = sorted({grupo(a) for a in alvo_regra})
        filtro_msg = c2.selectbox("Filtrar pela mensagem", ["(todas)"] + msgs, key=f"lote_msg_{regra}")
        alvo = [a for a in alvo_regra if filtro_msg == "(todas)" or grupo(a) == filtro_msg]
        st.caption(f"{len(alvo)} apontamento(s) serão decididos.")
        with st.form("lote", border=False):
            c1, c2 = st.columns(2)
            dec = c1.radio("Decisão", ["Efeito proposto", "Glosar", "Aceitar"], horizontal=True)
            just = c2.text_input("Justificativa (obrigatória se contrariar o proposto)")
            if st.form_submit_button("Aplicar decisão em lote", type="primary", disabled=fechada or not alvo,
                                     icon=":material/done_all:"):
                ok, erros = 0, []
                for a in alvo:
                    d = DECISAO_PROPOSTA[a["efeito"]] if dec == "Efeito proposto" else dec.lower()
                    try:
                        servico.decidir(conn, a["atendimento_id"], a, d, None, just or None, P, por=por())
                        ok += 1
                    except ValueError as e:
                        erros.append(f"{a['ordem']}. {a['nome']}: {e}")
                acesso.registrar(conn, por(), "decidiu_em_lote", competencia_id=cid,
                                 detalhe=f"{ok} · {nome_regra(regra)} · {dec}", conn_acesso=conexao_acesso())
                st.session_state["_aviso_val"] = f"{ok} apontamentos decididos em lote."
                if erros:   # guardados para sobreviver ao recarregamento da página
                    st.session_state["_erros_val"] = erros
                st.rerun()

# ------------------------------------------------------------------ órfãs
if orfas:
    with st.expander(f"Decisões órfãs ({len(orfas)}): o apontamento deixou de existir após a correção do dado",
                     expanded=True):
        ats_por_id = {a["id"]: a for a in servico.atendimentos(conn, cid)}
        for d in orfas:
            at = ats_por_id.get(d["atendimento_id"])
            c1, c2 = st.columns([5, 1], vertical_alignment="center")
            c1.markdown(f"**{at['ordem']}. {sem_markdown(at['nome'])}** · {nome_regra(d['regra'])} · {d['decisao']} "
                        f"{sem_markdown(brl(d['valor_final']))} · "
                        f"_{sem_markdown(d['justificativa'] or 'sem justificativa')}_")
            if c2.button("Descartar", key=f"orf_{d['id']}", width="stretch", disabled=fechada):
                servico.desfazer_decisao(conn, d["atendimento_id"], d["chave_apontamento"], P, por=por())
                st.rerun()

# ------------------------------------------------------------------ lista por paciente
secao("Apontamentos por paciente", "person_search")
with st.container(border=True, key="gx_filtros_val"):
    mostrar = st.segmented_control("Mostrar", ["Sem decisão", "Bloqueios", "Decididos", "Todos"], default="Sem decisão",
                                   key="val_mostrar") or "Sem decisão"
    c1, c2 = st.columns([2, 1])
    regras_sel = c1.multiselect("Regras", sorted(por_regra, key=nome_regra), format_func=nome_regra,
                                placeholder="Todas as regras")
    pac_sel = c2.selectbox("Pacote", ["Todos"] + [p.curto for p in P.pacotes.values()])


def passa(a):
    if regras_sel and a["regra"] not in regras_sel:
        return False
    if pac_sel != "Todos" and P.pacotes[a["pacote_id"]].curto != pac_sel:
        return False
    if mostrar == "Sem decisão":
        return a in pend
    if mostrar == "Bloqueios":
        return a["efeito"] == "bloqueio"
    if mostrar == "Decididos":
        return decisao_de(a) is not None
    return True


grupos: dict[int, list] = {}
for a in todos:
    if passa(a):
        grupos.setdefault(a["atendimento_id"], []).append(a)

if not grupos:
    mensagem("Nada para mostrar com esse filtro.", "sucesso")
    st.stop()

POR_PAGINA = 15
paginas = (len(grupos) - 1) // POR_PAGINA + 1
chave_pg = f"val_pg_{mostrar}_{len(grupos)}"          # volta para a página 1 quando o filtro muda
pg = min(st.session_state.get(chave_pg, 1), paginas)


def paginacao(onde: str) -> None:
    if paginas <= 1:
        st.caption(f"{len(grupos)} paciente(s)")
        return
    c1, c2, c3 = st.columns([1, 2, 1], vertical_alignment="center")
    if c1.button("Anterior", key=f"pg_ant_{onde}", disabled=pg <= 1, icon=":material/chevron_left:", width="stretch"):
        st.session_state[chave_pg] = pg - 1
        st.rerun()
    c2.markdown(f'<div style="text-align:center" class="gx-lin-sub">Página <b>{pg}</b> de {paginas} · '
                f'{len(grupos)} pacientes</div>', unsafe_allow_html=True)
    if c3.button("Próxima", key=f"pg_prox_{onde}", disabled=pg >= paginas, icon=":material/chevron_right:",
                 icon_position="right", width="stretch"):
        st.session_state[chave_pg] = pg + 1
        st.rerun()


paginacao("topo")
ids_pag = list(grupos)[(pg - 1) * POR_PAGINA: pg * POR_PAGINA]

OPC = ["glosar", "aceitar"]
ROT = {"glosar": "Glosar", "aceitar": "Aceitar", "glosar_total": "Glosar o total"}
# Alerta sem item (R29, boletim ilegível...): quando o auditor glosa, é sempre o total do paciente (Pedro, 26/11/2026;
# revisão v6, N.2). "Glosar o total" grava o total cobrado, e o cálculo trata como glosa total (GACAC item a item).

for at_id in ids_pag:
    aps = grupos[at_id]
    a0 = aps[0]
    nome = json.loads(a0["correcoes"] or "{}").get("nome") or a0["nome"]
    n_pend = sum(1 for a in aps if a in pend)
    risco = sum(a["valor_em_risco"] or 0 for a in aps)
    situacao = f"{n_pend} sem decisão" if n_pend else "decidido"
    tem_bloq = any(a["efeito"] == "bloqueio" for a in aps)
    titulo = (f"{a0['ordem']}. {nome}  ·  {P.pacotes[a0['pacote_id']].curto}  ·  {len(aps)} apontamento(s)  ·  "
              f"{situacao}  ·  em risco {brl(risco)}")
    icone_exp = ":material/block:" if tem_bloq else (":material/pending_actions:" if n_pend else ":material/check_circle:")
    with st.expander(titulo, expanded=n_pend > 0 and len(ids_pag) <= 5, icon=icone_exp):
        if st.button("Abrir o paciente na conferência", key=f"abrir_{at_id}", type="tertiary",
                     icon=":material/open_in_new:"):
            st.session_state["at_id"] = at_id
            st.switch_page("paginas/paciente.py")
        decidiveis = [a for a in aps if a["efeito"] != "bloqueio"]
        for a in aps:
            if a["efeito"] == "bloqueio":
                mensagem(f"<b>{nome_regra(a['regra'])}</b> · {a['mensagem']} Corrija na etapa Conferência.", "erro")
        if not decidiveis:
            continue
        with st.form(f"dec_{at_id}", border=False):
            entradas = []
            for a in decidiveis:
                d = decisao_de(a)
                velha = desatualizada_de(a)
                proposto = DECISAO_PROPOSTA[a["efeito"]]
                if velha:
                    q_antes, q_agora = velha["qtd_proposta"] or 0, a["qtd"] or 0
                    mensagem(f"<b>Decisão desatualizada.</b> Antes: {ROT[velha['decisao']].lower()} "
                             f"{brl(velha['valor_final'])} sobre {brl(velha['valor_proposto'])}"
                             f"{f' ({q_antes} un.)' if q_antes else ''}. Agora o apontamento é de "
                             f"{brl(a['valor_em_risco'])}{f' ({q_agora} un.)' if q_agora else ''}. Decida de novo.",
                             "alerta")
                    d = None
                st.markdown(f"**{nome_regra(a['regra'])}** · {EFEITOS[a['efeito']]} — {html.escape(a['mensagem'])}  \n"
                            f"<span style='color:var(--sub);font-size:0.82em'>{a['clausula']}"
                            f"{' · valor em risco ' + brl(a['valor_em_risco']) if a['valor_em_risco'] else ''}"
                            f"{' · decidido em ' + d['decidido_em'].replace('T', ' ')[:16] if d else ''}"
                            f"{' por ' + html.escape(d['decidido_por']) if d and d.get('decidido_por') else ''}</span>",
                            unsafe_allow_html=True)
                c1, c2, c3 = st.columns([1.6, 1, 2.4])
                teto = servico.limite_da_decisao(conn, at_id, a)
                opcoes = OPC + (["glosar_total"] if a["efeito"] == "alerta" and not a["item_sigtap"] else [])
                base = d or velha
                atual = base["decisao"] if base else proposto
                if (atual == "glosar" and "glosar_total" in opcoes
                        and float(base["valor_final"] or 0) >= teto - 0.005):
                    atual = "glosar_total"
                escolha = c1.radio("Decisão", opcoes, index=opcoes.index(atual) if atual in opcoes else 0,
                                   format_func=ROT.get, horizontal=True,
                                   key=f"r_{at_id}_{a['id']}", label_visibility="collapsed")
                inicial = float(d["valor_final"] if d and d["decisao"] != "aceitar" else a["valor_em_risco"] or 0)
                valor = c2.number_input("Valor", 0.0, max_value=teto, value=min(inicial, teto),
                                        format="%.2f", key=f"v_{at_id}_{a['id']}", label_visibility="collapsed",
                                        disabled=a["efeito"] == "glosa_total",
                                        help="Glosa total: sempre o total cobrado" if a["efeito"] == "glosa_total"
                                        else f"Valor a glosar, até {brl(teto)} (ignorado em 'Aceitar' e em "
                                             "'Glosar o total')")
                just = c3.text_input("Justificativa", (d or velha or {}).get("justificativa") or "", key=f"j_{at_id}_{a['id']}",
                                     placeholder="Obrigatória se contrariar o proposto",
                                     label_visibility="collapsed")
                entradas.append((a, escolha, valor, just))
            if st.form_submit_button("Salvar decisões deste paciente", type="primary", disabled=fechada,
                                     icon=":material/save:"):
                lote = []
                for a, escolha, valor, just in entradas:
                    if escolha == "glosar_total":   # o valor digitado não vale: trava no total cobrado
                        escolha, valor = "glosar", servico.limite_da_decisao(conn, at_id, a)
                    lote.append((a, escolha, valor, just))
                # tudo ou nada, e só o que mudou (revisão v6, 1.3)
                erros, gravadas = servico.decidir_varias(conn, at_id, lote, P, por=por())
                if erros:
                    mensagem("<b>Nenhuma decisão foi salva.</b> Corrija e salve de novo:", "erro", erros)
                else:
                    st.session_state["_aviso_val"] = (f"Decisões de {nome} salvas ({gravadas} alterada(s))."
                                                      if gravadas else f"Nada mudou nas decisões de {nome}.")
                    st.rerun()

paginacao("fim")
