"""Sistema de Apoio à Fiscalização — contratos de cirurgias eletivas da SES/DF (HUEB, HC Ceilândia...).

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
    arquivos = sorted(RAIZ.glob("nucleo/*.py")) + sorted(RAIZ.glob("parametros/**/*.yaml")) + [RAIZ / "ui_comum.py"]
    assinatura = tuple((str(f.relative_to(RAIZ)), f.stat().st_mtime_ns) for f in arquivos)
    if getattr(sys, "_fiscalizacao_assinatura", None) == assinatura:
        return
    for nome in [m for m in sys.modules if m == "ui_comum" or m == "nucleo" or m.startswith("nucleo.")]:
        del sys.modules[nome]
    # fecha as conexões desta sessão antes de descartar o cache (plano M9); as próximas são abertas pelo código novo
    for chave in ("_conexao_banco", "_conexao_acesso"):
        conn = st.session_state.pop(chave, None)
        if isinstance(conn, tuple):   # (contrato, conexão)
            conn = conn[1]
        if conn is not None:
            try:
                conn.close()
            except Exception:  # noqa: BLE001
                pass
    st.cache_resource.clear()   # parâmetros são relidos com o código novo
    sys._fiscalizacao_assinatura = assinatura


recarregar_se_mudou()

from streamlit.runtime.scriptrunner_utils.exceptions import ScriptControlException  # noqa: E402

from nucleo import acesso, erros  # noqa: E402
from ui_comum import (aplicar_estilo, contrato_atual, exigir_login, faixa_banco, mensagem, params, topo,  # noqa: E402
                      usuario_lateral)  # (precisa vir depois da recarga)

st.set_page_config(page_title="AuditCare · Fiscalização de Contratos",
                   page_icon=str(RAIZ / "marca" / "simbolo-192.png"), layout="wide")
aplicar_estilo()


def aviso_segredos_no_onedrive(usuario: dict) -> None:
    """Revisão v6, 0.1: chaves do Google dentro de pasta sincronizada vão para a nuvem. Só o admin vê o aviso."""
    arquivo = RAIZ / ".streamlit" / "secrets.toml"
    if usuario["papel"] == "admin" and arquivo.is_file() and "onedrive" in str(arquivo).lower():
        mensagem("<b>Chaves do login dentro do OneDrive.</b> O arquivo .streamlit/secrets.toml desta pasta é "
                 "sincronizado com a nuvem. Deixe as chaves só em C:/Users/<você>/.streamlit/secrets.toml, "
                 "apague o desta pasta e troque o client_secret do Google.", "erro")


def montar() -> None:
    usuario = exigir_login()   # sem login válido, para aqui: nenhuma página carrega
    aviso_segredos_no_onedrive(usuario)

    # Primeiro escolhe o contrato (aba Contratos); as etapas de trabalho só aparecem com um contrato escolhido.
    paginas = [st.Page("paginas/contratos.py", title="Contratos", icon=":material/account_balance:",
                       default=contrato_atual() is None)]
    if contrato_atual():
        paginas += [
            st.Page("paginas/competencias.py", title="Competências", icon=":material/folder_open:", default=True),
            st.Page("paginas/conferencia.py", title="Conferência", icon=":material/fact_check:"),
            st.Page("paginas/paciente.py", title="Paciente", url_path="paciente", visibility="hidden",
                    icon=":material/person:"),
            st.Page("paginas/validacao.py", title="Validação", icon=":material/gavel:"),
            st.Page("paginas/fechamento.py", title="Fechamento e saídas", icon=":material/task_alt:"),
            # recurso de glosa: pela etapa 5 e pelo cartão da competência fechada, não pelo menu lateral
            st.Page("paginas/recurso.py", title="Recurso de glosa", url_path="recurso", visibility="hidden",
                    icon=":material/undo:"),
        ]
    if acesso.pode(usuario["papel"], "gerenciar_usuarios"):
        paginas.append(st.Page("paginas/usuarios.py", title="Usuários", icon=":material/manage_accounts:"))

    pagina = st.navigation(paginas)
    if destino := st.session_state.pop("_ir_para", None):   # contrato recém-escolhido: vai para as competências dele
        st.switch_page(destino)
    faixa_banco()   # BANCO REAL / CÓPIA DE DESENVOLVIMENTO / BANCO DE TESTE (revisão v3, 0.1; v6, 0.7)
    topo()
    if contrato_atual():
        st.sidebar.markdown(f'<div class="gx-lateral-tit">Contrato</div><div class="gx-lateral-txt">'
                            f'{params().contrato["numero"]} · {params().rotulo_contrato}</div>', unsafe_allow_html=True)
        st.sidebar.page_link("paginas/contratos.py", label="Trocar de contrato", icon=":material/swap_horiz:")
    usuario_lateral()   # antes da página: algumas telas param no meio (st.stop) e o Sair precisa aparecer sempre
    pagina.run()
    st.sidebar.markdown('<div style="height:10px"></div><div class="gx-lateral-tit">Como funciona</div>'
                        '<div class="gx-lateral-txt">1. Importe a planilha do mês<br>2. Confira cada paciente<br>'
                        '3. Decida os apontamentos<br>4. Feche e exporte<br><br>'
                        '<i>O sistema propõe; o auditor decide.</i></div>', unsafe_allow_html=True)


# Revisão v6, 0.3: nenhum erro mostra traceback, caminho ou dado na tela. st.stop/st.rerun/st.switch_page usam
# exceções de controle do próprio Streamlit e passam direto.
try:
    montar()
except ScriptControlException:
    raise
except Exception as exc:  # noqa: BLE001
    texto = erros.mensagem_esperada(exc)
    if texto:
        mensagem(texto, "erro")
    else:
        codigo = erros.registrar_erro(exc)
        mensagem(f"<b>Erro inesperado.</b> A operação não foi concluída. Avise o administrador e informe o código "
                 f"<b>{codigo}</b> (o detalhe ficou registrado no log do sistema).", "erro")
