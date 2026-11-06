"""Tela 2 — Lista de pacientes da conferência (seção 7.2).

Busca, filtros e andamento. Clicar num paciente abre a página dele
(paginas/paciente.py).
"""
import json

import pandas as pd
import streamlit as st

from nucleo import servico
from nucleo.banco import linhas as q
from ui_comum import brl, cabecalho, cartoes, competencia_ativa, conexao, mensagem, params

conn, P = conexao(), params()
comp = competencia_ativa()
cid = comp["id"]
ats = servico.atendimentos(conn, cid)

cabecalho(2, "Conferência",
          "Escolha um paciente para conferir os documentos com o prontuário ao lado.")

if msg := st.session_state.pop("_aviso_lista", None):
    mensagem(msg, "sucesso")

# ------------------------------------------------------------------ andamento
cont = {s: sum(1 for a in ats if a["status"] == s) for s in servico.STATUS_ATEND}
feitos = cont["conferido"] + cont["com_pendencia"]
cartoes([
    ("Pacientes", len(ats), f"{feitos} conferidos ({feitos / max(1, len(ats)):.0%})".replace(".", ","), "neutro"),
    ("Não iniciados", cont["nao_iniciado"], "", "neutro" if cont["nao_iniciado"] else "ok"),
    ("Em conferência", cont["em_conferencia"], "", "alerta" if cont["em_conferencia"] else "ok"),
    ("Conferidos", cont["conferido"], "", "ok"),
    ("Com pendência", cont["com_pendencia"], "aguardando documento", "erro" if cont["com_pendencia"] else "ok"),
])

# Apontamentos sem decisão por paciente (uma consulta só)
pend = {r["atendimento_id"]: r["n"] for r in q(conn, """
    SELECT ap.atendimento_id, COUNT(*) n FROM apontamento ap
    JOIN atendimento a ON a.id = ap.atendimento_id
    LEFT JOIN decisao d ON d.atendimento_id = ap.atendimento_id AND d.chave_apontamento = ap.chave AND d.orfa = 0
    WHERE a.competencia_id = ? AND ap.efeito NOT IN ('bloqueio') AND d.id IS NULL
    GROUP BY ap.atendimento_id""", (cid,))}

# ------------------------------------------------------------------ busca e filtros
c1, c2, c3, c4 = st.columns([2.2, 1.3, 1.3, 1.2], vertical_alignment="bottom")
busca = c1.text_input("Buscar por nome, chave SISREG ou AIH", key="busca_pac", placeholder="Ex.: SILVA ou 4512...")
filtro_pac = c2.selectbox("Pacote", ["Todos"] + [p.nome for p in P.pacotes.values()], key="filtro_pac")
filtro_st = c3.selectbox("Situação", ["Todas"] + list(servico.STATUS_ATEND.values()), key="filtro_st")
so_pend = c4.toggle("Só com apontamentos sem decisão", key="filtro_pend")

vis = []
for a in ats:
    corr = json.loads(a["correcoes"] or "{}")
    nome = corr.get("nome") or a["nome"]
    termo = busca.strip().upper()
    if termo and termo not in nome.upper() and termo not in (a["chave_sisreg"] or "") \
            and termo not in (a["aih_planilha"] or ""):
        continue
    if filtro_pac != "Todos" and P.pacotes[a["pacote_id"]].nome != filtro_pac:
        continue
    if filtro_st != "Todas" and servico.STATUS_ATEND[a["status"]] != filtro_st:
        continue
    if so_pend and not pend.get(a["id"]):
        continue
    vis.append((a, nome))

# ------------------------------------------------------------------ lista
st.caption(f"{len(vis)} de {len(ats)} pacientes. Clique numa linha para abrir o paciente.")
if not vis:
    mensagem("Nenhum paciente com esses filtros.")
    st.stop()

df = pd.DataFrame([{
    "Nº": a["ordem"], "Nome": nome, "Pacote": P.pacotes[a["pacote_id"]].nome,
    "Chave SISREG": a["chave_sisreg"], "AIH": a["aih_planilha"], "Cobrado": brl(a["valor_cobrado"]),
    "Situação": servico.STATUS_ATEND[a["status"]], "Sem decisão": pend.get(a["id"], 0),
} for a, nome in vis])

# A chave muda a cada abertura para a seleção antiga não reabrir o paciente ao voltar.
versao = st.session_state.setdefault("lista_versao", 0)
sel = st.dataframe(df, hide_index=True, width="stretch", height=min(38 * (len(df) + 1) + 4, 640),
                   on_select="rerun", selection_mode="single-row", key=f"lista_{cid}_{versao}",
                   column_config={"Nº": st.column_config.NumberColumn(width=50),
                                  "Nome": st.column_config.TextColumn(width="large"),
                                  "Sem decisão": st.column_config.NumberColumn(width=100)})
if sel and sel.selection.rows:
    st.session_state["at_id"] = vis[sel.selection.rows[0]][0]["id"]
    st.session_state["lista_ids"] = [a["id"] for a, _ in vis]
    st.session_state["lista_versao"] = versao + 1
    st.switch_page("paginas/paciente.py")
