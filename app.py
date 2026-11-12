"""Sistema de Apoio à Fiscalização — Contrato 055041/2025 (HUEB).

Rodar:  streamlit run app.py
"""
import sys
from pathlib import Path

import streamlit as st

RAIZ = Path(__file__).resolve().parent


def recarregar_se_mudou() -> None:
    """Descarta os módulos do projeto quando algum arquivo deles (ou um YAML) muda.

    O Streamlit relê as páginas a cada clique, mas guarda na memória o que elas
    importam (nucleo/, ui_comum.py). Sem isto, mudar uma regra exigia reiniciar
    o servidor, senão a página nova chamava código que a versão antiga não tinha.
    """
    arquivos = sorted(RAIZ.glob("nucleo/*.py")) + sorted(RAIZ.glob("parametros/*.yaml")) + [RAIZ / "ui_comum.py"]
    assinatura = tuple((f.name, f.stat().st_mtime_ns) for f in arquivos)
    if getattr(sys, "_fiscalizacao_assinatura", None) == assinatura:
        return
    for nome in [m for m in sys.modules if m == "ui_comum" or m == "nucleo" or m.startswith("nucleo.")]:
        del sys.modules[nome]
    # fecha a conexão desta sessão antes de descartar o cache (plano M9); a próxima é aberta pelo código novo
    conn = st.session_state.pop("_conexao_banco", None)
    if conn is not None:
        try:
            conn.close()
        except Exception:  # noqa: BLE001
            pass
    st.cache_resource.clear()   # parâmetros são relidos com o código novo
    sys._fiscalizacao_assinatura = assinatura


recarregar_se_mudou()

from nucleo import acesso  # noqa: E402
from ui_comum import aplicar_estilo, exigir_login, topo, usuario_lateral  # noqa: E402  (precisa vir depois da recarga)

st.set_page_config(page_title="Fiscalização · Contrato 055041/2025", layout="wide")
aplicar_estilo()
usuario = exigir_login()   # sem login válido, para aqui: nenhuma página carrega

paginas = [
    st.Page("paginas/competencias.py", title="Competências", icon=":material/folder_open:", default=True),
    st.Page("paginas/conferencia.py", title="Conferência", icon=":material/fact_check:"),
    st.Page("paginas/paciente.py", title="Paciente", url_path="paciente", visibility="hidden",
            icon=":material/person:"),
    st.Page("paginas/validacao.py", title="Validação", icon=":material/gavel:"),
    st.Page("paginas/fechamento.py", title="Fechamento e saídas", icon=":material/task_alt:"),
]
if acesso.pode(usuario["papel"], "gerenciar_usuarios"):
    paginas.append(st.Page("paginas/usuarios.py", title="Usuários", icon=":material/manage_accounts:"))

pagina = st.navigation(paginas)
topo()
usuario_lateral()   # antes da página: algumas telas param no meio (st.stop) e o Sair precisa aparecer sempre
pagina.run()
st.sidebar.markdown('<div style="height:10px"></div><div class="gx-lateral-tit">Como funciona</div>'
                    '<div class="gx-lateral-txt">1. Importe a planilha do mês<br>2. Confira cada paciente<br>'
                    '3. Decida os apontamentos<br>4. Feche e exporte<br><br>'
                    '<i>O sistema propõe; o auditor decide.</i></div>', unsafe_allow_html=True)
