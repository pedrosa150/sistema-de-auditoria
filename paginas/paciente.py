"""Tela 2b — Conferência de um paciente (seção 7.2).

Abre a partir da lista (paginas/conferencia.py). O checklist é um formulário:
caixa de marcar para o que é sim/não, campo de data com calendário e campo
numérico para quantidades. Nada é gravado até o auditor clicar em Salvar.
"""
import html
import json
from datetime import date

import streamlit as st

from nucleo import observacao, servico
from nucleo.calculo import CAMPOS_CORRIGIVEIS, iniciais, para_data, sem_cirurgia_cobrada
from nucleo.cobranca import linhas_do_pacote
from nucleo.regras import EFEITOS, LADOS, Contexto, conta_do_cobrado, nome_regra, tipos_extras
from nucleo import acesso
from ui_comum import (aviso_fechada, brl, cabecalho, competencia_ativa, conexao, conexao_acesso, mensagem, params, por,
                      secao, tag)

conn, P = conexao(), params()
comp = competencia_ativa()
cid = comp["id"]
ats = servico.atendimentos(conn, cid)
LISTA = "paginas/conferencia.py"

TAG_STATUS = {"nao_iniciado": "neutro", "em_conferencia": "alerta", "conferido": "ok", "com_pendencia": "erro"}
EXTRA_TIPOS = tipos_extras(P)   # por contrato (contrato.yaml, regras.tipos_extras); HUEB: TC, USG, complicação, UTI
# Consultas que podem ser marcadas "não compareceu, justificado" (IMR 3 por consultas pós, contrato.yaml)
JUSTIFICAVEIS_IMR3 = servico.consultas_justificaveis(P)
LADO_TXT = {"bilateral": "Os dois lados (bilateral)", "direita": "Só o lado direito", "esquerda": "Só o lado esquerdo",
            "nenhuma": "Nenhum lado comprovado"}
EFEITO_TXT = {"glosa_total": "Se faltar: glosa total do paciente", "observacao": "Se faltar: só observação",
              "alerta": "Se faltar: alerta para o auditor"}
COLS_DOC = [0.7, 3.2, 1.5, 1.15]   # Recebido | Documento | Data | Irregular (larga o bastante p/ o quadrado maior)
DATAS_DIRETAS = ("data_admissao", "data_alta")   # corrigidas direto na seção de datas
ICONE_OK = ('<svg width="20" height="20" viewBox="0 0 24 24" aria-label="comprovado"><circle cx="12" cy="12" r="11" '
            'fill="rgba(52,199,89,.16)"/><path d="M7 12.5l3.2 3.2L17 9" fill="none" stroke="#248A3D" stroke-width="2.4" '
            'stroke-linecap="round" stroke-linejoin="round"/></svg>')
ICONE_NAO = ('<svg width="20" height="20" viewBox="0 0 24 24" aria-label="sem comprovação"><circle cx="12" cy="12" '
             'r="11" fill="rgba(255,59,48,.13)"/><path d="M8 8l8 8M16 8l-8 8" stroke="#D70015" stroke-width="2.4" '
             'stroke-linecap="round"/></svg>')
ICONE_NEUTRO = ('<svg width="20" height="20" viewBox="0 0 24 24" aria-label="não cobrado"><circle cx="12" cy="12" '
                'r="11" fill="rgba(118,118,128,.14)"/><path d="M8 12h8" stroke="#8E8E93" stroke-width="2.4" stroke-linecap="round"/></svg>')


def iso(v) -> str | None:
    return v.isoformat() if v else None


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
    lista.append({"uid": novo, "tipo": next(iter(EXTRA_TIPOS)), "sigtap": "", "qtd": 1, "valor_cobrado": 0.0,
                  "tem_justificativa": 0, "data_exame_previo": None, "data_exame": None})


def remover_extra(at_id: int, uid: int) -> None:
    chave = k("extras", at_id)
    st.session_state[chave] = [e for e in st.session_state[chave] if e["uid"] != uid]


todos_ids = [a["id"] for a in ats]
at_id = st.session_state.get("at_id")
if at_id not in todos_ids:
    st.switch_page(LISTA)   # sem paciente escolhido (ou de outra competência): volta para a lista

# Anterior/Próximo seguem a lista como estava filtrada quando o paciente foi aberto.
ids = [i for i in st.session_state.get("lista_ids", []) if i in todos_ids]
if at_id not in ids:
    ids = todos_ids
idx = ids.index(at_id)
at = next(a for a in ats if a["id"] == at_id)
pac = P.pacotes[at["pacote_id"]]
caso = servico.carregar_caso(conn, at_id, P, at, comp)
corr = json.loads(at["correcoes"] or "{}")
docs_salvos = caso.docs
docs_pac = P.documentos_do_pacote(pac.id)


nome_ef = corr.get("nome") or at["nome"]
nav = cabecalho(2, f"{at['ordem']}. {nome_ef}", trilha=["Conferência", f"paciente {idx + 1} de {len(ids)}"],
                voltar=("Lista de pacientes", LISTA), icone_titulo="person")

st.markdown(
    f'<div class="gx-paciente-sub">{tag(servico.STATUS_ATEND[at["status"]], TAG_STATUS[at["status"]])}'
    f'{tag(pac.nome)} <span>{iniciais(nome_ef)}</span> · <span>SIGTAP {pac.sigtap_principal}</span> · '
    f'<span>chave {html.escape(corr.get("chave_sisreg") or at["chave_sisreg"] or "")}</span> · '
    f'<span>cobrado <b>{brl(caso.total_cobrado)}</b></span></div>', unsafe_allow_html=True)
n1, n2 = nav.columns(2)
if n1.button("Anterior", disabled=idx == 0, width="stretch", icon=":material/chevron_left:",
             help="Paciente anterior (sem salvar)"):
    st.session_state["at_id"] = ids[idx - 1]
    st.rerun()
if n2.button("Próximo", disabled=idx == len(ids) - 1, width="stretch", icon=":material/chevron_right:",
             icon_position="right", help="Próximo paciente (sem salvar)"):
    st.session_state["at_id"] = ids[idx + 1]
    st.rerun()

fechada = aviso_fechada(comp)

if toast := st.session_state.pop("_toast", None):
    st.toast(toast[0], icon=f":material/{toast[1]}:")
if aviso := st.session_state.pop("_aviso", None):   # resultado do último salvamento, logo no topo
    mensagem(aviso[1], aviso[0])

if at["itens_declarados"]:
    mensagem(f"<b>O hospital declara:</b> {at['itens_declarados']}")

with st.container(border=True, key="gxc_paciente"):
    aba_chk, aba_itens, aba_obs = st.tabs([":material/checklist: Checklist", ":material/receipt_long: Itens cobrados e extras",
                                           ":material/edit_note: Observação"])

    # ---------------- checklist
    with aba_chk:
        st.button("Marcar todos como recebidos", type="secondary", disabled=fechada, icon=":material/done_all:",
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
            # IMR 3 por consultas pós (058167/2026): consulta não realizada com justificativa comprovada sai da conta
            justificada, obs = False, s.get("observacao")
            if d.id in JUSTIFICAVEIS_IMR3 and not rec:
                justificada = st.checkbox("Paciente não compareceu ou recusou a consulta, com justificativa comprovada "
                                          "(não conta no IMR 3)", value=atual == "nao_se_aplica",
                                          key=k(f"just_{d.id}", at_id))
                if justificada:
                    obs = st.text_input(f"Justificativa: {d.nome}", obs or "", key=k(f"justxt_{d.id}", at_id),
                                        placeholder="Ex.: paciente não compareceu; contato registrado em 10/10/2026")
            st.markdown('<div class="gx-div"></div>', unsafe_allow_html=True)
            status = ("irregular" if irr else "presente") if rec else ("nao_se_aplica" if justificada else "ausente")
            return {"status": status, "data_documento": iso(dt) if rec else None,
                    "motivo_irregularidade": (motivo or None) if rec and irr else None,
                    "observacao": (obs or None) if justificada else s.get("observacao")}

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
            if d.so_com_cirurgia and sem_cirurgia_cobrada(caso):
                # Otorrino: paciente devolvido à regulação (só a consulta cobrada) não tem AIH, boletim nem alta
                docs_novos[d.id] = {"status": "nao_se_aplica"}
                c1, c2 = st.columns([COLS_DOC[0], sum(COLS_DOC[1:])], vertical_alignment="center")
                c1.markdown('<div class="gx-doc-sub">—</div>', unsafe_allow_html=True)
                c2.markdown(f'<div class="gx-doc">{d.nome}</div><div class="gx-doc-sub">Não se aplica: paciente '
                            'não operado (cirurgia não cobrada)</div>', unsafe_allow_html=True)
                st.markdown('<div class="gx-div"></div>', unsafe_allow_html=True)
                continue
            docs_novos[d.id] = linha_doc(d)

        # ---- datas que a planilha não traz e conferência dos dados com o prontuário
        st.markdown('<div class="gx-grupo" style="margin-top:18px">Datas e conferência dos dados</div>',
                    unsafe_allow_html=True)
        cols = st.columns(COLS_DOC)
        for c, t in zip(cols, ["", "Informação", "Data", ""]):
            c.markdown(f'<div class="gx-col">{t}</div>', unsafe_allow_html=True)

        def linha_data(titulo, usada_em, campo, minimo=None):
            c1, c2, c3, _ = st.columns(COLS_DOC, vertical_alignment="center")
            c2.markdown(f'<div class="gx-doc">{titulo}</div><div class="gx-doc-sub">Usada em: {usada_em}</div>',
                        unsafe_allow_html=True)
            extra = {"min_value": minimo} if minimo else {}
            v = c3.date_input(titulo, para_data(at[campo]), format="DD/MM/YYYY", key=k(campo, at_id),
                              label_visibility="collapsed", **extra)
            st.markdown('<div class="gx-div"></div>', unsafe_allow_html=True)
            return v

        # A autorização do SISREG é também a data do encaminhamento (cliente, 13/11/2026): conta os 15 dias
        # até a 1ª consulta e os 90 dias até a cirurgia.
        d_aut = linha_data("Data da autorização no SISREG",
                           f"{nome_regra('R02')} (mais de 90 dias até a cirurgia), {nome_regra('R15', P)} "
                           f"(1ª consulta em até 15 dias) e {nome_regra('R22')}",
                           "data_autorizacao")
        d_nasc = linha_data("Data de nascimento do paciente", nome_regra("R03"), "data_nascimento",
                            minimo=date(1900, 1, 1))

        # Admissão e alta vêm da planilha, mas vale a data do prontuário: o campo já traz a da planilha
        # e, se você trocar, a nova data vira uma correção (a original continua registrada).
        def linha_data_planilha(titulo, usada_em, campo):
            orig = para_data(at[campo])
            c1, c2, c3, _ = st.columns(COLS_DOC, vertical_alignment="center")
            na_planilha = orig.strftime("%d/%m/%Y") if orig else "vazia"
            c2.markdown(f'<div class="gx-doc">{titulo}</div><div class="gx-doc-sub">Usada em: {usada_em} · '
                        f'na planilha: {na_planilha}. Se o prontuário trouxer outra data, informe a correta.</div>',
                        unsafe_allow_html=True)
            v = c3.date_input(titulo, para_data(corr.get(campo)) or orig, format="DD/MM/YYYY",
                              key=k(campo, at_id), label_visibility="collapsed")
            st.markdown('<div class="gx-div"></div>', unsafe_allow_html=True)
            return campo, orig, v

        datas_planilha = [
            # cliente (16/11/2026): a admissão é a autorização do SISREG; vazia, as regras usam a autorização
            linha_data_planilha("Data de admissão", f"{nome_regra('R22')}, prazos das consultas e tempo de "
                                f"internação. Vazia: vale a data da autorização do SISREG", "data_admissao"),
            linha_data_planilha("Data da alta", f"{nome_regra('R22')} e tempo de internação", "data_alta"),
        ]

        c1, c2, _, _ = st.columns(COLS_DOC, vertical_alignment="center")
        confere = c1.checkbox("Dados conferem",
                              value=not any(c not in DATAS_DIRETAS and c in CAMPOS_CORRIGIVEIS for c in corr),
                              key=k("confere", at_id),
                              label_visibility="collapsed")
        c2.markdown('<div class="gx-doc">Dados da planilha conferem com o prontuário</div>'
                    '<div class="gx-doc-sub">Nome, chave, AIH e datas. Desmarque se algo for diferente e '
                    f'informe o correto ({nome_regra("R17")}).</div>', unsafe_allow_html=True)
        novos_corr = {}
        if not confere:
            campos = st.multiselect("Quais dados estão diferentes no prontuário?",
                                    [c for c in CAMPOS_CORRIGIVEIS if c not in DATAS_DIRETAS],
                                    default=[c for c in corr if c in CAMPOS_CORRIGIVEIS and c not in DATAS_DIRETAS],
                                    format_func=CAMPOS_CORRIGIVEIS.get, key=k("campos_div", at_id))
            for campo in campos:
                rotulo = CAMPOS_CORRIGIVEIS[campo]
                c1, c2 = st.columns([1, 1])
                if campo.startswith("data_"):
                    orig = para_data(at[campo])
                    v = c2.date_input(f"{rotulo}: correto no prontuário", para_data(corr.get(campo)),
                                      format="DD/MM/YYYY", key=k(f"c_{campo}", at_id))
                    c1.markdown(f'<div class="gx-doc-sub" style="padding-top:34px">Na planilha: '
                                f'{orig.strftime("%d/%m/%Y") if orig else "vazio"}</div>', unsafe_allow_html=True)
                    novos_corr[campo] = iso(v)
                else:
                    v = c2.text_input(f"{rotulo}: correto no prontuário", corr.get(campo) or "",
                                      key=k(f"c_{campo}", at_id))
                    c1.markdown(f'<div class="gx-doc-sub" style="padding-top:34px">Na planilha: '
                                f'{html.escape(str(at[campo] or "vazio"))}</div>', unsafe_allow_html=True)
                    novos_corr[campo] = v.strip() or None
        for campo, orig, v in datas_planilha:
            if v and v != orig:
                novos_corr[campo] = iso(v)
        st.markdown('<div class="gx-div"></div>', unsafe_allow_html=True)

        st.markdown('<div class="gx-grupo" style="margin-top:18px">Informações do atendimento</div>',
                    unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        cardio = c1.checkbox("Risco cirúrgico feito por cardiologista", value=bool(at["risco_cardiologista"]),
                             key=k("cardio", at_id), disabled=not pac.tem_oci,
                             help=f"R10 · {P.clausula('R10', 'cl. 4.3.4.4.7')}")
        # Vascular: "indicou internação ambulatorial ou UTI" (mesmo campo do banco; o nome vem do contrato)
        uti = c2.checkbox(nome_regra("R20", P), value=bool(at["risco_indicou_uti"]),
                          key=k("uti", at_id), help=f"R20 · {P.clausula('R20', 'cl. 4.3.4.4.6')}")
        compl = c1.checkbox("Houve complicação ou infecção", value=bool(at["houve_complicacao"]),
                            key=k("compl", at_id), help="Entra no IMR 4")
        obito = c2.checkbox("Houve óbito", value=bool(at["houve_obito"]), key=k("obito", at_id),
                            help="Passa a exigir a declaração de óbito")
        # Intercorrência grave não comunicada à fiscalização (Pedro, 08/12/2026): entra no item 4 do relatório e o
        # texto do auditor vira linha da observação. Fica no JSON de correções, como o lado operado.
        interc_atual = corr.get(observacao.CHAVE_INTERCORRENCIA) or ""
        interc = c1.checkbox("Intercorrência grave não comunicada à fiscalização", value=bool(interc_atual),
                             key=k("interc", at_id),
                             help="Entra no item 4 do relatório analítico e o texto abaixo vira linha da observação")
        interc_txt = ""
        if interc:
            interc_txt = st.text_area("O que houve na intercorrência (obrigatório)", interc_atual,
                                      key=k("interc_txt", at_id), height=80,
                                      placeholder="Ex.: hemorragia no pós-operatório imediato, com reabordagem cirúrgica")
            if interc_txt.strip():
                novos_corr[observacao.CHAVE_INTERCORRENCIA] = interc_txt.strip()
        pendencia = c1.checkbox("Com pendência: aguardando documento (cl. 7.3.7)",
                                value=at["status"] == "com_pendencia", key=k("pend", at_id))
        if pac.variante_unilateral:
            # Lado operado conforme a descrição cirúrgica (regras R26 e R28). Guardado no JSON de correções.
            v = pac.variante_unilateral
            lado_atual = corr.get("lateralidade") if corr.get("lateralidade") in LADOS else "bilateral"
            lado = c2.selectbox(
                "Lado comprovado na descrição cirúrgica", LADOS, index=LADOS.index(lado_atual),
                format_func=LADO_TXT.get, key=k("lado", at_id),
                help=f"Só um lado: paga como {v['descricao']} ({v['sigtap']}) e glosa a diferença "
                     f"({nome_regra('R26', P)}). Nenhum lado: glosa total ({nome_regra('R28', P)}). "
                     f"{v.get('clausula', '')}")
            if lado != "bilateral":
                novos_corr["lateralidade"] = lado

        # internação abaixo do mínimo do pacote: justificativa do prontuário (alimenta a regra "Internação abaixo de 48h")
        just = at["justificativa_alta_precoce"]
        adm, alta = caso.at.get("data_admissao"), caso.at.get("data_alta")
        if pac.internacao_minima_h and adm and alta and (alta - adm).days * 24 < pac.internacao_minima_h:
            just = st.text_input(
                f"Justificativa da alta com {(alta - adm).days} dia(s), abaixo de {pac.internacao_minima_h}h "
                "(conforme prontuário)", at["justificativa_alta_precoce"] or "", key=k("just", at_id),
                placeholder="Ex.: boa evolução clínica, alta a pedido. Deixe vazio se não houver justificativa.")

    # ---------------- itens cobrados e extras
    with aba_itens:
        st.markdown(f'<div class="gx-grupo">Itens do pacote · {html.escape(pac.nome)}</div>', unsafe_allow_html=True)
        st.caption("Marque o que o hospital cobrou (a planilha já vem pré-marcada pela coluna OBSERVAÇÃO). "
                   "Cada consulta tem a sua linha: cobrada e com o documento recebido no checklist é aprovada; "
                   "cobrada sem o documento é glosada; não cobrada não entra na conta.")
        status_agora = {d: (v or {}).get("status") for d, v in docs_novos.items()}
        linhas_it = linhas_do_pacote(pac, status_agora, caso.docs_cobrados, caso.cobrados, caso.data_ref)
        SITUACAO_DOC = {"presente": ("Recebido", "ok"), "irregular": ("Irregular", "erro")}

        COLS_IT = [3.4, 0.9, 1.2, 1.2, 1.1]
        cols = st.columns(COLS_IT)
        for c, t in zip(cols, ["Item", "Cobrado", "Documento", "Aprovado", "Glosa"]):
            c.markdown(f'<div class="gx-col">{t}</div>', unsafe_allow_html=True)
        cob_novos: dict[str, int] = {}
        docs_cob_novos: dict[str, list[str]] = {}
        valores: dict[str, float] = {}
        soma_aprov, grupo_atual = 0.0, None
        for ln in linhas_it:
            grupo = "Consultas" if ln["consulta"] else "Cirurgia, risco e exames"
            if grupo != grupo_atual:
                st.markdown(f'<div class="gx-doc-sub" style="margin:10px 0 2px;font-weight:700;'
                            f'text-transform:uppercase;letter-spacing:.05em">{grupo}</div>', unsafe_allow_html=True)
                grupo_atual = grupo
            sig, unit = ln["sigtap"], ln["unit"]
            valores[sig] = unit
            cob_novos.setdefault(sig, 0)
            docs_cob_novos.setdefault(sig, [])
            c1, c2, c3, c4, c5 = st.columns(COLS_IT, vertical_alignment="center")
            c1.markdown(f'<div class="gx-doc">{html.escape(ln["rotulo"])}</div>'
                        f'<div class="gx-doc-sub">SIGTAP {sig} · {brl(unit)}</div>', unsafe_allow_html=True)
            if ln["doc"] is None:   # cobrança acima da quantidade prevista (R07)
                exc = c2.number_input(f"Excedente: {ln['rotulo']}", min_value=0, max_value=20, step=1,
                                      value=int(ln["excesso"]), key=k(f"exc_{sig}", at_id), label_visibility="collapsed")
                cob_novos[sig] += int(exc)
                c3.markdown('<div class="gx-doc-sub">além do contrato</div>', unsafe_allow_html=True)
                aprov, glosa_ln = 0.0, round(exc * unit, 2)
                cobrado = exc > 0
            else:
                cobrado = c2.checkbox(f"Cobrado: {ln['rotulo']}", value=ln["cobrado"],
                                      key=k(f"cob_{sig}_{ln['doc']}", at_id), label_visibility="collapsed")
                st_doc = status_agora.get(ln["doc"])
                txt, cls = SITUACAO_DOC.get(st_doc, ("Não recebido", "neutro" if not cobrado else "erro"))
                c3.markdown(tag(txt, cls), unsafe_allow_html=True)
                q_ln = int(ln.get("qtd") or 1)   # Otorrino: a linha da turbinectomia/AP vale as 2 unidades
                if cobrado:
                    cob_novos[sig] += q_ln
                    docs_cob_novos[sig].append(ln["doc"])
                aprov = round(q_ln * unit, 2) if cobrado and st_doc == "presente" else 0.0
                glosa_ln = round(q_ln * unit, 2) if cobrado and st_doc != "presente" else 0.0
            if cobrado:
                c4.markdown(f'<div class="gx-doc">{brl(aprov)}</div>', unsafe_allow_html=True)
                c5.markdown(f'<div class="gx-glosa">{brl(glosa_ln)}</div>' if glosa_ln
                            else '<div class="gx-doc-sub">—</div>', unsafe_allow_html=True)
            else:
                c4.markdown('<div class="gx-doc-sub">não cobrado</div>', unsafe_allow_html=True)
                c5.markdown('<div class="gx-doc-sub">—</div>', unsafe_allow_html=True)
            st.markdown('<div class="gx-div"></div>', unsafe_allow_html=True)
            soma_aprov += aprov
        soma = sum(q * valores[s] for s, q in cob_novos.items())

        # Itens fora do pacote só aparecem se o hospital cobrou (ex.: OCI numa vasectomia, regra R09)
        fora = dict(P.itens_fora_do_pacote)
        for sig in [s for s in caso.cobrados if not pac.item(s)]:
            f = fora.get(sig, {})
            unit = float(f.get("valor", 0))
            c1, c2, c3, c4, c5 = st.columns(COLS_IT, vertical_alignment="center")
            c1.markdown(f'<div class="gx-doc">{html.escape(f.get("descricao", sig))}</div>'
                        f'<div class="gx-doc-sub">SIGTAP {sig} · não faz parte deste pacote · {brl(unit)}</div>',
                        unsafe_allow_html=True)
            q = c2.number_input(f"Quantidade cobrada: {sig}", min_value=0, max_value=20, step=1,
                                value=int(caso.cobrados.get(sig, 0)), key=k(f"qtd_{sig}", at_id),
                                label_visibility="collapsed")
            c3.markdown(tag("Fora do pacote", "erro"), unsafe_allow_html=True)
            c4.markdown('<div class="gx-doc-sub">—</div>', unsafe_allow_html=True)
            c5.markdown(f'<div class="gx-glosa">{brl(q * unit)}</div>' if q else '<div class="gx-doc-sub">—</div>',
                        unsafe_allow_html=True)
            st.markdown('<div class="gx-div"></div>', unsafe_allow_html=True)
            cob_novos[sig], valores[sig] = int(q), unit
            soma += q * unit
        st.markdown(
            f'<div class="gx-tots"><div class="gx-tot"><span>Cobrado nos itens</span><span class="num">{brl(soma)}</span></div>'
            f'<div class="gx-tot"><span>Itens sem comprovação</span><span class="gx-glosa">'
            f'{"− " + brl(soma - soma_aprov) if soma - soma_aprov > 0.005 else brl(0)}</span></div>'
            f'<div class="gx-tot f"><span>Aprovado pelos itens</span><span>{brl(soma_aprov)}</span></div></div>',
            unsafe_allow_html=True)
        conta = conta_do_cobrado(caso, Contexto(P, date.today()), cob_novos)   # mesmo critério da R08
        if not conta.itens_explicam:
            mensagem(f"Os itens cobrados somam <b>{brl(soma)}</b>, mas a planilha cobra "
                     f"<b>{brl(caso.valor_cobrado)}</b> por este paciente. Confira as marcações da coluna Cobrado.", "alerta")

        st.markdown('<div class="gx-grupo" style="margin-top:18px">Itens extras (fora do pacote)</div>',
                    unsafe_allow_html=True)
        st.caption(f"{', '.join(EXTRA_TIPOS.values())} cobrados à parte. O valor é o informado pelo hospital.")
        chave_ex = k("extras", at_id)
        if chave_ex not in st.session_state:
            st.session_state[chave_ex] = [{"uid": i, **e} for i, e in enumerate(caso.extras)]
        extras_novos = []
        tipos = list(EXTRA_TIPOS)
        for e in st.session_state[chave_ex]:
            u = e["uid"]
            with st.container(border=True, key=f"gxc_sub_{at_id}_{u}"):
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
                c4.button("Remover", key=k(f"ex_rm_{u}", at_id), type="tertiary", icon=":material/delete:",
                          on_click=remover_extra, args=(at_id, u), disabled=fechada)
            extras_novos.append({"id": e.get("id"), "tipo": tipo, "sigtap": sig.strip() or None, "qtd": int(qtd),
                                 "valor_cobrado": float(val), "tem_justificativa": jus,
                                 "data_exame_previo": iso(dprev), "data_exame": iso(dexa)})
        st.button("Adicionar item extra", on_click=adicionar_extra, args=(at_id,), disabled=fechada,
                  icon=":material/add_circle:")

    # ---------------- observação
    with aba_obs:
        st.markdown('<div class="gx-grupo">Rascunho gerado</div>', unsafe_allow_html=True)
        st.caption("Montado a partir do checklist e das decisões (padrão Agosto/26). Atualiza ao salvar.")
        st.code(at["observacao_rascunho"] or "(salve o paciente para gerar)", language=None, wrap_lines=True)
        if observacao.texto_final_desatualizado(at):
            mensagem("<b>O rascunho mudou depois que o texto final foi editado</b> (nova decisão ou correção). "
                     "Revise o texto final: ele não acompanha o rascunho sozinho.", "alerta")
            revisado = st.checkbox("Revisei o texto final", key=k("revisado", at_id))
        else:
            revisado = False
        usar_rasc = st.checkbox("Usar o rascunho automático na coluna OBSERVAÇÕES",
                                value=at["observacao_final"] is None, key=k("usar_rasc", at_id))
        if usar_rasc:   # com o rascunho em uso, o campo mostra sempre o rascunho atual (não o da 1ª abertura)
            st.session_state[k("texto", at_id)] = at["observacao_rascunho"] or ""
        texto = st.text_area("Texto final", at["observacao_final"] if at["observacao_final"] is not None
                             else (at["observacao_rascunho"] or ""), height=160, disabled=usar_rasc,
                             key=k("texto", at_id))

    # barra fixa: acompanha a rolagem do formulário, então salvar nunca fica "lá embaixo"
    with st.container(key="gx_acoes"):
        s0, s1, s2, s3 = st.columns([1.35, 0.95, 1.1, 1.65], vertical_alignment="center")
        s0.caption("Concluir libera o paciente para o fechamento.")
        salvar = s1.button("Salvar", width="stretch", key=k("salvar", at_id), disabled=fechada,
                           icon=":material/save:", help="Grava e mantém o paciente em conferência")
        concluir = s2.button("Concluir", type="primary", width="stretch", key=k("concluir", at_id),
                             disabled=fechada, icon=":material/check_circle:", help="Grava e marca como conferido")
        concluir_prox = s3.button("Concluir e próximo", type="primary", width="stretch", key=k("concluir_prox", at_id),
                                  disabled=fechada or idx == len(ids) - 1, icon=":material/arrow_forward:",
                                  icon_position="right", help="Grava, marca como conferido e abre o próximo da lista")

if (salvar or concluir or concluir_prox) and (sem_just := servico.justificativas_faltando(P, docs_novos)):
    # "não compareceu" sem o motivo: nada é gravado (revisão v6, 1.5)
    mensagem("<b>Nada foi salvo.</b> Escreva a justificativa do não comparecimento (ou desmarque a caixa):", "erro",
             sem_just)
    salvar = concluir = concluir_prox = False
if (salvar or concluir or concluir_prox) and interc and not interc_txt.strip():
    mensagem("<b>Nada foi salvo.</b> Escreva o que houve na intercorrência grave (ou desmarque a caixa).", "erro")
    salvar = concluir = concluir_prox = False
if salvar or concluir or concluir_prox:
    chaves_antes = {caso.at.get("chave_sisreg"), caso.at.get("aih_planilha")}
    servico.salvar_documentos(conn, at_id, docs_novos)
    servico.salvar_cobrados(conn, at_id, cob_novos, valores, docs_cob_novos)
    servico.salvar_extras(conn, at_id, extras_novos)
    status = "com_pendencia" if pendencia else ("em_conferencia" if salvar else "conferido")
    servico.salvar_atendimento(conn, at_id, {
        "risco_cardiologista": int(cardio), "risco_indicou_uti": int(uti), "houve_complicacao": int(compl),
        "houve_obito": int(obito), "status": status, "justificativa_alta_precoce": (just or "").strip() or None,
        "data_autorizacao": iso(d_aut), "data_nascimento": iso(d_nasc),
        "correcoes": json.dumps({c: v for c, v in novos_corr.items() if v}),
        "observacao_final": None if usar_rasc else texto,
        # referência do rascunho em que o texto manual se baseia: muda quando o texto é editado ou revisado
        "observacao_base": None if usar_rasc else (
            observacao.assinatura(at["observacao_rascunho"])
            if (texto != at["observacao_final"] or not at["observacao_base"] or revisado) else at["observacao_base"]),
    })
    acesso.registrar(conn, por(), "salvou_conferencia" if status == "em_conferencia" else "concluiu_conferencia",
                     competencia_id=cid, atendimento_id=at_id, detalhe=servico.STATUS_ATEND[status],
                     conn_acesso=conexao_acesso())
    aps = servico.validar_atendimento(conn, at_id, P)
    # duplicidade: revalida quem tinha ou passou a ter a mesma chave SISREG ou AIH (plano M5)
    servico.revalidar_duplicados(conn, at_id, chaves_antes, P)
    bloq = [a for a in aps if a.efeito == "bloqueio" and a.detalhe != "em_conferencia"]
    if bloq:
        st.session_state["_aviso"] = ("erro", "<b>Salvo, mas há bloqueio:</b> " + " ".join(a.mensagem for a in bloq))
    else:
        st.session_state["_aviso"] = ("sucesso", f"<b>{nome_ef}</b> salvo "
                                                 f"({servico.STATUS_ATEND[status].lower()}).")
    st.session_state["_toast"] = (f"{nome_ef}: {'concluído' if status != 'em_conferencia' else 'salvo'}",
                                  "check_circle" if not bloq else "warning")
    limpar_estado(at_id)
    if concluir_prox and idx < len(ids) - 1:
        st.session_state["at_id"] = ids[idx + 1]
    st.rerun()


# ------------------------------------------------------------------ painel de cálculo
# Formato de extrato: um item por linha, com o fechamento embaixo (proposta D).
secao("Cálculo do pacote", "calculate")
def glosa_html(v):
    return f'<div class="gx-glosa-p">glosa {brl(v)}</div>' if v else ""


linhas_ext = []
TXT_DOC = {"presente": "documento recebido", "irregular": "documento irregular"}
for ln in linhas_do_pacote(pac, {d: caso.status(d) for d in caso.docs}, caso.docs_cobrados, caso.cobrados,
                           caso.data_ref):
    if not ln["cobrado"]:
        icone, situacao = ICONE_NEUTRO, "não cobrado"
    elif ln["glosa"]:
        icone = ICONE_NAO
        situacao = "cobrado acima do previsto" if ln["doc"] is None else             f"cobrado · {TXT_DOC.get(ln['status'], 'documento não recebido')}"
    else:
        icone, situacao = ICONE_OK, "cobrado · documento recebido"
    linhas_ext.append(
        f'<div class="gx-it">{icone}<div><div class="d">{html.escape(ln["rotulo"])}</div>'
        f'<div class="s">SIGTAP {ln["sigtap"]} · {brl(ln["unit"])}</div></div>'
        f'<div class="q">{situacao}</div>'
        f'<div class="v"><div class="num">{brl(ln["aprovado"]) if ln["cobrado"] else "—"}</div>'
        f'{glosa_html(ln["glosa"])}</div></div>')
for sig in [s for s in caso.cobrados if not pac.item(s)]:
    f_ = P.itens_fora_do_pacote.get(sig, {})
    v_ = caso.cobrados[sig] * float(f_.get("valor", 0))
    linhas_ext.append(
        f'<div class="gx-it">{ICONE_NAO}<div><div class="d">{html.escape(f_.get("descricao", sig))}</div>'
        f'<div class="s">SIGTAP {sig} · não faz parte deste pacote</div></div>'
        f'<div class="q">cobrado {caso.cobrados[sig]}</div>'
        f'<div class="v"><div class="num">—</div><div class=gx-glosa-p>glosa {brl(v_)}</div></div></div>')
# Totais pelos apontamentos (mesma conta do fechamento): inclui glosa total, valor acima do contrato etc.
prop = servico.resultado_proposto(conn, at_id, P)
aps_glosa = [a for a in servico.apontamentos(conn, at_id) if a["efeito"] in ("glosa_item", "glosa_total")]
if prop.glosa_total:
    motivo = next((nome_regra(a["regra"]) for a in aps_glosa if a["efeito"] == "glosa_total"), "")
    txt_glosa = f"Glosa total proposta ({motivo.lower()})"
elif aps_glosa:
    txt_glosa = f"Glosa proposta ({len(aps_glosa)} apontamento{'s' if len(aps_glosa) != 1 else ''})"
else:
    txt_glosa = "Glosa proposta"
extras_txt = (f'<div class="gx-tot"><span>Itens extras cobrados</span>'
              f'<span class="num">{brl(caso.valor_extras)}</span></div>') if caso.extras else ""
st.markdown(
    '<div class="gx-ext">' + "".join(linhas_ext) +
    f'<div class="gx-tots"><div class="gx-tot"><span>Valor cobrado (pacote)</span><span class="num">{brl(caso.valor_cobrado)}</span></div>'
    f'{extras_txt}'
    f'<div class="gx-tot"><span>{txt_glosa}</span><span class="gx-glosa">{"− " + brl(prop.glosa) if prop.glosa else brl(0)}</span></div>'
    f'<div class="gx-tot f"><span>Aprovado proposto</span><span>{brl(prop.aprovado)}</span></div></div></div>',
    unsafe_allow_html=True)
st.caption("Proposta do sistema antes da decisão do auditor. A glosa que vale é a decidida na etapa Validação.")

secao("Apontamentos deste paciente", "flag")
aps = servico.apontamentos(conn, at_id)
decs = servico.decisoes(conn, at_id)
COR_EFEITO = {"glosa_total": "var(--gx-vermelho)", "glosa_item": "var(--gx-vermelho)", "bloqueio": "var(--gx-vermelho)",
              "alerta": "var(--gx-amarelo)", "observacao": "var(--gx-azul)"}
SITUACAO = {"glosar": ("Glosado", "erro"), "aceitar": ("Aceito", "ok")}
if aps:
    blocos = []
    for a in aps:
        d = decs.get(a["chave"])
        if a["efeito"] == "bloqueio":
            sit = tag("Corrigir dado", "erro")
        elif d and not d["orfa"] and d["desatualizada"]:
            sit = tag("Decidir de novo", "alerta")
        elif d and not d["orfa"]:
            sit = tag(*SITUACAO[d["decisao"]])
        else:
            sit = tag("Pendente", "alerta")
        valor = f'<span class="gx-glosa">{brl(a["valor_em_risco"])}</span>' if a["valor_em_risco"] else "<span></span>"
        blocos.append(
            f'<div class="gx-ap" style="--c:{COR_EFEITO.get(a["efeito"], "var(--cinza)")}">'
            f'<div><b>{nome_regra(a["regra"])}</b> <span class="gx-ef">{EFEITOS.get(a["efeito"], a["efeito"])}</span>'
            f'<div class="msg">{html.escape(a["mensagem"])}</div>'
            f'<div class="cl">{html.escape(a["clausula"] or "")}</div></div>{valor}{sit}</div>')
    st.markdown("".join(blocos), unsafe_allow_html=True)
    st.caption("As decisões são tomadas na etapa Validação.")
else:
    st.caption("Sem apontamentos (ou paciente ainda não salvo).")
