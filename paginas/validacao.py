"""Tela 3 — Validação: regras e decisões do auditor (seção 7.3)."""
import json

import streamlit as st

from nucleo import servico
from nucleo.banco import linhas as q
from nucleo.regras import DECISAO_PROPOSTA, EFEITOS
from ui_comum import brl, competencia_ativa, conexao, params

conn, P = conexao(), params()
comp = competencia_ativa()
cid = comp["id"]

st.title("⚖️ Validação")
st.caption("Passos 3 e 4: o sistema aplica as regras e propõe; você glosa, aceita ou sobrestá cada apontamento. "
           "Contrariar o efeito proposto exige justificativa.")

c1, c2 = st.columns([1, 3])
if c1.button("▶️ Validar competência", type="primary", help="Roda as 23 regras em todos os pacientes"):
    with st.spinner("Aplicando regras..."):
        n = servico.validar_competencia(conn, cid, P)
    st.toast(f"{n} apontamentos gerados.")
    st.rerun()

todos = q(conn, "SELECT ap.*, a.nome, a.ordem, a.pacote_id, a.correcoes FROM apontamento ap"
                " JOIN atendimento a ON a.id = ap.atendimento_id WHERE a.competencia_id=? ORDER BY a.ordem, ap.regra", (cid,))
decs = {(d["atendimento_id"], d["chave_apontamento"]): d for d in
        q(conn, "SELECT d.* FROM decisao d JOIN atendimento a ON a.id=d.atendimento_id WHERE a.competencia_id=?", (cid,))}
if not todos:
    c2.info("Ainda não validada. Confira os pacientes (tela 2) e clique em **Validar competência**.")
    st.stop()


def decisao_de(ap):
    d = decs.get((ap["atendimento_id"], ap["chave"]))
    return d if d and not d["orfa"] else None


pend = [a for a in todos if a["efeito"] != "bloqueio" and not decisao_de(a)]
bloq = [a for a in todos if a["efeito"] == "bloqueio"]
orfas = [d for d in decs.values() if d["orfa"]]
glosa_dec = sum(d["valor_final"] or 0 for d in decs.values() if d["decisao"] == "glosar" and not d["orfa"])

m = st.columns(5)
m[0].metric("Apontamentos", len(todos))
m[1].metric("Sem decisão", len(pend))
m[2].metric("Bloqueios", len(bloq), help="Corrigir na conferência (R00 = paciente não conferido; R22 = datas impossíveis)")
m[3].metric("Decisões órfãs", len(orfas))
m[4].metric("Glosa decidida (bruta)", brl(glosa_dec))

# ------------------------------------------------------------------ resumo por regra
por_regra = {}
for a in todos:
    r = por_regra.setdefault(a["regra"], {"n": 0, "pend": 0, "valor": 0.0, "efeito": a["efeito"]})
    r["n"] += 1
    r["valor"] += a["valor_em_risco"] or 0
    if a in pend:
        r["pend"] += 1
with st.expander("Resumo por regra", expanded=False):
    st.dataframe([{"Regra": k, "Efeito": EFEITOS.get(v["efeito"]), "Apontamentos": v["n"], "Sem decisão": v["pend"],
                   "Valor em risco": brl(v["valor"])} for k, v in sorted(por_regra.items())],
                 hide_index=True, use_container_width=True)

# ------------------------------------------------------------------ ação em lote
with st.expander("⚡ Ação em lote (ex.: espermograma ausente em todas as vasectomias)", expanded=False):
    regras_pend = sorted({a["regra"] for a in pend})
    if not regras_pend:
        st.caption("Nada pendente.")
    else:
        with st.form("lote"):
            c1, c2 = st.columns(2)
            regra = c1.selectbox("Regra", regras_pend, format_func=lambda r: f"{r} — {por_regra[r]['pend']} pendentes")
            alvo = [a for a in pend if a["regra"] == regra]
            msgs = sorted({a["mensagem"].split(":")[0] for a in alvo})
            filtro_msg = c2.selectbox("Filtrar pela mensagem", ["(todas)"] + msgs)
            c1, c2 = st.columns(2)
            dec = c1.radio("Decisão", ["efeito proposto", "glosar", "aceitar", "sobrestar"], horizontal=True)
            just = c2.text_input("Justificativa (obrigatória se contrariar o proposto)")
            if st.form_submit_button("Aplicar", type="primary"):
                ok, erro = 0, None
                for a in alvo:
                    if filtro_msg != "(todas)" and not a["mensagem"].startswith(filtro_msg):
                        continue
                    d = DECISAO_PROPOSTA[a["efeito"]] if dec == "efeito proposto" else dec
                    try:
                        servico.decidir(conn, a["atendimento_id"], a, d, None, just or None, P)
                        ok += 1
                    except ValueError as e:
                        erro = str(e)
                if erro:
                    st.error(erro)
                st.session_state["_aviso_val"] = f"{ok} apontamentos decididos em lote."
                st.rerun()

if msg := st.session_state.pop("_aviso_val", None):
    st.success(msg)

# ------------------------------------------------------------------ órfãs
if orfas:
    with st.expander(f"🔗 {len(orfas)} decisão(ões) órfã(s) — o apontamento sumiu após correção do dado", expanded=True):
        for d in orfas:
            at = next((a for a in servico.atendimentos(conn, cid) if a["id"] == d["atendimento_id"]), None)
            c1, c2 = st.columns([5, 1])
            c1.write(f"**{at['ordem']}. {at['nome']}** · {d['regra']} · {d['decisao']} {brl(d['valor_final'])} · "
                     f"_{d['justificativa'] or ''}_ · `{d['chave_apontamento']}`")
            if c2.button("Descartar", key=f"orf_{d['id']}"):
                servico.desfazer_decisao(conn, d["atendimento_id"], d["chave_apontamento"], P)
                st.rerun()

# ------------------------------------------------------------------ lista por paciente
st.subheader("Apontamentos por paciente")
c1, c2, c3 = st.columns([1.3, 1.5, 1])
mostrar = c1.radio("Mostrar", ["Sem decisão", "Todos", "Bloqueios", "Decididos"], horizontal=True)
regras_sel = c2.multiselect("Regras", sorted(por_regra), placeholder="todas")
pac_sel = c3.selectbox("Pacote", ["Todos"] + [p.nome for p in P.pacotes.values()])


def passa(a):
    if regras_sel and a["regra"] not in regras_sel:
        return False
    if pac_sel != "Todos" and P.pacotes[a["pacote_id"]].nome != pac_sel:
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
    st.success("Nada para mostrar com esse filtro.")
    st.stop()

POR_PAGINA = 15
paginas = (len(grupos) - 1) // POR_PAGINA + 1
pg = st.number_input(f"Página (de {paginas}) · {len(grupos)} pacientes", 1, paginas, 1) if paginas > 1 else 1
ids_pag = list(grupos)[(pg - 1) * POR_PAGINA: pg * POR_PAGINA]

OPC = ["glosar", "aceitar", "sobrestar"]
ROT = {"glosar": "Glosar", "aceitar": "Aceitar", "sobrestar": "Sobrestar"}

for at_id in ids_pag:
    aps = grupos[at_id]
    a0 = aps[0]
    nome = json.loads(a0["correcoes"] or "{}").get("nome") or a0["nome"]
    n_pend = sum(1 for a in aps if a in pend)
    risco = sum(a["valor_em_risco"] or 0 for a in aps)
    titulo = f"{a0['ordem']}. {nome} · {P.pacotes[a0['pacote_id']].nome} · {len(aps)} apontamento(s)" \
             f"{f' · {n_pend} sem decisão' if n_pend else ' · ✅'} · em risco {brl(risco)}"
    with st.expander(titulo, expanded=n_pend > 0 and len(ids_pag) <= 5):
        if st.button("Abrir na conferência", key=f"abrir_{at_id}"):
            st.session_state["at_id"] = at_id
            st.switch_page("paginas/conferencia.py")
        decidiveis = [a for a in aps if a["efeito"] != "bloqueio"]
        for a in aps:
            if a["efeito"] == "bloqueio":
                st.error(f"**{a['regra']}** · {a['mensagem']} _(corrija na conferência)_")
        if not decidiveis:
            continue
        with st.form(f"dec_{at_id}"):
            entradas = []
            for a in decidiveis:
                d = decisao_de(a)
                proposto = DECISAO_PROPOSTA[a["efeito"]]
                st.markdown(f"**{a['regra']}** · {EFEITOS[a['efeito']]} · {a['mensagem']}  \n"
                            f"<span style='color:gray;font-size:0.85em'>{a['clausula']}"
                            f"{' · valor em risco ' + brl(a['valor_em_risco']) if a['valor_em_risco'] else ''}"
                            f"{' · decidido em ' + d['decidido_em'] if d else ''}</span>", unsafe_allow_html=True)
                c1, c2, c3 = st.columns([1.6, 1, 2.4])
                atual = d["decisao"] if d else proposto
                escolha = c1.radio("Decisão", OPC, index=OPC.index(atual), format_func=ROT.get, horizontal=True,
                                   key=f"r_{at_id}_{a['id']}", label_visibility="collapsed")
                valor = c2.number_input("Valor", 0.0, value=float(d["valor_final"] if d and d["decisao"] != "aceitar"
                                                                   else a["valor_em_risco"] or 0),
                                        format="%.2f", key=f"v_{at_id}_{a['id']}", label_visibility="collapsed",
                                        help="Valor a glosar/sobrestar (ignorado em 'aceitar')")
                just = c3.text_input("Justificativa", d["justificativa"] if d else "", key=f"j_{at_id}_{a['id']}",
                                     placeholder="obrigatória se contrariar o proposto",
                                     label_visibility="collapsed")
                entradas.append((a, escolha, valor, just))
            if st.form_submit_button("Salvar decisões deste paciente", type="primary"):
                erros = []
                for a, escolha, valor, just in entradas:
                    try:
                        servico.decidir(conn, at_id, a, escolha, valor, just, P)
                    except ValueError as e:
                        erros.append(f"{a['regra']}: {e}")
                if erros:
                    st.error(" · ".join(erros))
                else:
                    st.session_state["_aviso_val"] = f"Decisões de {nome} salvas."
                    st.rerun()
