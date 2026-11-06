"""Tela 2 — Pacientes e conferência (seção 7.2).

O checklist é um formulário: caixa de marcar para o que é sim/não, campo de
data com calendário e campo numérico para quantidades. Nada é gravado até o
auditor clicar em Salvar.
"""
import json
from datetime import date

import pandas as pd
import streamlit as st

from nucleo import servico
from nucleo.calculo import CAMPOS_CORRIGIVEIS, calculo_base, iniciais, para_data
from nucleo.regras import EFEITOS
from ui_comum import brl, cabecalho, cartoes, competencia_ativa, conexao, mensagem, params, secao, tag

conn, P = conexao(), params()
comp = competencia_ativa()
cid = comp["id"]
ats = servico.atendimentos(conn, cid)

cabecalho(2, "Conferência paciente a paciente",
          "Com o prontuário ao lado, marque os documentos recebidos. "
          "O sistema só conhece o que você registrar aqui.")

TAG_STATUS = {"nao_iniciado": "neutro", "em_conferencia": "alerta", "conferido": "ok", "com_pendencia": "erro"}
EXTRA_TIPOS = {"tc": "Tomografia de abdome total", "usg": "USG de próstata",
               "complicacao": "Complicação/intercorrência", "uti": "Diária de UTI"}
EFEITO_TXT = {"glosa_total": "Se faltar: glosa total do paciente", "observacao": "Se faltar: só observação",
              "alerta": "Se faltar: alerta para o auditor"}
COLS_DOC = [0.7, 3.4, 1.5, 0.9]   # Recebido | Documento | Data | Irregular
SIG_OCI = "09.02.01.001-8"


def iso(v) -> str | None:
    return v.isoformat() if v else None


def data_br(v) -> str:
    d = para_data(v)
    return d.strftime("%d/%m/%Y") if d else ""


def k(nome: str, at_id: int) -> str:
    """Chave de widget por paciente; o sufixo permite limpar tudo depois de salvar."""
    return f"{nome}__a{at_id}"


def limpar_estado(at_id: int) -> None:
    suf = f"__a{at_id}"
    for chave in [c for c in st.session_state if isinstance(c, str) and c.endswith(suf)]:
        del st.session_state[chave]


def marcar_todos(at_id: int, doc_ids: list[str]) -> None:
    for d in doc_ids:
        st.session_state[k(f"rec_{d}", at_id)] = True


def adicionar_extra(at_id: int) -> None:
    lista = st.session_state[k("extras", at_id)]
    novo = max([e["uid"] for e in lista], default=-1) + 1
    lista.append({"uid": novo, "tipo": "tc", "sigtap": "", "qtd": 1, "valor_cobrado": 0.0,
                  "tem_justificativa": 0, "data_exame_previo": None, "data_exame": None})


def remover_extra(at_id: int, uid: int) -> None:
    chave = k("extras", at_id)
    st.session_state[chave] = [e for e in st.session_state[chave] if e["uid"] != uid]


# ------------------------------------------------------------------ lista lateral
col_lista, col_form = st.columns([1, 2.4], gap="large")

with col_lista:
    busca = st.text_input("Buscar nome ou chave", key="busca_pac", placeholder="Ex.: SILVA")
    f1, f2 = st.columns(2)
    filtro_pac = f1.selectbox("Pacote", ["Todos"] + [p.nome for p in P.pacotes.values()], key="filtro_pac")
    filtro_st = f2.selectbox("Situação", ["Todas"] + list(servico.STATUS_ATEND.values()), key="filtro_st")
    vis = []
    for a in ats:
        nome = json.loads(a["correcoes"] or "{}").get("nome") or a["nome"]
        if busca and busca.upper() not in nome.upper() and busca not in (a["chave_sisreg"] or ""):
            continue
        if filtro_pac != "Todos" and P.pacotes[a["pacote_id"]].nome != filtro_pac:
            continue
        if filtro_st != "Todas" and servico.STATUS_ATEND[a["status"]] != filtro_st:
            continue
        vis.append(a)
    n_conf = sum(1 for a in ats if a["status"] in ("conferido", "com_pendencia"))
    st.progress(n_conf / max(1, len(ats)), text=f"{n_conf} de {len(ats)} pacientes conferidos")
    df = pd.DataFrame([{
        "Nº": a["ordem"], "Nome": a["nome"], "Pacote": P.pacotes[a["pacote_id"]].nome.split()[0],
        "Situação": servico.STATUS_ATEND[a["status"]],
    } for a in vis])
    sel = st.dataframe(df, hide_index=True, width="stretch", height=600, on_select="rerun",
                       selection_mode="single-row", key=f"lista_{cid}",
                       column_config={"Nº": st.column_config.NumberColumn(width=45),
                                      "Situação": st.column_config.TextColumn(width=110)})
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
docs_pac = P.documentos_do_pacote(pac.id)

# ------------------------------------------------------------------ formulário
with col_form:
    nome_ef = corr.get("nome") or at["nome"]
    cab1, cab2 = st.columns([3, 2], vertical_alignment="center")
    cab1.markdown(
        f'<p class="gx-paciente">{at["ordem"]}. {nome_ef}</p>'
        f'<div class="gx-paciente-sub">{tag(servico.STATUS_ATEND[at["status"]], TAG_STATUS[at["status"]])}'
        f'{tag(pac.nome)} {iniciais(nome_ef)} · SIGTAP {pac.sigtap_principal} · chave '
        f'{corr.get("chave_sisreg") or at["chave_sisreg"]} · cobrado {brl(caso.total_cobrado)}</div>',
        unsafe_allow_html=True)
    n1, n2 = cab2.columns(2)
    if n1.button("Anterior", disabled=idx == 0, width="stretch"):
        st.session_state["at_id"] = ids[idx - 1]
        st.rerun()
    if n2.button("Próximo", disabled=idx == len(ids) - 1, width="stretch"):
        st.session_state["at_id"] = ids[idx + 1]
        st.rerun()

    if at["itens_declarados"]:
        mensagem(f"<b>O hospital declara:</b> {at['itens_declarados']}")

    with st.container(border=True):
        aba_chk, aba_dados, aba_itens, aba_obs = st.tabs(
            ["Checklist", "Dados e datas", "Itens cobrados e extras", "Observação"])

        # ---------------- checklist
        with aba_chk:
            st.button("Marcar todos como recebidos", type="tertiary",
                      on_click=marcar_todos, args=(at_id, [d.id for d in docs_pac if d.id != "declaracao_obito"]),
                      help="Marca todos os documentos; depois desmarque só o que faltar")

            houve_obito = st.session_state.get(k("obito", at_id), bool(at["houve_obito"]))
            docs_novos: dict[str, dict] = {}

            def linha_doc(d) -> dict:
                s = docs_salvos.get(d.id) or {}
                atual = s.get("status")
                c1, c2, c3, c4 = st.columns(COLS_DOC, vertical_alignment="center")
                rec = c1.checkbox("Recebido", value=atual in ("presente", "irregular"),
                                  key=k(f"rec_{d.id}", at_id), label_visibility="collapsed")
                it = pac.item_do_documento(d.id) if d.escopo == "item" else None
                sub = (f"Comprova: {it.descricao} · {brl(it.valor(caso.data_ref))}" if it
                       else EFEITO_TXT.get(d.efeito, ""))
                c2.markdown(f'<div class="gx-doc">{d.nome}</div><div class="gx-doc-sub">{sub}</div>',
                            unsafe_allow_html=True)
                dt = None
                if d.pede_data:
                    dt = c3.date_input("Data do documento", para_data(s.get("data_documento")), format="DD/MM/YYYY",
                                       key=k(f"dt_{d.id}", at_id), label_visibility="collapsed", disabled=not rec)
                irr = c4.checkbox("Irregular", value=atual == "irregular", key=k(f"irr_{d.id}", at_id),
                                  disabled=not rec, help="Sem assinatura, carimbo, data ou de outro paciente")
                motivo = s.get("motivo_irregularidade")
                if rec and irr:
                    motivo = st.text_input(f"Motivo da irregularidade: {d.nome}", motivo or "",
                                           key=k(f"mot_{d.id}", at_id),
                                           placeholder="Ex.: sem assinatura, carimbo ou data")
                st.markdown('<div class="gx-div"></div>', unsafe_allow_html=True)
                status = ("irregular" if irr else "presente") if rec else "ausente"
                return {"status": status, "data_documento": iso(dt) if rec else None,
                        "motivo_irregularidade": (motivo or None) if rec and irr else None,
                        "observacao": s.get("observacao")}

            def titulos():
                cols = st.columns(COLS_DOC)
                for c, t in zip(cols, ["Recebido", "Documento", "Data", "Irregular"]):
                    c.markdown(f'<div class="gx-col">{t}</div>', unsafe_allow_html=True)

            st.markdown('<div class="gx-grupo">Documentos que comprovam os itens do pacote</div>',
                        unsafe_allow_html=True)
            titulos()
            for d in docs_pac:
                if d.escopo == "item":
                    docs_novos[d.id] = linha_doc(d)

            st.markdown('<div class="gx-grupo" style="margin-top:18px">Documentos gerais do paciente</div>',
                        unsafe_allow_html=True)
            titulos()
            for d in docs_pac:
                if d.escopo != "geral":
                    continue
                if d.id == "declaracao_obito" and not houve_obito:
                    docs_novos[d.id] = {"status": "nao_se_aplica"}
                    continue
                docs_novos[d.id] = linha_doc(d)

            st.markdown('<div class="gx-grupo" style="margin-top:18px">Informações do atendimento</div>',
                        unsafe_allow_html=True)
            c1, c2 = st.columns(2)
            cardio = c1.checkbox("Risco cirúrgico feito por cardiologista", value=bool(at["risco_cardiologista"]),
                                 key=k("cardio", at_id), disabled=not pac.tem_oci, help="R10 · cl. 4.3.4.4.7")
            uti = c2.checkbox("Risco cirúrgico indicou UTI", value=bool(at["risco_indicou_uti"]),
                              key=k("uti", at_id), help="R20 · cl. 4.3.4.4.6")
            compl = c1.checkbox("Houve complicação ou infecção", value=bool(at["houve_complicacao"]),
                                key=k("compl", at_id), help="Entra no IMR 4")
            obito = c2.checkbox("Houve óbito", value=bool(at["houve_obito"]), key=k("obito", at_id),
                                help="Passa a exigir a declaração de óbito")
            pendencia = c1.checkbox("Com pendência: aguardando documento (cl. 7.3.7)",
                                    value=at["status"] == "com_pendencia", key=k("pend", at_id))

        # ---------------- dados
        with aba_dados:
            st.markdown('<div class="gx-grupo">Correção conforme prontuário</div>', unsafe_allow_html=True)
            st.caption("À esquerda o que veio da planilha. Preencha à direita só se o prontuário for diferente "
                       "(isso gera a observação de divergência, regra R17).")
            novos_corr = {}
            for campo, rotulo in CAMPOS_CORRIGIVEIS.items():
                c1, c2 = st.columns(2)
                original = at[campo]
                if campo.startswith("data_"):
                    c1.text_input(rotulo, data_br(original) or "-", disabled=True, key=k(f"o_{campo}", at_id))
                    v = c2.date_input(f"{rotulo} (prontuário)", para_data(corr.get(campo)), format="DD/MM/YYYY",
                                      key=k(f"c_{campo}", at_id))
                    novos_corr[campo] = iso(v)
                else:
                    c1.text_input(rotulo, original or "", disabled=True, key=k(f"o_{campo}", at_id))
                    v = c2.text_input(f"{rotulo} (prontuário)", corr.get(campo) or "", key=k(f"c_{campo}", at_id))
                    novos_corr[campo] = v.strip() or None

            st.markdown('<div class="gx-grupo" style="margin-top:18px">Datas que a planilha não traz</div>',
                        unsafe_allow_html=True)
            c1, c2, c3 = st.columns(3)
            d_aut = c1.date_input("Autorização (SISREG)", para_data(at["data_autorizacao"]), format="DD/MM/YYYY",
                                  key=k("d_aut", at_id), help="R02, R22")
            d_enc = c2.date_input("Encaminhamento", para_data(at["data_encaminhamento"]), format="DD/MM/YYYY",
                                  key=k("d_enc", at_id), help="R15")
            d_nasc = c3.date_input("Nascimento", para_data(at["data_nascimento"]), format="DD/MM/YYYY",
                                   min_value=date(1900, 1, 1), key=k("d_nasc", at_id), help="R03 (opcional)")
            c1, c2, c3 = st.columns(3)
            d_ap = c1.date_input("Resultado do anatomopatológico", para_data(at["data_resultado_ap"]),
                                 format="DD/MM/YYYY", disabled=pac.id != 2, key=k("d_ap", at_id), help="R12")
            d_pos2 = c2.date_input("2ª consulta pós-operatória", para_data(at["data_consulta_pos_2"]),
                                   format="DD/MM/YYYY", disabled=pac.id != 2, key=k("d_pos2", at_id), help="R12")
            v_aih = c3.number_input("Valor da AIH (informativo)", 0.0, value=float(at["valor_aih"] or 0),
                                    format="%.2f", key=k("v_aih", at_id))
            just = st.text_input("Justificativa de alta antes de 48h (se houver no prontuário)",
                                 at["justificativa_alta_precoce"] or "", disabled=pac.internacao_minima_h == 0,
                                 key=k("just", at_id), help="R16")

        # ---------------- itens cobrados e extras
        with aba_itens:
            st.markdown('<div class="gx-grupo">Quantidade cobrada por item</div>', unsafe_allow_html=True)
            st.caption("Pacote cheio = todos os itens cobrados (dúvida 10). Ajuste se o hospital cobrou menos.")
            linhas_it = [(it.sigtap, it.descricao, it.qtd_prevista, it.valor(caso.data_ref)) for it in pac.itens]
            fora = dict(P.itens_fora_do_pacote)
            for sig in caso.cobrados:
                if not pac.item(sig):
                    f = fora.get(sig, {})
                    linhas_it.append((sig, f"{f.get('descricao', sig)} (fora do pacote)", 0, float(f.get("valor", 0))))
            if not pac.tem_oci and SIG_OCI not in caso.cobrados:
                linhas_it.append((SIG_OCI, "OCI avaliação de risco cirúrgico (fora do pacote)", 0,
                                  float(fora.get(SIG_OCI, {}).get("valor", 130.0))))

            cols = st.columns([3.4, 1.2, 1.3])
            for c, t in zip(cols, ["Item", "Qtd cobrada", "Subtotal"]):
                c.markdown(f'<div class="gx-col">{t}</div>', unsafe_allow_html=True)
            cob_novos, valores, soma = {}, {}, 0.0
            for sig, desc, prev, unit in linhas_it:
                c1, c2, c3 = st.columns([3.4, 1.2, 1.3], vertical_alignment="center")
                prev_txt = f"previsto {prev}" if prev else "não faz parte do pacote"
                c1.markdown(f'<div class="gx-doc">{desc}</div>'
                            f'<div class="gx-doc-sub">SIGTAP {sig} · {prev_txt} · {brl(unit)} cada</div>',
                            unsafe_allow_html=True)
                q = c2.number_input(f"Quantidade cobrada: {desc}", min_value=0, max_value=20, step=1,
                                    value=int(caso.cobrados.get(sig, 0)), key=k(f"qtd_{sig}", at_id),
                                    label_visibility="collapsed")
                c3.markdown(f'<div class="gx-doc">{brl(q * unit)}</div>', unsafe_allow_html=True)
                st.markdown('<div class="gx-div"></div>', unsafe_allow_html=True)
                cob_novos[sig], valores[sig] = int(q), unit
                soma += q * unit
            if abs(round(soma, 2) - caso.valor_cobrado) > 0.005:
                mensagem(f"Os itens somam <b>{brl(soma)}</b>, mas a planilha cobra <b>{brl(caso.valor_cobrado)}</b> "
                         "por este paciente.", "alerta")
            else:
                st.caption(f"Os itens somam {brl(soma)}, igual ao valor cobrado na planilha.")

            st.markdown('<div class="gx-grupo" style="margin-top:18px">Itens extras (fora do pacote)</div>',
                        unsafe_allow_html=True)
            st.caption("Tomografia, USG, complicação ou UTI cobradas à parte. O valor é o informado pelo hospital.")
            chave_ex = k("extras", at_id)
            if chave_ex not in st.session_state:
                st.session_state[chave_ex] = [{"uid": i, **e} for i, e in enumerate(caso.extras)]
            extras_novos = []
            tipos = list(EXTRA_TIPOS)
            for e in st.session_state[chave_ex]:
                u = e["uid"]
                with st.container(border=True):
                    c1, c2, c3, c4 = st.columns([2.2, 1.4, 0.8, 1.2])
                    tipo = c1.selectbox("Tipo", tipos, index=tipos.index(e["tipo"]) if e["tipo"] in tipos else 0,
                                        format_func=EXTRA_TIPOS.get, key=k(f"ex_tipo_{u}", at_id))
                    sig = c2.text_input("SIGTAP", e.get("sigtap") or "", key=k(f"ex_sig_{u}", at_id))
                    qtd = c3.number_input("Qtd", min_value=1, max_value=50, step=1, value=int(e.get("qtd") or 1),
                                          key=k(f"ex_qtd_{u}", at_id))
                    val = c4.number_input("Valor cobrado (R$)", min_value=0.0, format="%.2f",
                                          value=float(e.get("valor_cobrado") or 0), key=k(f"ex_val_{u}", at_id))
                    c1, c2, c3, c4 = st.columns([2.2, 1.4, 1.4, 0.8], vertical_alignment="bottom")
                    jus = c1.checkbox("Tem justificativa no prontuário", value=bool(e.get("tem_justificativa")),
                                      key=k(f"ex_jus_{u}", at_id))
                    dprev = c2.date_input("Exame prévio em", para_data(e.get("data_exame_previo")),
                                          format="DD/MM/YYYY", key=k(f"ex_dprev_{u}", at_id), help="R19")
                    dexa = c3.date_input("Exame feito em", para_data(e.get("data_exame")), format="DD/MM/YYYY",
                                         key=k(f"ex_dexa_{u}", at_id))
                    c4.button("Remover", key=k(f"ex_rm_{u}", at_id), type="tertiary",
                              on_click=remover_extra, args=(at_id, u))
                extras_novos.append({"tipo": tipo, "sigtap": sig.strip() or None, "qtd": int(qtd),
                                     "valor_cobrado": float(val), "tem_justificativa": jus,
                                     "data_exame_previo": iso(dprev), "data_exame": iso(dexa)})
            st.button("Adicionar item extra", on_click=adicionar_extra, args=(at_id,))

        # ---------------- observação
        with aba_obs:
            st.markdown('<div class="gx-grupo">Rascunho gerado</div>', unsafe_allow_html=True)
            st.caption("Montado a partir do checklist e das decisões (padrão Agosto/26). Atualiza ao salvar.")
            st.code(at["observacao_rascunho"] or "(salve o paciente para gerar)", language=None, wrap_lines=True)
            usar_rasc = st.checkbox("Usar o rascunho automático na coluna OBSERVAÇÕES",
                                    value=at["observacao_final"] is None, key=k("usar_rasc", at_id))
            texto = st.text_area("Texto final", at["observacao_final"] if at["observacao_final"] is not None
                                 else (at["observacao_rascunho"] or ""), height=160, disabled=usar_rasc,
                                 key=k("texto", at_id))

        s1, s2, _ = st.columns([1, 1.3, 3])
        salvar = s1.button("Salvar", width="stretch", key=k("salvar", at_id))
        salvar_prox = s2.button("Salvar e avançar", type="primary", width="stretch",
                                key=k("salvar_prox", at_id))

    if salvar or salvar_prox:
        servico.salvar_documentos(conn, at_id, docs_novos)
        servico.salvar_cobrados(conn, at_id, cob_novos, valores)
        servico.salvar_extras(conn, at_id, extras_novos)
        status = "com_pendencia" if pendencia else "conferido"
        servico.salvar_atendimento(conn, at_id, {
            "risco_cardiologista": int(cardio), "risco_indicou_uti": int(uti), "houve_complicacao": int(compl),
            "houve_obito": int(obito), "correcoes": json.dumps({c: v for c, v in novos_corr.items() if v}),
            "data_autorizacao": iso(d_aut), "data_encaminhamento": iso(d_enc), "data_nascimento": iso(d_nasc),
            "data_resultado_ap": iso(d_ap), "data_consulta_pos_2": iso(d_pos2), "valor_aih": v_aih or None,
            "justificativa_alta_precoce": just or None, "status": status,
            "observacao_final": None if usar_rasc else texto,
        })
        aps = servico.validar_atendimento(conn, at_id, P)
        bloq = [a for a in aps if a.efeito == "bloqueio"]
        if bloq:
            st.session_state["_aviso"] = ("erro", "<b>Salvo, mas há bloqueio:</b> " + " ".join(a.mensagem for a in bloq))
        else:
            st.session_state["_aviso"] = ("sucesso", f"<b>{nome_ef}</b> salvo "
                                                     f"({servico.STATUS_ATEND[status].lower()}).")
        limpar_estado(at_id)
        if salvar_prox and idx < len(ids) - 1:
            st.session_state["at_id"] = ids[idx + 1]
        st.rerun()

    aviso = st.session_state.pop("_aviso", None)
    if aviso:
        mensagem(aviso[1], aviso[0])

    # ------------------------------------------------------------------ painel de cálculo
    secao("Cálculo base e apontamentos deste paciente")
    itens, aprovado, glosa = calculo_base(caso)
    cartoes([
        ("Cobrado (pacote)", brl(caso.valor_cobrado)),
        ("Aprovado proposto", brl(aprovado), "", "ok"),
        ("Glosa proposta", brl(glosa), "antes da decisão do auditor", "erro" if glosa else "ok"),
    ])
    st.dataframe(pd.DataFrame([{
        "SIGTAP": i.sigtap, "Item": i.descricao, "Prevista": i.prevista, "Cobrada": i.cobrada,
        "Comprovada": i.presentes, "Aprovada": i.aprovada, "Valor unit.": brl(i.valor_unitario),
        "Aprovado": brl(i.valor_aprovado),
    } for i in itens]), hide_index=True, width="stretch")
    aps = servico.apontamentos(conn, at_id)
    decs = servico.decisoes(conn, at_id)
    if aps:
        st.dataframe(pd.DataFrame([{
            "Regra": a["regra"], "Efeito proposto": EFEITOS.get(a["efeito"], a["efeito"]), "Mensagem": a["mensagem"],
            "Valor em risco": brl(a["valor_em_risco"]) if a["valor_em_risco"] else "", "Cláusula": a["clausula"],
            "Decisão": {"glosar": "Glosado", "aceitar": "Aceito", "sobrestar": "Sobrestado"}.get(
                (decs.get(a["chave"]) or {}).get("decisao"), "Pendente"),
        } for a in aps]), hide_index=True, width="stretch")
        st.caption("As decisões são tomadas na etapa Validação.")
    else:
        st.caption("Sem apontamentos (ou paciente ainda não validado).")
