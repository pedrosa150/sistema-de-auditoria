"""Tela 2 — Pacientes e conferência (seção 7.2)."""
import json
from datetime import date

import pandas as pd
import streamlit as st

from nucleo import servico
from nucleo.calculo import CAMPOS_CORRIGIVEIS, calculo_base, iniciais, para_data
from nucleo.parametros import ROTULO_STATUS
from nucleo.regras import EFEITOS
from ui_comum import brl, competencia_ativa, conexao, params

conn, P = conexao(), params()
comp = competencia_ativa()
cid = comp["id"]
ats = servico.atendimentos(conn, cid)

st.title("🗂️ Conferência paciente a paciente")
st.caption("Passo 2: com o prontuário ao lado, marque cada documento do checklist. "
           "O sistema só conhece o que você registrar aqui.")

STATUS_OPC = ["—", "Presente", "Ausente", "Irregular", "Não se aplica"]
STATUS_DE = {"—": None, "Presente": "presente", "Ausente": "ausente", "Irregular": "irregular",
             "Não se aplica": "nao_se_aplica"}
ICONE = {"nao_iniciado": "⚪", "em_conferencia": "🟡", "conferido": "🟢", "com_pendencia": "🟠"}
EXTRA_TIPOS = {"tc": "Tomografia de abdome total", "usg": "USG de próstata", "complicacao": "Complicação/intercorrência",
               "uti": "Diária de UTI"}

# ------------------------------------------------------------------ lista lateral
col_lista, col_form = st.columns([1, 2.3], gap="medium")

with col_lista:
    busca = st.text_input("Buscar nome ou chave", key="busca_pac", placeholder="ex.: SILVA")
    f1, f2 = st.columns(2)
    filtro_pac = f1.selectbox("Pacote", ["Todos"] + [p.nome for p in P.pacotes.values()], key="filtro_pac")
    filtro_st = f2.selectbox("Status", ["Todos"] + list(servico.STATUS_ATEND.values()), key="filtro_st")
    vis = []
    for a in ats:
        corr = json.loads(a["correcoes"] or "{}")
        nome = corr.get("nome") or a["nome"]
        if busca and busca.upper() not in nome.upper() and busca not in (a["chave_sisreg"] or ""):
            continue
        if filtro_pac != "Todos" and P.pacotes[a["pacote_id"]].nome != filtro_pac:
            continue
        if filtro_st != "Todos" and servico.STATUS_ATEND[a["status"]] != filtro_st:
            continue
        vis.append(a)
    n_conf = sum(1 for a in ats if a["status"] in ("conferido", "com_pendencia"))
    st.progress(n_conf / max(1, len(ats)), text=f"{n_conf} de {len(ats)} conferidos")
    df = pd.DataFrame([{
        "": ICONE[a["status"]], "Nº": a["ordem"], "Nome": a["nome"], "Pacote": P.pacotes[a["pacote_id"]].nome.split()[0],
        "Chave": a["chave_sisreg"],
    } for a in vis])
    sel = st.dataframe(df, hide_index=True, use_container_width=True, height=560, on_select="rerun",
                       selection_mode="single-row", key=f"lista_{cid}",
                       column_config={"": st.column_config.TextColumn(width=30), "Nº": st.column_config.NumberColumn(width=40)})
    if sel and sel.selection.rows:
        escolhido = vis[sel.selection.rows[0]]["id"]
        if st.session_state.get("_ultima_sel") != escolhido:
            st.session_state["at_id"] = escolhido
            st.session_state["_ultima_sel"] = escolhido

ids = [a["id"] for a in ats]
if st.session_state.get("at_id") not in ids:
    st.session_state["at_id"] = ids[0]
at_id = st.session_state["at_id"]
idx = ids.index(at_id)
at = next(a for a in ats if a["id"] == at_id)
pac = P.pacotes[at["pacote_id"]]
caso = servico.carregar_caso(conn, at_id, P, at, comp)
corr = json.loads(at["correcoes"] or "{}")
docs_salvos = caso.docs

# ------------------------------------------------------------------ formulário
with col_form:
    nav1, nav2, nav3 = st.columns([1, 6, 1])
    if nav1.button("◀", disabled=idx == 0, help="Paciente anterior"):
        st.session_state["at_id"] = ids[idx - 1]
        st.rerun()
    nome_ef = corr.get("nome") or at["nome"]
    nav2.markdown(f"#### {ICONE[at['status']]} {at['ordem']}. {nome_ef}  \n"
                  f"<span style='color:gray'>{iniciais(nome_ef)} · {pac.nome} ({pac.sigtap_principal}) · "
                  f"chave {corr.get('chave_sisreg') or at['chave_sisreg']} · cobrado {brl(caso.total_cobrado)} · "
                  f"{servico.STATUS_ATEND[at['status']]}</span>", unsafe_allow_html=True)
    if nav3.button("▶", disabled=idx == len(ids) - 1, help="Próximo paciente"):
        st.session_state["at_id"] = ids[idx + 1]
        st.rerun()

    b1, b2 = st.columns(2)
    if b1.button("✔️ Marcar não conferidos como presentes", help="Atalho: depois ajuste só as exceções"):
        novos = {}
        for d in P.documentos_do_pacote(pac.id):
            atual = docs_salvos.get(d.id) or {}
            if not atual.get("status"):
                novos[d.id] = {**atual, "status": "presente"}
        servico.salvar_documentos(conn, at_id, novos)
        servico.salvar_atendimento(conn, at_id, {"status": "em_conferencia" if at["status"] == "nao_iniciado" else at["status"]})
        servico.validar_atendimento(conn, at_id, P)
        st.rerun()
    if at["itens_declarados"]:
        b2.info(f"**O hospital declara:** {at['itens_declarados']}", icon="🏥")

    with st.form(f"form_{at_id}", border=True):
        aba_chk, aba_dados, aba_itens, aba_obs = st.tabs(["Checklist", "Dados e datas", "Itens cobrados e extras", "Observação"])

        # ---------------- checklist
        with aba_chk:
            linhas_chk = []
            for d in P.documentos_do_pacote(pac.id):
                s = docs_salvos.get(d.id) or {}
                it = pac.item_do_documento(d.id) if d.escopo == "item" else None
                linhas_chk.append({
                    "id": d.id,
                    "Tipo": "Item" if d.escopo == "item" else "Geral",
                    "Documento": d.nome,
                    "Comprova": f"{it.descricao} ({brl(it.valor(caso.data_ref))})" if it
                    else "se faltar: " + {"glosa_total": "glosa total", "observacao": "só observação",
                                          "alerta": "alerta"}.get(d.efeito, d.efeito or ""),
                    "Status": ROTULO_STATUS.get(s.get("status"), "—") if s.get("status") else "—",
                    "Data": para_data(s.get("data_documento")),
                    "Motivo da irregularidade": s.get("motivo_irregularidade") or "",
                    "Observação": s.get("observacao") or "",
                })
            df_chk = pd.DataFrame(linhas_chk)
            df_chk["Data"] = pd.to_datetime(df_chk["Data"], errors="coerce")
            ed_chk = st.data_editor(
                df_chk, key=f"chk_{at_id}", hide_index=True, use_container_width=True, height=36 * (len(df_chk) + 1) + 4,
                disabled=["id", "Tipo", "Documento", "Comprova"],
                column_order=["Tipo", "Documento", "Comprova", "Status", "Data", "Motivo da irregularidade", "Observação"],
                column_config={
                    "Tipo": st.column_config.TextColumn(width=55),
                    "Documento": st.column_config.TextColumn(width="medium"),
                    "Comprova": st.column_config.TextColumn(width="medium"),
                    "Status": st.column_config.SelectboxColumn(options=STATUS_OPC, required=True, width=115),
                    "Data": st.column_config.DateColumn(format="DD/MM/YYYY", width=105),
                },
            )
            c1, c2, c3 = st.columns(3)
            cardio = c1.checkbox("Risco feito por cardiologista", value=bool(at["risco_cardiologista"]),
                                 disabled=not pac.tem_oci, help="R10 · cl. 4.3.4.4.7")
            uti = c2.checkbox("Risco indicou UTI", value=bool(at["risco_indicou_uti"]), help="R20 · cl. 4.3.4.4.6")
            compl = c3.checkbox("Houve complicação ou infecção", value=bool(at["houve_complicacao"]), help="IMR 4")
            c1, c2 = st.columns(2)
            obito = c1.checkbox("Houve óbito", value=bool(at["houve_obito"]), help="exige declaração de óbito")
            pendencia = c2.checkbox("Com pendência (aguardando documento — cl. 7.3.7)", value=at["status"] == "com_pendencia")

        # ---------------- dados
        with aba_dados:
            st.markdown("**Dados importados** (somente leitura) e correção conforme prontuário — preencher ativa a R17.")
            novos_corr = {}
            for campo, rotulo in CAMPOS_CORRIGIVEIS.items():
                c1, c2 = st.columns(2)
                original = at[campo]
                if campo.startswith("data_"):
                    o = para_data(original)
                    c1.text_input(rotulo, o.strftime("%d/%m/%Y") if o else "-", disabled=True, key=f"o_{campo}_{at_id}")
                    v = c2.date_input(f"{rotulo} — prontuário", para_data(corr.get(campo)), format="DD/MM/YYYY",
                                      key=f"c_{campo}_{at_id}")
                    novos_corr[campo] = v.isoformat() if v else None
                else:
                    c1.text_input(rotulo, original or "", disabled=True, key=f"o_{campo}_{at_id}")
                    v = c2.text_input(f"{rotulo} — prontuário", corr.get(campo) or "", key=f"c_{campo}_{at_id}")
                    novos_corr[campo] = v.strip() or None
            st.markdown("**Datas que a planilha de entrada não traz**")
            c1, c2, c3 = st.columns(3)
            d_aut = c1.date_input("Autorização (SISREG)", para_data(at["data_autorizacao"]), format="DD/MM/YYYY", help="R02, R22")
            d_enc = c2.date_input("Encaminhamento", para_data(at["data_encaminhamento"]), format="DD/MM/YYYY", help="R15")
            d_nasc = c3.date_input("Nascimento", para_data(at["data_nascimento"]), format="DD/MM/YYYY",
                                   min_value=date(1900, 1, 1), help="R03 (opcional)")
            c1, c2, c3 = st.columns(3)
            d_ap = c1.date_input("Resultado do AP", para_data(at["data_resultado_ap"]), format="DD/MM/YYYY",
                                 disabled=pac.id != 2, help="R12")
            d_pos2 = c2.date_input("2ª consulta pós", para_data(at["data_consulta_pos_2"]), format="DD/MM/YYYY",
                                   disabled=pac.id != 2, help="R12")
            v_aih = c3.number_input("Valor AIH (informativo)", 0.0, value=float(at["valor_aih"] or 0), format="%.2f")
            just = st.text_input("Justificativa de alta antes de 48h (se houver no prontuário)",
                                 at["justificativa_alta_precoce"] or "", disabled=pac.internacao_minima_h == 0, help="R16")

        # ---------------- itens cobrados e extras
        with aba_itens:
            st.markdown("**Itens cobrados** — por padrão, pacote cheio = todos os itens (dúvida 10). Ajuste se o hospital cobrou menos.")
            linhas_it = [{"SIGTAP": it.sigtap, "Item": it.descricao, "Prevista": it.qtd_prevista,
                          "Cobrada": caso.cobrados.get(it.sigtap, 0), "Valor unit.": it.valor(caso.data_ref)}
                         for it in pac.itens]
            for sig, q in caso.cobrados.items():
                if not pac.item(sig):
                    fora = P.itens_fora_do_pacote.get(sig, {})
                    linhas_it.append({"SIGTAP": sig, "Item": f"{fora.get('descricao', sig)} (fora do pacote)",
                                      "Prevista": 0, "Cobrada": q, "Valor unit.": float(fora.get("valor", 0))})
            if not pac.tem_oci and "09.02.01.001-8" not in caso.cobrados:
                linhas_it.append({"SIGTAP": "09.02.01.001-8", "Item": "OCI risco cirúrgico (fora do pacote)",
                                  "Prevista": 0, "Cobrada": 0, "Valor unit.": 130.0})
            ed_it = st.data_editor(pd.DataFrame(linhas_it), key=f"it_{at_id}", hide_index=True, use_container_width=True,
                                   disabled=["SIGTAP", "Item", "Prevista", "Valor unit."],
                                   column_config={"Cobrada": st.column_config.NumberColumn(min_value=0, max_value=20, step=1),
                                                  "Valor unit.": st.column_config.NumberColumn(format="R$ %.2f")})
            st.markdown("**Itens extras** (fora do pacote: TC, USG, complicação, UTI) — valor informado pelo hospital.")
            df_ex = pd.DataFrame([{
                "Tipo": EXTRA_TIPOS.get(e["tipo"], e["tipo"]), "SIGTAP": e["sigtap"] or "", "Qtd": e["qtd"],
                "Valor cobrado": e["valor_cobrado"], "Tem justificativa": bool(e["tem_justificativa"]),
                "Data exame prévio": para_data(e["data_exame_previo"]), "Data do exame": para_data(e["data_exame"]),
            } for e in caso.extras], columns=["Tipo", "SIGTAP", "Qtd", "Valor cobrado", "Tem justificativa",
                                              "Data exame prévio", "Data do exame"])
            for col in ("Data exame prévio", "Data do exame"):
                df_ex[col] = pd.to_datetime(df_ex[col], errors="coerce")
            ed_ex = st.data_editor(df_ex, key=f"ex_{at_id}", hide_index=True, use_container_width=True, num_rows="dynamic",
                                   column_config={
                                       "Tipo": st.column_config.SelectboxColumn(options=list(EXTRA_TIPOS.values()), required=True),
                                       "Qtd": st.column_config.NumberColumn(min_value=1, step=1, default=1),
                                       "Valor cobrado": st.column_config.NumberColumn(format="R$ %.2f", min_value=0.0),
                                       "Tem justificativa": st.column_config.CheckboxColumn(default=False),
                                       "Data exame prévio": st.column_config.DateColumn(format="DD/MM/YYYY"),
                                       "Data do exame": st.column_config.DateColumn(format="DD/MM/YYYY"),
                                   })

        # ---------------- observação
        with aba_obs:
            st.markdown("**Rascunho gerado** (checklist + decisões, padrão Agosto/26):")
            st.code(at["observacao_rascunho"] or "(salve o paciente para gerar)", language=None, wrap_lines=True)
            usar_rasc = st.checkbox("Usar o rascunho automático", value=at["observacao_final"] is None)
            texto = st.text_area("Texto final (vai para a coluna OBSERVAÇÕES)",
                                 at["observacao_final"] if at["observacao_final"] is not None else (at["observacao_rascunho"] or ""),
                                 height=160, disabled=False, help="Desmarque 'usar o rascunho' para que o texto editado valha.")

        s1, s2, _ = st.columns([1, 1.4, 3])
        salvar = s1.form_submit_button("💾 Salvar", type="secondary")
        salvar_prox = s2.form_submit_button("💾 Salvar e próximo ▶", type="primary")

    if salvar or salvar_prox:
        def _d(v):
            if v is None or (isinstance(v, float) and pd.isna(v)) or v is pd.NaT:
                return None
            try:
                if pd.isna(v):
                    return None
            except (TypeError, ValueError):
                pass
            return v.isoformat()[:10] if hasattr(v, "isoformat") else str(v)

        docs_novos = {}
        for _, r in ed_chk.iterrows():
            docs_novos[r["id"]] = {"status": STATUS_DE.get(r["Status"]), "data_documento": _d(r["Data"]),
                                   "motivo_irregularidade": r["Motivo da irregularidade"] or None,
                                   "observacao": r["Observação"] or None}
        servico.salvar_documentos(conn, at_id, docs_novos)
        valores = {r["SIGTAP"]: float(r["Valor unit."]) for _, r in ed_it.iterrows()}
        servico.salvar_cobrados(conn, at_id, {r["SIGTAP"]: int(r["Cobrada"] or 0) for _, r in ed_it.iterrows()}, valores)
        inv = {v: k for k, v in EXTRA_TIPOS.items()}
        servico.salvar_extras(conn, at_id, [{
            "tipo": inv.get(r["Tipo"]), "sigtap": r["SIGTAP"] or None, "qtd": int(r["Qtd"] or 1) if pd.notna(r["Qtd"]) else 1,
            "valor_cobrado": float(r["Valor cobrado"] or 0) if pd.notna(r["Valor cobrado"]) else 0.0,
            "tem_justificativa": bool(r["Tem justificativa"]) if pd.notna(r["Tem justificativa"]) else False,
            "data_exame_previo": _d(r["Data exame prévio"]), "data_exame": _d(r["Data do exame"]),
        } for _, r in ed_ex.iterrows() if r["Tipo"]])
        todos_marcados = all(d["status"] for d in docs_novos.values())
        status = "com_pendencia" if pendencia else ("conferido" if todos_marcados else "em_conferencia")
        servico.salvar_atendimento(conn, at_id, {
            "risco_cardiologista": int(cardio), "risco_indicou_uti": int(uti), "houve_complicacao": int(compl),
            "houve_obito": int(obito), "correcoes": json.dumps({k: v for k, v in novos_corr.items() if v}),
            "data_autorizacao": _d(d_aut), "data_encaminhamento": _d(d_enc), "data_nascimento": _d(d_nasc),
            "data_resultado_ap": _d(d_ap), "data_consulta_pos_2": _d(d_pos2), "valor_aih": v_aih or None,
            "justificativa_alta_precoce": just or None, "status": status,
            "observacao_final": None if usar_rasc else texto,
        })
        aps = servico.validar_atendimento(conn, at_id, P)
        bloq = [a for a in aps if a.efeito == "bloqueio"]
        if bloq:
            st.session_state["_aviso"] = ("error", "Salvo, mas há bloqueio: " + " ".join(a.mensagem for a in bloq))
        else:
            st.session_state["_aviso"] = ("success", f"{nome_ef}: salvo ({servico.STATUS_ATEND[status].lower()}).")
        if salvar_prox and idx < len(ids) - 1:
            st.session_state["at_id"] = ids[idx + 1]
        st.rerun()

    aviso = st.session_state.pop("_aviso", None)
    if aviso:
        getattr(st, aviso[0])(aviso[1])

    # ------------------------------------------------------------------ painel de cálculo
    st.markdown("##### Cálculo base (seção 4.1) e apontamentos deste paciente")
    itens, aprovado, glosa = calculo_base(caso)
    st.dataframe(pd.DataFrame([{
        "SIGTAP": i.sigtap, "Item": i.descricao, "Prevista": i.prevista, "Cobrada": i.cobrada,
        "Comprovada": i.presentes, "Aprovada": i.aprovada, "Valor unit.": brl(i.valor_unitario),
        "Aprovado": brl(i.valor_aprovado),
    } for i in itens]), hide_index=True, use_container_width=True)
    c1, c2, c3 = st.columns(3)
    c1.metric("Cobrado (pacote)", brl(caso.valor_cobrado))
    c2.metric("Aprovado proposto", brl(aprovado))
    c3.metric("Glosa proposta", brl(glosa))
    aps = servico.apontamentos(conn, at_id)
    decs = servico.decisoes(conn, at_id)
    if aps:
        st.dataframe(pd.DataFrame([{
            "Regra": a["regra"], "Efeito proposto": EFEITOS.get(a["efeito"], a["efeito"]), "Mensagem": a["mensagem"],
            "Valor em risco": brl(a["valor_em_risco"]) if a["valor_em_risco"] else "", "Cláusula": a["clausula"],
            "Decisão": (decs.get(a["chave"]) or {}).get("decisao", "pendente"),
        } for a in aps]), hide_index=True, use_container_width=True)
        st.caption("As decisões são tomadas na tela **3. Validação**.")
    else:
        st.caption("Sem apontamentos (ou paciente ainda não validado).")
