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
from ui_comum import aviso_fechada, brl, cabecalho, competencia_ativa, conexao, mensagem, params

conn, P = conexao(), params()
comp = competencia_ativa()
cid = comp["id"]
ats = servico.atendimentos(conn, cid)
PACIENTE = "paginas/paciente.py"

feitos = sum(1 for a in ats if a["status"] in ("conferido", "com_pendencia"))
cabecalho(2, "Conferência", "Escolha um paciente para conferir os documentos com o prontuário ao lado. "
                            f"{feitos} de {len(ats)} conferidos.")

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
        c1, c2 = st.columns([4, 1.3], vertical_alignment="center")
        c1.markdown(
            f'<div class="gx-prox-t">{"Continuar de onde parou" if proximo["status"] == "em_conferencia" else "Próximo a conferir"}</div>'
            f'<div class="gx-prox-n">{proximo["ordem"]}. {html.escape(nome_de(proximo))}</div>'
            f'<div class="gx-lin-sub">{pac_p.nome} · chave {html.escape(proximo["chave_sisreg"] or "")} · cobrado '
            f'{brl(proximo["valor_cobrado"])} · {n_docs} documentos no checklist</div>', unsafe_allow_html=True)
        rotulo = "Continuar conferência" if proximo["status"] == "em_conferencia" else "Começar conferência"
        if c2.button(rotulo, type="primary", width="stretch", key="btn_prox"):
            abrir(proximo["id"], [a["id"] for a in ats])
else:
    mensagem("<b>Todos os pacientes já foram conferidos.</b> Siga para a etapa Validação.", "sucesso")

# ------------------------------------------------------------------ busca e filtros
busca = st.text_input("Buscar por nome, chave SISREG ou AIH", key="busca_pac", placeholder="Ex.: SILVA ou 4512...",
                      label_visibility="collapsed")
cont_pac = {p.id: sum(1 for a in ats if a["pacote_id"] == p.id) for p in P.pacotes.values()}
opcoes = ["Todos"] + [p.nome for p in P.pacotes.values()]
c1, c2 = st.columns([4, 1.4], vertical_alignment="center")
filtro_pac = c1.pills("Pacote", opcoes, default="Todos", key="filtro_pac", label_visibility="collapsed",
                      format_func=lambda o: f"{o}  {len(ats) if o == 'Todos' else cont_pac[next(p.id for p in P.pacotes.values() if p.nome == o)]}")
so_pend = c2.toggle("Só com apontamentos sem decisão", key="filtro_pend")
filtro_pac = filtro_pac or "Todos"

vis = []
termo = (busca or "").strip().upper()
for a in ats:
    nome = nome_de(a)
    if termo and termo not in nome.upper() and termo not in (a["chave_sisreg"] or "") \
            and termo not in (a["aih_planilha"] or ""):
        continue
    if filtro_pac != "Todos" and P.pacotes[a["pacote_id"]].nome != filtro_pac:
        continue
    if so_pend and not pend.get(a["id"]):
        continue
    vis.append(a)

if not vis:
    mensagem("Nenhum paciente com esses filtros.")
    st.stop()

# ------------------------------------------------------------------ grupos por situação
GRUPOS = [  # situação, título, cor, botão, primário?
    ("em_conferencia", "Em conferência", "var(--gx-amarelo)", "Continuar", True),
    ("com_pendencia", "Com pendência", "var(--gx-vermelho)", "Revisar", False),
    ("nao_iniciado", "Não iniciados", "#BBBBBB", "Conferir", True),
    ("conferido", "Conferidos", "var(--gx-verde)", "Abrir", False),
]
# Anterior/Próximo na página do paciente seguem esta mesma ordem.
ordem_tela = [a["id"] for s, *_ in GRUPOS for a in vis if a["status"] == s]

for situacao, titulo, cor, botao, primario in GRUPOS:
    grupo = [a for a in vis if a["status"] == situacao]
    if not grupo:
        continue
    st.markdown(f'<div class="gx-grp"><span class="bol" style="background:{cor}"></span>{titulo}'
                f'<span class="ct">{len(grupo)}</span></div>', unsafe_allow_html=True)
    for a in grupo:
        with st.container(key=f"lin_{a['id']}"):
            c0, c1, c2, c3, c4 = st.columns([0.35, 4, 2.2, 1.3, 1.2], vertical_alignment="center")
            c0.markdown(f'<span class="gx-lin-n">{a["ordem"]}</span>', unsafe_allow_html=True)
            n_pend = pend.get(a["id"], 0)
            c1.markdown(f'<div class="gx-lin-nome">{html.escape(nome_de(a))}</div>'
                        f'<div class="gx-lin-sub">Chave {html.escape(a["chave_sisreg"] or "")} · AIH {html.escape(a["aih_planilha"] or "")}'
                        f'{f" · <b>{n_pend} sem decisão</b>" if n_pend else ""}</div>', unsafe_allow_html=True)
            c2.markdown(f'<span class="gx-lin-sub">{P.pacotes[a["pacote_id"]].nome}</span>', unsafe_allow_html=True)
            c3.markdown(f'<div class="num" style="text-align:right">{brl(a["valor_cobrado"])}</div>',
                        unsafe_allow_html=True)
            if c4.button(botao, key=f"abrir_{a['id']}", type="primary" if primario else "secondary", width="stretch"):
                abrir(a["id"], ordem_tela)
