"""Tela 2 — Lista de pacientes da conferência (seção 7.2).

Destaque do próximo paciente a conferir, busca, filtro por pacote e os
pacientes agrupados por situação. Cada linha tem um botão que abre a página
do paciente (paginas/paciente.py).
"""
import html
import json

import streamlit as st

from nucleo import servico
from nucleo.banco import linhas as q
from ui_comum import aviso_fechada, brl, cabecalho, competencia_ativa, conexao, icone, mensagem, params, tag

conn, P = conexao(), params()
comp = competencia_ativa()
cid = comp["id"]
ats = servico.atendimentos(conn, cid)
PACIENTE = "paginas/paciente.py"

feitos = sum(1 for a in ats if a["status"] in ("conferido", "com_pendencia"))
cabecalho(2, "Conferência", "Escolha um paciente para conferir os documentos com o prontuário ao lado.")
st.progress(feitos / max(1, len(ats)), text=f"{feitos} de {len(ats)} pacientes conferidos")

aviso_fechada(comp)

# Apontamentos sem decisão por paciente (uma consulta só)
pend = {r["atendimento_id"]: r["n"] for r in q(conn, """
    SELECT ap.atendimento_id, COUNT(*) n FROM apontamento ap
    JOIN atendimento a ON a.id = ap.atendimento_id
    LEFT JOIN decisao d ON d.atendimento_id = ap.atendimento_id AND d.chave_apontamento = ap.chave AND d.orfa = 0
                         AND d.desatualizada = 0
    WHERE a.competencia_id = ? AND ap.efeito <> 'bloqueio' AND d.id IS NULL
    GROUP BY ap.atendimento_id""", (cid,))}


def nome_de(a) -> str:
    return json.loads(a["correcoes"] or "{}").get("nome") or a["nome"]


def abrir(at_id: int, ordem: list[int]) -> None:
    st.session_state["at_id"] = at_id
    st.session_state["lista_ids"] = ordem
    st.switch_page(PACIENTE)


# ------------------------------------------------------------------ próximo a conferir
proximo = next((a for a in ats if a["status"] == "em_conferencia"), None) \
    or next((a for a in ats if a["status"] == "nao_iniciado"), None)
if proximo:
    pac_p = P.pacotes[proximo["pacote_id"]]
    n_docs = len(P.documentos_do_pacote(pac_p.id))
    with st.container(key="gx_prox"):
        c1, c2 = st.columns([3.4, 1.3], vertical_alignment="center")
        c1.markdown(
            f'<div class="gx-prox-t">{icone("bolt", 16)} {"Continuar de onde parou" if proximo["status"] == "em_conferencia" else "Próximo a conferir"}</div>'
            f'<div class="gx-prox-n">{proximo["ordem"]}. {html.escape(nome_de(proximo))}</div>'
            f'<div class="gx-lin-sub">{pac_p.nome} · chave {html.escape(proximo["chave_sisreg"] or "")} · cobrado '
            f'{brl(proximo["valor_cobrado"])} · {n_docs} documentos no checklist</div>', unsafe_allow_html=True)
        rotulo = "Continuar" if proximo["status"] == "em_conferencia" else "Começar"
        if c2.button(rotulo, type="primary", width="stretch", key="btn_prox", icon=":material/play_arrow:"):
            abrir(proximo["id"], [a["id"] for a in ats])
else:
    mensagem("<b>Todos os pacientes já foram conferidos.</b> Siga para a etapa Validação.", "sucesso")

# ------------------------------------------------------------------ busca e filtros
SITUACOES = {"Todas": None, "Não iniciados": "nao_iniciado", "Em conferência": "em_conferencia",
             "Com pendência": "com_pendencia", "Conferidos": "conferido"}
cont_st = {k: (len(ats) if v is None else sum(1 for a in ats if a["status"] == v)) for k, v in SITUACOES.items()}
cont_pac = {p.curto: sum(1 for a in ats if a["pacote_id"] == p.id) for p in P.pacotes.values()}


def limpar_filtros():
    for chave, valor in (("busca_pac", ""), ("filtro_sit", "Todas"), ("filtro_pac", "Todos"), ("filtro_pend", False)):
        st.session_state[chave] = valor


with st.container(border=True, key="gx_filtros"):
    c1, c2 = st.columns([3, 1.4], vertical_alignment="bottom")
    busca = c1.text_input("Buscar paciente", key="busca_pac", icon=":material/search:",
                          placeholder="Nome, chave SISREG ou nº da AIH")
    so_pend = c2.toggle("Decisões pendentes", key="filtro_pend",
                        help="Mostra só pacientes com apontamentos ainda sem decisão na etapa Validação")
    filtro_sit = st.segmented_control("Situação", list(SITUACOES), default="Todas", key="filtro_sit",
                                      format_func=lambda o: f"{o} · {cont_st[o]}")
    c1, c2 = st.columns([5, 1], vertical_alignment="bottom")
    filtro_pac = c1.pills("Pacote", ["Todos"] + list(cont_pac), default="Todos", key="filtro_pac",
                          format_func=lambda o: f"{o} · {len(ats) if o == 'Todos' else cont_pac[o]}")
    c2.button("Limpar", icon=":material/filter_alt_off:", on_click=limpar_filtros, type="tertiary",
              help="Limpar busca e filtros")
filtro_pac = filtro_pac or "Todos"
filtro_sit = SITUACOES.get(filtro_sit or "Todas")

vis = []
termo = (busca or "").strip().upper()
for a in ats:
    nome = nome_de(a)
    if termo and termo not in nome.upper() and termo not in (a["chave_sisreg"] or "")             and termo not in (a["aih_planilha"] or ""):
        continue
    if filtro_pac != "Todos" and P.pacotes[a["pacote_id"]].curto != filtro_pac:
        continue
    if filtro_sit and a["status"] != filtro_sit:
        continue
    if so_pend and not pend.get(a["id"]):
        continue
    vis.append(a)

if not vis:
    mensagem("Nenhum paciente com esses filtros. Use <b>Limpar</b> para ver todos.")
    st.stop()

# ------------------------------------------------------------------ grupos por situação
GRUPOS = [  # situação, título, cor, botão, primário?, ícone do botão
    ("em_conferencia", "Em conferência", "var(--gx-amarelo)", "Continuar", True, "play_arrow"),
    ("com_pendencia", "Com pendência", "var(--gx-vermelho)", "Revisar", False, "rule"),
    ("nao_iniciado", "Não iniciados", "var(--cinza)", "Conferir", True, "fact_check"),
    ("conferido", "Conferidos", "var(--gx-verde)", "Abrir", False, "visibility"),
]
# Anterior/Próximo na página do paciente seguem esta mesma ordem.
ordem_tela = [a["id"] for s, *_ in GRUPOS for a in vis if a["status"] == s]

for situacao, titulo, cor, botao, primario, ic in GRUPOS:
    grupo = [a for a in vis if a["status"] == situacao]
    if not grupo:
        continue
    st.markdown(f'<div class="gx-grp"><span class="bol" style="background:{cor}"></span>{titulo}'
                f'<span class="ct">{len(grupo)}</span></div>', unsafe_allow_html=True)
    for a in grupo:
        with st.container(key=f"lin_{a['id']}"):
            c0, c1, c2, c3, c4 = st.columns([0.45, 4, 1.7, 1.3, 1.55], vertical_alignment="center")
            c0.markdown(f'<span class="gx-lin-n">{a["ordem"]}</span>', unsafe_allow_html=True)
            n_pend = pend.get(a["id"], 0)
            c1.markdown(f'<div class="gx-lin-nome">{html.escape(nome_de(a))}</div>'
                        f'<div class="gx-lin-sub">Chave {html.escape(a["chave_sisreg"] or "")} · AIH {html.escape(a["aih_planilha"] or "")}'
                        f'{f" · <b>{n_pend} sem decisão</b>" if n_pend else ""}</div>', unsafe_allow_html=True)
            c2.markdown(tag(P.pacotes[a["pacote_id"]].curto), unsafe_allow_html=True)
            c3.markdown(f'<div class="num" style="text-align:right">{brl(a["valor_cobrado"])}</div>',
                        unsafe_allow_html=True)
            if c4.button(botao, key=f"abrir_{a['id']}", type="primary" if primario else "secondary", width="stretch",
                         icon=f":material/{ic}:"):
                abrir(a["id"], ordem_tela)
