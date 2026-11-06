"""Sistema de Apoio à Fiscalização — Contrato 055041/2025 (HUEB).

Rodar:  streamlit run app.py
"""
import streamlit as st

from ui_comum import aplicar_estilo, topo

st.set_page_config(page_title="Fiscalização · Contrato 055041/2025", layout="wide")
aplicar_estilo()

paginas = [
    st.Page("paginas/competencias.py", title="Competências", default=True),
    st.Page("paginas/conferencia.py", title="Conferência"),
    st.Page("paginas/paciente.py", title="Paciente", url_path="paciente", visibility="hidden"),
    st.Page("paginas/validacao.py", title="Validação"),
    st.Page("paginas/fechamento.py", title="Fechamento e saídas"),
]

st.sidebar.markdown('<div class="gx-lateral-tit">Contrato</div>'
                    '<div class="gx-lateral-txt">055041/2025 · SES/DF × Hospital HUEB<br>Urologia</div>',
                    unsafe_allow_html=True)
pagina = st.navigation(paginas)
topo()
pagina.run()
st.sidebar.markdown('<div style="height:12px"></div><div class="gx-lateral-tit">Princípio</div>'
                    '<div class="gx-lateral-txt">O sistema propõe; o auditor decide.</div>', unsafe_allow_html=True)
