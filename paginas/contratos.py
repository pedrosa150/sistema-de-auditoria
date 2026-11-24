"""Tela 0 — Contratos: escolher o contrato antes de tudo (plano do vascular, 5.1).

Cada contrato tem os seus parâmetros (parametros/contratos/<número>/) e o seu banco. Ao abrir um contrato,
o sistema vai para as competências dele, onde se escolhe uma competência ou se importa um mês novo.
"""
import html

import streamlit as st

from ui_comum import (contrato_atual, contratos, escolher_contrato, icone, mensagem, params_do_contrato,
                      resumo_contrato, secao, tag)

STATUS = {"aberta": "aberta", "em_analise": "em análise", "fechada": "fechada"}
TAG = {"aberta": "neutro", "em_analise": "alerta", "fechada": "ok"}

st.markdown(f'<div class="gx-titulo">{icone("account_balance")}<span>Contratos</span></div>'
            '<div class="gx-sub">Escolha o contrato que vai fiscalizar. Dentro dele ficam as competências: '
            'abra uma para conferir ou importe a planilha de um mês novo.</div>', unsafe_allow_html=True)

ids = contratos()
if not ids:
    mensagem("Nenhum contrato cadastrado em <b>parametros/contratos</b>.", "erro")
    st.stop()

atual = contrato_atual()
secao("Contratos cadastrados", "description")
for cid in ids:
    p = params_do_contrato(cid)
    r = resumo_contrato(cid)
    c = p.contrato
    pacotes = " · ".join(html.escape(pac.curto) for pac in p.pacotes.values())
    ultima = r["ultima"]
    with st.container(border=True, key=f"contrato_{cid}"):
        c1, c2 = st.columns([3.2, 1.3], vertical_alignment="center")
        escolhido = tag("em uso nesta sessão", "ok") if cid == atual else ""
        c1.markdown(
            f'<div class="gx-comp-tit">{icone("local_hospital", 24)} {html.escape(p.rotulo_contrato)} {escolhido}</div>'
            f'<div class="gx-comp-meta">Contrato {html.escape(str(c["numero"]))} · '
            f'{html.escape(c.get("hospital", ""))}</div>'
            f'<div class="gx-comp-meta">Pacotes: {pacotes}</div>'
            f'<div class="gx-comp-meta">{r["competencias"]} competência(s)'
            + (f' · mais recente {html.escape(ultima["rotulo"])} ({STATUS.get(ultima["status"], ultima["status"])})'
               if ultima else " · nenhuma importada ainda")
            + (f' · {r["abertas"]} em andamento' if r["abertas"] else "") + '</div>',
            unsafe_allow_html=True)
        if c2.button("Abrir contrato", key=f"abrir_{cid}", type="primary" if cid != atual else "secondary",
                     icon=":material/arrow_forward:", icon_position="right", width="stretch"):
            escolher_contrato(cid)
            # As telas do contrato só entram no menu na próxima execução: o app.py faz a troca de página.
            st.session_state["_ir_para"] = "paginas/competencias.py"
            st.rerun()

st.caption("Os contratos são cadastrados pela equipe do sistema (um arquivo de parâmetros por contrato). "
           "Por enquanto, todos os auditores veem todos os contratos.")
