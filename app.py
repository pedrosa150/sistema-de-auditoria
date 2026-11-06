"""Sistema de Apoio à Fiscalização — Contrato 055041/2025 (HUEB).

Rodar:  streamlit run app.py
"""
import streamlit as st

st.set_page_config(page_title="Fiscalização HUEB", page_icon="🩺", layout="wide")

paginas = [
    st.Page("paginas/competencias.py", title="1. Competências", icon="📥", default=True),
    st.Page("paginas/conferencia.py", title="2. Conferência", icon="🗂️"),
    st.Page("paginas/validacao.py", title="3. Validação", icon="⚖️"),
    st.Page("paginas/fechamento.py", title="4. Fechamento e saídas", icon="📤"),
]

st.sidebar.markdown("### Fiscalização · Contrato 055041/2025")
st.sidebar.caption("SES/DF × Hospital HUEB · v1 local")
st.navigation(paginas).run()
st.sidebar.divider()
st.sidebar.caption("O sistema propõe, o auditor decide.")
