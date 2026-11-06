"""Peças compartilhadas pelas telas (conexão, parâmetros, competência ativa)."""
from __future__ import annotations

import streamlit as st

from nucleo import banco, servico
from nucleo.parametros import brl, carregar


@st.cache_resource
def conexao():
    conn = banco.conectar()
    banco.sincronizar_parametros(conn, params())
    return conn


@st.cache_resource
def params():
    return carregar()


def competencia_ativa(obrigatoria: bool = True) -> dict | None:
    """Seletor de competência na barra lateral; guarda a escolha na sessão."""
    conn = conexao()
    comps = banco.linhas(conn, "SELECT * FROM competencia ORDER BY ano DESC, mes DESC, id DESC")
    if not comps:
        if obrigatoria:
            st.info("Nenhuma competência importada. Vá em **Competências** e importe a planilha de entrada.")
            st.stop()
        return None
    ids = [c["id"] for c in comps]
    atual = st.session_state.get("comp_id")
    if atual not in ids:
        atual = ids[0]
    rot = {c["id"]: f"{c['rotulo']} · #{c['id']} · {c['status'].replace('_', ' ')}" for c in comps}
    escolha = st.sidebar.selectbox("Competência", ids, index=ids.index(atual), format_func=rot.get)
    st.session_state["comp_id"] = escolha
    return servico.competencia(conn, escolha)


def metricas(cols, itens):
    for c, (rot, val) in zip(cols, itens):
        c.metric(rot, val)


__all__ = ["conexao", "params", "competencia_ativa", "brl", "metricas"]
