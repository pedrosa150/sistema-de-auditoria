"""Tela 1 — Importação e competências (seção 7.1)."""
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

from nucleo import servico
from nucleo.importar import conferir_total, gravar, ler_planilha, validar_linhas
from ui_comum import brl, conexao, params

conn, P = conexao(), params()
EXEMPLO = Path(__file__).resolve().parent.parent / "exemplos" / "entrada_exemplo_08-2026.xlsx"

st.title("📥 Competências")
st.caption("Passo 1 do fluxo: importar a planilha de faturamento do hospital (PDF convertido para Excel).")

# ------------------------------------------------------------------ lista
comps = servico.lista_competencias(conn, P)
if comps:
    df = pd.DataFrame([{
        "#": c["id"], "Competência": c["rotulo"], "Status": c["status"].replace("_", " "),
        "Pacientes": c["pacientes"], "Cobrado": brl(c["cobrado"]), "Glosa": brl(c["glosa"]),
        "A pagar (após IMR)": brl(c["a_pagar"]), "Processo SEI": c["processo_sei"] or "",
        "Arquivo": c["arquivo_importado"],
    } for c in comps])
    st.dataframe(df, hide_index=True, use_container_width=True)

    with st.expander("✏️ Dados da competência que não vêm da planilha (SEI, recebimento, ouvidoria)"):
        ids = [c["id"] for c in comps]
        cid = st.selectbox("Competência", ids, format_func=lambda i: next(f"{c['rotulo']} · #{i}" for c in comps if c["id"] == i),
                           index=ids.index(st.session_state.get("comp_id", ids[0])) if st.session_state.get("comp_id") in ids else 0)
        c = servico.competencia(conn, cid)
        with st.form(f"form_comp_{cid}"):
            c1, c2, c3 = st.columns(3)
            sei = c1.text_input("Nº do processo SEI", c["processo_sei"] or "")
            rec = c2.date_input("Data de recebimento", date.fromisoformat(c["data_recebimento"]) if c["data_recebimento"] else None,
                                format="DD/MM/YYYY")
            recl = c3.number_input("Reclamações na ouvidoria (IMR 2)", 0, 10000, int(c["reclamacoes_ouvidoria"] or 0))
            if st.form_submit_button("Salvar dados da competência", type="primary"):
                with conn:
                    conn.execute("UPDATE competencia SET processo_sei=?, data_recebimento=?, reclamacoes_ouvidoria=? WHERE id=?",
                                 (sei, rec.isoformat() if rec else None, recl, cid))
                st.success("Salvo.")
                st.rerun()
        with st.popover("🗑️ Excluir esta competência"):
            st.warning("Apaga a competência, os pacientes, a conferência e as decisões. Não tem volta.")
            if st.button("Confirmar exclusão", type="primary", key=f"del_{cid}"):
                servico.excluir_competencia(conn, cid)
                st.session_state.pop("comp_id", None)
                st.rerun()
else:
    st.info("Nenhuma competência ainda. Importe a planilha de entrada abaixo.")

st.divider()

# ------------------------------------------------------------------ importação
st.subheader("Importar planilha de entrada")
col_a, col_b = st.columns([3, 1])
arq = col_a.file_uploader("Planilha de faturamento (.xlsx)", type=["xlsx"])
usar_exemplo = col_b.button("Usar planilha de exemplo", help="83 pacientes fictícios no formato da entrada 08/2026",
                            disabled=not EXEMPLO.exists())

if arq is not None and st.session_state.get("imp_nome") != arq.name:
    try:
        st.session_state["imp"] = ler_planilha(arq.getvalue(), arq.name)
        st.session_state["imp_nome"] = arq.name
    except Exception as e:  # noqa: BLE001
        st.error(f"Não consegui ler a planilha: {e}")
if usar_exemplo:
    st.session_state["imp"] = ler_planilha(str(EXEMPLO))
    st.session_state["imp_nome"] = EXEMPLO.name

leitura = st.session_state.get("imp")
if leitura:
    cab = leitura.cabecalho
    st.markdown(f"**Arquivo:** `{leitura.arquivo}` · **Contrato:** {cab.contrato or '—'} · "
                f"**Competência:** {cab.rotulo or '—'} · **Linhas:** {len(leitura.linhas)}")
    for a in leitura.avisos:
        st.warning(a)
    if cab.contrato and cab.contrato != P.contrato["numero"]:
        st.error(f"A planilha é do contrato {cab.contrato}, mas o sistema está configurado para {P.contrato['numero']}.")
    existentes = [c for c in comps if c["rotulo"] == cab.rotulo]
    if existentes:
        st.warning(f"Já existe competência {cab.rotulo} (#{existentes[0]['id']}). Importar de novo cria outra; exclua a antiga se for o caso.")

    def fmt_data(v):
        return v.strftime("%d/%m/%Y") if isinstance(v, date) else (v or "")

    base = pd.DataFrame([{
        "Nome": l["nome"], "SIGTAP": l["sigtap"], "Chave SISREG": l["chave_sisreg"], "AIH": l["aih"],
        "Consulta pré": fmt_data(l["data_consulta_pre"]), "Admissão": fmt_data(l["data_admissao"]),
        "Alta": fmt_data(l["data_alta"]), "Consulta pós": fmt_data(l["data_consulta_pos_1"]),
        "Procedimento": l["procedimento"], "Valor": l["valor"] if isinstance(l["valor"], (int, float)) else None,
        "Observação": l["observacao"],
    } for l in leitura.linhas])

    st.caption("Prévia linha a linha. Corrija direto na tabela; os problemas são recalculados a cada edição.")
    editado = st.data_editor(base, key=f"prev_{leitura.arquivo}", hide_index=True, use_container_width=True,
                             num_rows="dynamic", height=320,
                             column_config={"Valor": st.column_config.NumberColumn(format="%.2f")})
    linhas = [{
        "nome": r["Nome"] or "", "sigtap": r["SIGTAP"], "chave_sisreg": r["Chave SISREG"], "aih": r["AIH"],
        "data_consulta_pre": r["Consulta pré"], "data_admissao": r["Admissão"], "data_alta": r["Alta"],
        "data_consulta_pos_1": r["Consulta pós"], "procedimento": r["Procedimento"],
        "valor": float(r["Valor"]) if pd.notna(r["Valor"]) else None, "observacao": r["Observação"],
    } for _, r in editado.iterrows()]
    problemas = validar_linhas(linhas, P)
    n_err = sum(1 for pr in problemas for n, _ in pr if n == "erro")
    n_al = sum(1 for pr in problemas for n, _ in pr if n == "alerta")
    soma, ok_total = conferir_total(linhas, leitura.total_declarado)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Pacientes", len(linhas))
    c2.metric("Soma das linhas", brl(soma))
    c3.metric("Total declarado", brl(leitura.total_declarado) if leitura.total_declarado else "—",
              delta="confere" if ok_total else f"diferença {brl(soma - (leitura.total_declarado or 0))}",
              delta_color="normal" if ok_total else "inverse")
    c4.metric("Erros / alertas", f"{n_err} / {n_al}")

    if n_err or n_al:
        tab = pd.DataFrame([{"Linha": i + 1, "Nome": linhas[i]["nome"], "Nível": n.upper(), "Problema": m}
                            for i, pr in enumerate(problemas) for n, m in pr])
        st.dataframe(tab, hide_index=True, use_container_width=True,
                     column_config={"Nível": st.column_config.TextColumn(width="small")})

    por_pac = {}
    for l in linhas:
        pac = P.pacote_por_sigtap(str(l["sigtap"] or ""))
        if pac:
            por_pac[pac.nome] = por_pac.get(pac.nome, 0) + 1
    st.caption(" · ".join(f"{k}: {v}" for k, v in por_pac.items()))

    with st.form("confirmar_import"):
        c1, c2, c3 = st.columns(3)
        sei = c1.text_input("Nº do processo SEI")
        rec = c2.date_input("Data de recebimento", value=None, format="DD/MM/YYYY")
        recl = c3.number_input("Reclamações na ouvidoria (IMR 2)", 0, 10000, 0)
        confirmar = st.form_submit_button("✅ Confirmar importação", type="primary", disabled=n_err > 0 or not cab.rotulo)
        if n_err:
            st.caption("Corrija os erros na prévia para liberar a importação.")
        if confirmar:
            cid = gravar(conn, cab, linhas, P, leitura.arquivo, leitura.total_declarado, sei or None,
                         rec.isoformat() if rec else None, int(recl))
            st.session_state["comp_id"] = cid
            for k in ("imp", "imp_nome"):
                st.session_state.pop(k, None)
            st.success(f"Competência {cab.rotulo} importada com {len(linhas)} pacientes.")
            st.switch_page("paginas/conferencia.py")
