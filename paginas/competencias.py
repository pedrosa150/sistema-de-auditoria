"""Tela 1 — Importação e competências (seção 7.1)."""
import html
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

from nucleo import acesso, servico
from nucleo.importar import avisos_de_preco, conferir_total, gravar, ler_planilha, validar_linhas
from nucleo.banco import linhas as banco_q
from ui_comum import (brl, cabecalho, cartoes, competencia_ativa, conexao, icone, mensagem, params, pode, por,
                       secao, tag)

conn, P = conexao(), params()
EXEMPLO = Path(__file__).resolve().parent.parent / "exemplos" / "entrada_exemplo_08-2026.xlsx"
STATUS = {"aberta": "Aberta", "em_analise": "Em análise", "fechada": "Fechada"}

competencia_ativa(obrigatoria=False)   # o seletor da barra lateral aparece em todas as telas
cabecalho(1, "Competências",
          "Cada competência é um mês de faturamento do hospital. Abra uma para conferir ou importe a planilha de um mês novo.")

TAG = {"aberta": "neutro", "em_analise": "alerta", "fechada": "ok"}

# ------------------------------------------------------------------ competências como cartões
comps = servico.lista_competencias(conn, P)
if msg := st.session_state.pop("_aviso_comp", None):
    mensagem(msg, "sucesso")
if comps:
    secao("Suas competências", "calendar_month")
for c in comps:
    cid = c["id"]
    fechada = servico.esta_fechada(c)
    feitos = banco_q(conn, "SELECT COUNT(*) n FROM atendimento WHERE competencia_id=? AND status IN "
                           "('conferido','com_pendencia')", (cid,))[0]["n"]
    with st.container(border=True, key=f"comp_{cid}"):
        c1, c2 = st.columns([3, 2.2], vertical_alignment="center")
        c1.markdown(
            f'<div class="gx-comp-tit">{icone("calendar_month", 24)} Competência {c["rotulo"]} '
            f'{tag(STATUS.get(c["status"], c["status"]), TAG.get(c["status"], ""))}</div>'
            f'<div class="gx-comp-meta">{c["pacientes"]} pacientes · {feitos} conferidos · '
            f'SEI {html.escape(c["processo_sei"] or "não informado")} · '
            f'arquivo {html.escape(c["arquivo_importado"] or "-")}</div>', unsafe_allow_html=True)
        c1.progress(feitos / max(1, c["pacientes"]), text=f"Conferência: {feitos} de {c['pacientes']}")
        c2.markdown(
            f'<div class="gx-cards" style="grid-template-columns:repeat(3,1fr);margin:0">'
            f'<div><div class="gx-col">Cobrado</div><div class="num">{brl(c["cobrado"])}</div></div>'
            f'<div><div class="gx-col">Glosa</div><div class="num" style="color:var(--vermelho-txt)">{brl(c["glosa"])}</div></div>'
            f'<div><div class="gx-col">A pagar</div><div class="num">{brl(c["a_pagar"])}</div></div></div>',
            unsafe_allow_html=True)
        b1, b2, b5, b3, b4 = st.columns([1.5, 1.3, 1.3, 1.25, 1.1])
        if b1.button("Abrir conferência", key=f"abrir_{cid}", type="primary", icon=":material/fact_check:",
                     width="stretch"):
            st.session_state["comp_id"] = cid
            st.switch_page("paginas/conferencia.py")
        if b2.button("Fechamento", key=f"fech_{cid}", icon=":material/task_alt:", width="stretch"):
            st.session_state["comp_id"] = cid
            st.switch_page("paginas/fechamento.py")
        if b5.button("Recurso", key=f"rec_{cid}", icon=":material/undo:", width="stretch", disabled=not fechada,
                     help="Recurso de glosa do hospital" if fechada else
                     "O recurso de glosa abre depois que a competência é fechada"):
            st.session_state["comp_id"] = cid
            st.switch_page("paginas/recurso.py")
        with b3.popover("Editar dados", icon=":material/edit:", width="stretch", disabled=fechada,
                        help="Competência fechada: reabra no Fechamento para editar" if fechada else None):
            st.markdown("**Dados que não vêm da planilha**")
            with st.form(f"form_comp_{cid}", border=False):
                sei = st.text_input("Nº do processo SEI", c["processo_sei"] or "")
                rec = st.date_input("Data de recebimento",
                                    date.fromisoformat(c["data_recebimento"]) if c["data_recebimento"] else None,
                                    format="DD/MM/YYYY")
                recl = st.number_input("Reclamações na ouvidoria (IMR 2)", 0, 10000, int(c["reclamacoes_ouvidoria"] or 0))
                if st.form_submit_button("Salvar dados", type="primary", icon=":material/save:", width="stretch"):
                    servico.salvar_dados_competencia(conn, cid, sei, rec.isoformat() if rec else None, recl)
                    st.session_state["_aviso_comp"] = f"Dados da competência {c['rotulo']} salvos."
                    st.rerun()
        if not pode("excluir_competencia"):   # só administrador exclui
            continue
        with b4.popover("Excluir", icon=":material/delete:", width="stretch", disabled=fechada,
                        help="Competência fechada não pode ser excluída" if fechada else None):
            st.markdown(f"Apaga a competência **{c['rotulo']}** com pacientes, conferência e decisões. "
                        "Antes, o sistema guarda uma cópia do banco em dados/backups.")
            if st.button("Confirmar exclusão", type="primary", key=f"del_{cid}", icon=":material/delete_forever:"):
                try:
                    destino = servico.excluir_competencia(conn, cid, por=por())
                except acesso.AcessoNegado as e:
                    mensagem(str(e), "erro")
                    st.stop()
                st.session_state.pop("comp_id", None)
                st.session_state["_aviso_comp"] = ("Competência excluída." +
                                                   (f" Cópia anterior em {destino.name}." if destino else ""))
                st.rerun()
if not comps:
    mensagem("Nenhuma competência cadastrada ainda. Importe abaixo a planilha de faturamento do primeiro mês.")

# ------------------------------------------------------------------ importação
secao("Importar um mês novo", "upload_file")
col_a, col_b = st.columns([3, 1], vertical_alignment="bottom")
arq = col_a.file_uploader("Planilha de faturamento (.xlsx)", type=["xlsx"])
usar_exemplo = col_b.button("Usar planilha de exemplo", disabled=not EXEMPLO.exists(), width="stretch",
                            icon=":material/science:",
                            help="83 pacientes fictícios no formato da entrada 08/2026")

if arq is not None and st.session_state.get("imp_nome") != arq.name:
    try:
        st.session_state["imp"] = ler_planilha(arq.getvalue(), arq.name)
        st.session_state["imp_nome"] = arq.name
    except Exception as e:  # noqa: BLE001
        mensagem(f"<b>Não foi possível ler a planilha.</b> {e}", "erro")
if usar_exemplo:
    st.session_state["imp"] = ler_planilha(str(EXEMPLO))
    st.session_state["imp_nome"] = EXEMPLO.name

leitura = st.session_state.get("imp")
if leitura:
    cab = leitura.cabecalho
    st.markdown(f"**Arquivo:** `{leitura.arquivo}`  ·  **Contrato:** {cab.contrato or '—'}  ·  "
                f"**Competência:** {cab.rotulo or '—'}  ·  **Linhas:** {len(leitura.linhas)}")
    for a in leitura.avisos:
        mensagem(a, "alerta")
    situacao_contrato = P.situacao_contrato_planilha(cab.contrato)
    contrato_errado = situacao_contrato == "outro"
    if situacao_contrato == "aceito":
        mensagem(f"A planilha cita o contrato <b>{cab.contrato}</b>; o contrato é <b>{P.contrato['numero']}</b> "
                 "(erro conhecido do cabeçalho do hospital). A importação segue.", "alerta")
    if contrato_errado:
        mensagem(f"A planilha é do contrato <b>{cab.contrato}</b>, mas o sistema está configurado para "
                 f"<b>{P.contrato['numero']}</b>. A importação está bloqueada.", "erro")
    existentes = [c for c in comps if c["rotulo"] == cab.rotulo]
    data_ref = date(cab.ano, cab.mes, 1) if cab.ano and cab.mes else None
    if data_ref:
        for aviso in avisos_de_preco(P, data_ref):
            mensagem(aviso, "alerta")

    def fmt_data(v):
        return v.strftime("%d/%m/%Y") if isinstance(v, date) else (v or "")

    base = pd.DataFrame([{
        "Nome": l["nome"], "SIGTAP": l["sigtap"], "Chave SISREG": l["chave_sisreg"], "AIH": l["aih"],
        "Consulta pré": fmt_data(l["data_consulta_pre"]), "Admissão": fmt_data(l["data_admissao"]),
        "Alta": fmt_data(l["data_alta"]), "Consulta pós": fmt_data(l["data_consulta_pos_1"]),
        "Procedimento": l["procedimento"] or "", "Valor": l["valor"] if isinstance(l["valor"], (int, float)) else None,
        "Observação": l["observacao"] or "",
    } for l in leitura.linhas])

    st.caption("Prévia linha a linha. Corrija direto na tabela; os problemas são recalculados a cada edição.")
    editado = st.data_editor(base, key=f"prev_{leitura.arquivo}", hide_index=True, width="stretch",
                             num_rows="dynamic", height=320,
                             column_config={"Valor": st.column_config.NumberColumn(format="%.2f")})
    linhas = [{
        "nome": r["Nome"] or "", "sigtap": r["SIGTAP"], "chave_sisreg": r["Chave SISREG"], "aih": r["AIH"],
        "data_consulta_pre": r["Consulta pré"], "data_admissao": r["Admissão"], "data_alta": r["Alta"],
        "data_consulta_pos_1": r["Consulta pós"], "procedimento": r["Procedimento"],
        "valor": float(r["Valor"]) if pd.notna(r["Valor"]) else None, "observacao": r["Observação"],
    } for _, r in editado.iterrows()]
    problemas = validar_linhas(linhas, P, data_ref=data_ref)
    n_err = sum(1 for pr in problemas for n, _ in pr if n == "erro")
    n_al = sum(1 for pr in problemas for n, _ in pr if n == "alerta")
    soma, ok_total = conferir_total(linhas, leitura.total_declarado)

    cartoes([
        ("Pacientes", len(linhas)),
        ("Soma das linhas", brl(soma)),
        ("Total declarado", brl(leitura.total_declarado) if leitura.total_declarado else "—",
         "confere com a soma" if ok_total else f"diferença de {brl(soma - (leitura.total_declarado or 0))}",
         "ok" if ok_total else "erro"),
        ("Erros", n_err, "impedem a importação" if n_err else "nenhum", "erro" if n_err else "ok"),
        ("Alertas", n_al, "não impedem", "alerta" if n_al else "ok"),
    ])

    if n_err or n_al:
        tab = pd.DataFrame([{"Linha": i + 1, "Nome": linhas[i]["nome"], "Nível": "Erro" if n == "erro" else "Alerta",
                             "Problema": m} for i, pr in enumerate(problemas) for n, m in pr])
        st.dataframe(tab, hide_index=True, width="stretch")

    por_pac = {}
    for l in linhas:
        pac = P.pacote_por_sigtap(str(l["sigtap"] or ""))
        if pac:
            por_pac[pac.nome] = por_pac.get(pac.nome, 0) + 1
    st.caption("  ·  ".join(f"{k}: {v}" for k, v in por_pac.items()))

    secao("Confirmar importação", "check_circle")
    repetida_ok = True
    if existentes:
        mensagem(f"Já existe uma competência <b>{cab.rotulo}</b>. Importar de novo cria outra "
                 "competência com o mesmo mês; normalmente o certo é excluir a antiga antes.", "alerta")
        repetida_ok = st.checkbox(f"Importar mesmo assim uma segunda competência {cab.rotulo}", key="imp_repetida")
    with st.form("confirmar_import", border=False):
        c1, c2, c3 = st.columns(3)
        sei = c1.text_input("Nº do processo SEI")
        rec = c2.date_input("Data de recebimento", value=None, format="DD/MM/YYYY")
        recl = c3.number_input("Reclamações na ouvidoria (IMR 2)", 0, 10000, 0)
        b1, _ = st.columns([1, 3])
        confirmar = b1.form_submit_button("Confirmar importação", type="primary", width="stretch",
                                          icon=":material/check:",
                                          disabled=n_err > 0 or not cab.rotulo or contrato_errado or not repetida_ok)
        if n_err:
            st.caption("Corrija os erros na prévia para liberar a importação.")
        elif not repetida_ok:
            st.caption("Marque a confirmação acima para importar a competência repetida.")
        if confirmar:
            cid = gravar(conn, cab, linhas, P, leitura.arquivo, leitura.total_declarado, sei or None,
                         rec.isoformat() if rec else None, int(recl), por=por())
            st.session_state["comp_id"] = cid
            for k in ("imp", "imp_nome"):
                st.session_state.pop(k, None)
            st.switch_page("paginas/conferencia.py")
