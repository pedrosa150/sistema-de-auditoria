"""Usuários (só administrador): quem pode entrar, com qual papel, e o registro de acessos e ações."""
import html

import pandas as pd
import streamlit as st

from nucleo import acesso
from ui_comum import (admins_configurados, cabecalho, conexao_acesso, contratos, icone, mensagem,
                      params_do_contrato, pode, por, secao, tag, usuario_atual)

conn = conexao_acesso()   # a lista de pessoas vale para todos os contratos
if not pode("gerenciar_usuarios"):   # o menu já esconde a página; isto barra quem chegar pelo endereço
    mensagem("<b>Acesso restrito.</b> Só administradores gerenciam usuários.", "erro")
    st.stop()

cabecalho(0, "Usuários",
          "Só entra no sistema quem estiver nesta lista, com a conta Google do e-mail cadastrado. "
          "Desativar corta o acesso na hora.", icone_titulo="manage_accounts")

protegidos = {acesso.normalizar_email(e) for e in admins_configurados()}
eu = usuario_atual()
PAPEL_TAG = {"admin": "", "auditor": "neutro"}

if msg := st.session_state.pop("_aviso_usr", None):
    mensagem(*msg)

# ------------------------------------------------------------------ adicionar
secao("Adicionar pessoa", "person_add")
with st.form("novo_usuario", border=True, clear_on_submit=True):
    c1, c2, c3 = st.columns([2.4, 1.6, 1.3], vertical_alignment="bottom")
    email = c1.text_input("E-mail da conta Google", placeholder="nome@gmail.com")
    nome = c2.text_input("Nome (opcional)", placeholder="Preenchido no primeiro acesso")
    papel = c3.selectbox("Papel", list(acesso.ROTULO_PAPEL), format_func=acesso.ROTULO_PAPEL.get, index=1)
    st.caption("Auditor: importa, confere, decide, fecha e reabre competências. "
               "Administrador: tudo isso, mais excluir competência e gerenciar usuários.")
    if st.form_submit_button("Adicionar", type="primary", icon=":material/person_add:"):
        try:
            u = acesso.adicionar(conn, email, papel, nome, por=por())
            st.session_state["_aviso_usr"] = (f"<b>{u['email']}</b> pode entrar como "
                                              f"{acesso.ROTULO_PAPEL[papel].lower()}.", "sucesso")
            st.rerun()
        except ValueError as e:
            mensagem(str(e), "erro")

# ------------------------------------------------------------------ lista
usuarios = acesso.listar(conn)
secao(f"Pessoas com acesso ({sum(1 for u in usuarios if u['ativo'])} ativas)", "group")


def _alterar(email_: str, **mudanca) -> None:
    try:
        acesso.alterar(conn, email_, por=por(), protegidos=protegidos, **mudanca)
        st.session_state["_aviso_usr"] = (f"<b>{email_}</b> atualizado.", "sucesso")
    except ValueError as e:
        st.session_state["_aviso_usr"] = (str(e), "erro")
    st.rerun()


for n, u in enumerate(usuarios):
    with st.container(key=f"lin_usr_{n}"):
        c1, c2, c3, c4 = st.columns([3.4, 1.6, 1.4, 1.4], vertical_alignment="center")
        ini = html.escape(acesso.iniciais(u["nome"] or u["email"]))
        nome_, email_ = html.escape(u["nome"] or u["email"]), html.escape(u["email"])   # nome vem da conta Google
        quando = (u["ultimo_acesso"] or "").replace("T", " ")[:16]
        extras = []
        if u["email"] in protegidos:
            extras.append(tag("definido na configuração", "neutro"))
        if eu and u["email"] == eu["email"]:
            extras.append(tag("você", ""))
        c1.markdown(
            f'<div class="gx-usuario" style="margin:0"><div class="gx-avatar"'
            f'{"" if u["ativo"] else " style=background:var(--cinza)"}>{ini}</div><div>'
            f'<div class="gx-lin-nome">{nome_} {"".join(extras)}</div>'
            f'<div class="gx-lin-sub">{email_ + " · " if u["nome"] else ""}'
            f'{"último acesso " + quando if quando else "ainda não entrou"}</div></div></div>',
            unsafe_allow_html=True)
        c2.markdown(tag(acesso.ROTULO_PAPEL[u["papel"]], PAPEL_TAG[u["papel"]]) +
                    (tag("Ativo", "ok") if u["ativo"] else tag("Desativado", "erro")), unsafe_allow_html=True)
        travado = u["email"] in protegidos
        dica = "Definido na configuração do servidor" if travado else None
        outro = "auditor" if u["papel"] == "admin" else "admin"
        if c3.button(f"Tornar {outro}", key=f"papel_{n}", width="stretch",
                     disabled=travado or not u["ativo"], help=dica, icon=":material/swap_horiz:"):
            _alterar(u["email"], papel=outro)
        if u["ativo"]:
            if c4.button("Desativar", key=f"atv_{n}", width="stretch", disabled=travado, help=dica,
                         icon=":material/block:"):
                _alterar(u["email"], ativo=False)
        elif c4.button("Reativar", key=f"atv_{n}", width="stretch", icon=":material/check_circle:"):
            _alterar(u["email"], ativo=True)

# ------------------------------------------------------------------ registro
secao("Registro de acessos e ações", "history")
# Todas as ações de todos os contratos ficam no banco de acesso; o contrato vem no começo do detalhe (v3, 1.1).
c1, c2, c3 = st.columns([2, 2, 2])
quem = c1.selectbox("Pessoa", [""] + sorted({u["email"] for u in usuarios}), format_func=lambda e: e or "Todas")
qual = c2.selectbox("Ação", [""] + list(acesso.ACOES), format_func=lambda a: acesso.ACOES.get(a, "Todas"))
do_contrato = c3.selectbox("Contrato", [""] + contratos(),
                           format_func=lambda c: params_do_contrato(c).rotulo_contrato if c else "Todos")
regs = acesso.registros(conn, limite=500, por=quem or None, acao=qual or None, contrato=do_contrato or None)
if not regs:
    st.caption("Nada registrado ainda.")
else:
    st.dataframe(pd.DataFrame([{
        "Quando": r["em"].replace("T", " ")[:16],
        "Quem": r["nome"] or r["por"] or "—",
        "Ação": acesso.ACOES.get(r["acao"], r["acao"]),
        "Detalhe (contrato · competência · paciente)": r["detalhe"] or "",
    } for r in regs]), hide_index=True, width="stretch")
    st.caption(f"Mostrando os {len(regs)} registros mais recentes.")
st.markdown(f'<div class="gx-lin-sub" style="margin-top:6px">{icone("info", 16)} O registro guarda também as '
            "tentativas de acesso negadas.</div>", unsafe_allow_html=True)
