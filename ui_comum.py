"""Peças compartilhadas pelas telas: conexão, parâmetros, competência ativa e
o visual (inspirado no Padrão Digital de Governo / Design System gov.br).
"""
from __future__ import annotations

import html

import streamlit as st

from nucleo import banco, servico
from nucleo.parametros import brl, carregar

# Tokens do Design System gov.br
AZUL = "#1351B4"          # blue-warm-vivid-70 (primária)
AZUL_ESCURO = "#071D41"   # blue-warm-vivid-90
AZUL_CLARO = "#C5D4EB"    # blue-warm-20
CINZA_FUNDO = "#F8F8F8"
CINZA_BORDA = "#CCCCCC"
TEXTO = "#333333"
VERDE, AMARELO, VERMELHO, INFO = "#168821", "#FFCD07", "#E52207", "#155BCB"

ETAPAS = ["Competências", "Conferência", "Validação", "Fechamento"]

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Raleway:wght@400;500;600;700&display=swap');

html, body, [class*="st-"], .stMarkdown, button, input, textarea, select {{
    font-family: 'Rawline', 'Raleway', -apple-system, 'Segoe UI', sans-serif;
    font-variant-numeric: lining-nums tabular-nums;   /* algarismos alinhados para valores */
    font-feature-settings: "lnum" 1, "tnum" 1;
}}
/* ícones do Streamlit usam fonte própria: não pode herdar a Raleway */
[data-testid="stIconMaterial"], .material-symbols-rounded, span[class*="Icon"] {{
    font-family: 'Material Symbols Rounded' !important; font-variant-numeric: normal;
}}
.stApp {{ background: #FFFFFF; }}
[data-testid="stHeader"] {{ background: transparent; height: 0; }}
.block-container {{ padding-top: 1.2rem; max-width: 1400px; }}

/* ---------- barra superior ---------- */
.gx-topo {{
    display:flex; align-items:center; justify-content:space-between; gap:16px; flex-wrap:wrap;
    border-bottom:1px solid #E6E6E6; padding: 4px 0 14px 0; margin-bottom: 18px;
}}
.gx-marca {{ display:flex; align-items:center; gap:14px; }}
.gx-sigla {{ font-weight:700; color:{AZUL}; font-size:1.05rem; letter-spacing:.02em; }}
.gx-sep {{ width:1px; height:28px; background:{CINZA_BORDA}; }}
.gx-sistema {{ color:{TEXTO}; font-size:.95rem; }}
.gx-sistema b {{ font-weight:600; }}
.gx-contrato {{ font-size:.8rem; color:#555; text-align:right; line-height:1.35; }}

/* ---------- breadcrumb, título e etapas ---------- */
.gx-trilha {{ font-size:.8rem; color:#555; margin-bottom:6px; }}
.gx-trilha a, .gx-trilha span.at {{ color:{AZUL}; text-decoration:none; }}
.gx-titulo {{ font-size:1.75rem !important; font-weight:600; color:{AZUL_ESCURO}; margin:0 0 4px 0; line-height:1.2; }}
.gx-sub {{ color:#555; font-size:.92rem; margin-bottom:18px; max-width:900px; }}
.gx-etapas {{ display:flex; gap:0; margin: 4px 0 22px 0; flex-wrap:wrap; }}
.gx-etapa {{ display:flex; align-items:center; gap:8px; font-size:.82rem; color:#888; padding-right:18px; }}
.gx-etapa .n {{ width:24px; height:24px; border-radius:50%; border:2px solid {CINZA_BORDA}; display:flex;
               align-items:center; justify-content:center; font-weight:600; font-size:.75rem; background:#fff; }}
.gx-etapa .l {{ width:36px; height:2px; background:{CINZA_BORDA}; margin-left:10px; }}
.gx-etapa.feita {{ color:{TEXTO}; }}
.gx-etapa.feita .n {{ border-color:{AZUL}; color:{AZUL}; }}
.gx-etapa.feita .l {{ background:{AZUL}; }}
.gx-etapa.atual {{ color:{AZUL}; font-weight:600; }}
.gx-etapa.atual .n {{ background:{AZUL}; border-color:{AZUL}; color:#fff; }}

/* ---------- cards de indicador ---------- */
.gx-cards {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(160px, 1fr)); gap:12px; margin: 4px 0 18px 0; }}
.gx-card {{ background:#fff; border:1px solid #E0E0E0; border-radius:4px; padding:12px 14px;
           box-shadow:0 1px 3px rgba(0,0,0,.08); border-top:3px solid {AZUL}; }}
.gx-card .r {{ font-size:.72rem; text-transform:uppercase; letter-spacing:.04em; color:#666; font-weight:600; }}
.gx-card .v {{ font-size:1.15rem; font-weight:600; color:{AZUL_ESCURO}; margin-top:4px; white-space:nowrap; }}
.gx-card .d {{ font-size:.75rem; color:#666; margin-top:2px; }}
.gx-card.ok {{ border-top-color:{VERDE}; }}
.gx-card.alerta {{ border-top-color:{AMARELO}; }}
.gx-card.erro {{ border-top-color:{VERMELHO}; }}
.gx-card.neutro {{ border-top-color:#888; }}

/* ---------- mensagens (DS: faixa lateral) ---------- */
.gx-msg {{ border-left:6px solid {INFO}; background:#D4E5FF; padding:12px 16px; border-radius:4px;
          margin: 6px 0 14px 0; color:{TEXTO}; font-size:.92rem; }}
.gx-msg.sucesso {{ border-color:{VERDE}; background:#E3F5E1; }}
.gx-msg.alerta {{ border-color:{AMARELO}; background:#FFF5C2; }}
.gx-msg.erro {{ border-color:{VERMELHO}; background:#FDE0DB; }}
.gx-msg b {{ font-weight:600; }}
.gx-msg ul {{ margin:6px 0 0 18px; padding:0; }}
[data-testid="stAlert"] > div {{ border-radius:4px; border-left:6px solid {INFO}; }}

/* ---------- etiquetas ---------- */
.gx-tag {{ display:inline-block; padding:2px 10px; border-radius:100em; font-size:.72rem; font-weight:600;
          background:{AZUL_CLARO}; color:{AZUL_ESCURO}; margin-right:6px; vertical-align:middle; }}
.gx-tag.ok {{ background:#E3F5E1; color:#0C5413; }}
.gx-tag.alerta {{ background:#FFF5C2; color:#6E5600; }}
.gx-tag.erro {{ background:#FDE0DB; color:#8B1A0E; }}
.gx-tag.neutro {{ background:#EDEDED; color:#555; }}

.gx-secao {{ font-size:1.15rem; font-weight:600; color:{AZUL_ESCURO}; margin:22px 0 8px 0;
            padding-bottom:6px; border-bottom:1px solid #E6E6E6; }}
.gx-faixa {{ background:#FFF5C2; border-left:6px solid {AMARELO}; padding:8px 12px; font-weight:600;
            font-size:.85rem; color:{TEXTO}; margin-top:12px; }}
.gx-paciente {{ font-size:1.25rem; font-weight:600; color:{AZUL_ESCURO}; margin:0; }}
.gx-paciente-sub {{ font-size:.85rem; color:#555; margin-top:4px; }}

/* ---------- linhas do checklist (formulário, não planilha) ---------- */
.gx-col {{ font-size:.7rem; text-transform:uppercase; letter-spacing:.05em; color:#666; font-weight:600; }}
.gx-doc {{ font-size:.92rem; font-weight:500; color:{TEXTO}; line-height:1.3; }}
.gx-doc-sub {{ font-size:.78rem; color:#666; margin-top:1px; }}
.gx-div {{ height:1px; background:#EDEDED; margin:2px 0 6px 0; }}
.gx-grupo {{ font-size:.95rem; font-weight:600; color:{AZUL_ESCURO}; margin:6px 0 10px 0; }}

:root {{ --gx-vermelho:{VERMELHO}; --gx-amarelo:{AMARELO}; --gx-verde:{VERDE}; --gx-azul:{AZUL}; }}
.num {{ font-weight:600; color:{AZUL_ESCURO}; }}

/* ---------- cálculo do paciente como extrato ---------- */
.gx-ext {{ border:1px solid #E0E0E0; border-radius:4px; padding:4px 22px 16px; background:#fff; }}
.gx-it {{ display:grid; grid-template-columns:26px 1fr 210px 140px; gap:14px; align-items:center;
          padding:12px 0; border-bottom:1px solid #EFEFEF; }}
.gx-it .d {{ font-weight:500; font-size:.92rem; }}
.gx-it .s {{ font-size:.78rem; color:#666; margin-top:2px; }}
.gx-it .q {{ font-size:.82rem; color:#666; }}
.gx-it .q b {{ color:{TEXTO}; }}
.gx-it .v {{ text-align:right; }}
.gx-glosa {{ color:{VERMELHO}; font-weight:600; }}
.gx-glosa-p {{ color:{VERMELHO}; font-weight:600; font-size:.78rem; }}
.gx-tots {{ margin-top:10px; }}
.gx-tot {{ display:flex; justify-content:space-between; padding:6px 0; font-size:.92rem; }}
.gx-tot.f {{ border-top:2px solid {AZUL_ESCURO}; margin-top:8px; padding-top:12px; font-size:1.08rem;
             font-weight:700; color:{AZUL_ESCURO}; }}
.gx-ap {{ display:grid; grid-template-columns:1fr auto auto; gap:14px; align-items:center;
          border-left:5px solid var(--c); background:#FAFAFA; padding:11px 16px; border-radius:4px; margin-top:8px;
          font-size:.9rem; }}
.gx-ap .msg {{ margin-top:2px; }}
.gx-ef {{ font-size:.75rem; color:#666; margin-left:6px; }}
.gx-ap .cl {{ font-size:.76rem; color:#666; margin-top:2px; }}
.gx-rg {{ font-weight:700; font-size:.75rem; background:{AZUL_ESCURO}; color:#fff; border-radius:4px; padding:3px 8px; }}

/* ---------- lista de pacientes agrupada ---------- */
.st-key-gx_prox {{ border:1px solid #9DB6E0; background:#F3F7FD; border-radius:4px; padding:16px 22px; }}
.gx-prox-t {{ font-size:.75rem; text-transform:uppercase; letter-spacing:.05em; color:{AZUL}; font-weight:700; }}
.gx-prox-n {{ font-size:1.2rem; font-weight:600; color:{AZUL_ESCURO}; margin:2px 0; }}
.gx-grp {{ display:flex; align-items:center; gap:10px; margin:22px 0 2px; font-weight:600; color:{AZUL_ESCURO};
           font-size:1rem; }}
.gx-grp .bol {{ width:10px; height:10px; border-radius:50%; }}
.gx-grp .ct {{ font-size:.75rem; background:#EDEDED; border-radius:100em; padding:1px 9px; color:#555; font-weight:600; }}
div[class*="st-key-lin_"] {{ border-bottom:1px solid #EDEDED; padding:4px 0 6px 0; }}
.gx-lin-n {{ color:#888; font-size:.85rem; }}
.gx-lin-nome {{ font-weight:500; font-size:.95rem; color:{TEXTO}; }}
.gx-lin-sub {{ font-size:.8rem; color:#666; }}
.gx-lin-sub b {{ color:#8B6B00; }}

/* ---------- botões (DS: pílula, 40px) ---------- */
.stButton button, .stDownloadButton button, [data-testid="stFormSubmitButton"] button,
[data-testid^="stBaseButton-primary"], [data-testid^="stBaseButton-secondary"] {{
    border-radius:100em !important; min-height:40px; padding:0 22px; font-weight:600;
    font-size:.92rem; transition: background .15s, box-shadow .15s;
}}
button[kind="primary"], button[kind="primaryFormSubmit"], [data-testid^="stBaseButton-primary"] {{
    background:{AZUL} !important; border:1px solid {AZUL} !important; color:#fff !important;
}}
button[kind="primary"]:hover, button[kind="primaryFormSubmit"]:hover {{
    background:#0C326F !important; border-color:#0C326F !important;
}}
button[kind="secondary"], button[kind="secondaryFormSubmit"], [data-testid^="stBaseButton-secondary"] {{
    background:#fff !important; border:1px solid {AZUL} !important; color:{AZUL} !important;
}}
button[kind="secondary"]:hover, button[kind="secondaryFormSubmit"]:hover {{
    background:#DBE8FB !important;
}}
button[kind="tertiary"] {{ color:{AZUL} !important; font-weight:600; }}
button:disabled {{ opacity:.45; }}

/* ---------- campos ---------- */
[data-baseweb="input"], [data-baseweb="select"] > div, [data-baseweb="textarea"] {{
    border-radius:4px !important; border-color:#888 !important; background:#fff !important;
}}
[data-testid="stWidgetLabel"] p {{ font-weight:600; font-size:.85rem; color:{TEXTO}; }}

/* ---------- abas ---------- */
[data-baseweb="tab-list"] {{ gap: 4px; border-bottom:1px solid {CINZA_BORDA}; }}
[data-baseweb="tab"] {{ font-weight:600; color:#555; padding: 8px 14px; }}
[data-baseweb="tab"][aria-selected="true"] {{ color:{AZUL}; }}
[data-baseweb="tab-highlight"] {{ background:{AZUL}; height:3px; }}

/* ---------- expansores e formulários ---------- */
[data-testid="stExpander"] details {{ border:1px solid #E0E0E0; border-radius:4px; background:#fff; }}
[data-testid="stExpander"] summary {{ font-weight:500; }}
[data-testid="stExpander"] summary:hover {{ color:{AZUL}; }}
[data-testid="stForm"] {{ border:1px solid #E0E0E0; border-radius:4px; background:#fff; }}
[data-testid="stDataFrame"], [data-testid="stDataEditor"] {{ border-radius:4px; }}

/* ---------- menu lateral ---------- */
[data-testid="stSidebar"] {{ background:{CINZA_FUNDO}; border-right:1px solid #E6E6E6; }}
[data-testid="stSidebarNav"] a {{ border-radius:0; border-left:4px solid transparent; padding-left:12px; }}
[data-testid="stSidebarNav"] a span {{ font-weight:500; color:{TEXTO}; }}
[data-testid="stSidebarNav"] a[aria-current="page"] {{ background:#fff; border-left-color:{AZUL}; }}
[data-testid="stSidebarNav"] a[aria-current="page"] span {{ color:{AZUL}; font-weight:600; }}
.gx-lateral-tit {{ font-size:.72rem; text-transform:uppercase; letter-spacing:.06em; color:#666; font-weight:600;
                  margin: 6px 0 2px 0; }}
.gx-lateral-txt {{ font-size:.85rem; color:{TEXTO}; line-height:1.4; }}
</style>
"""


def aplicar_estilo() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def _e(t) -> str:
    return html.escape(str(t)) if t is not None else ""


def topo(contrato: str = "055041/2025") -> None:
    st.markdown(f"""
<div class="gx-topo">
  <div class="gx-marca">
    <span class="gx-sigla">SES/DF</span><span class="gx-sep"></span>
    <span class="gx-sistema"><b>Sistema de Apoio à Fiscalização</b> · Contratos de cirurgia eletiva</span>
  </div>
  <div class="gx-contrato">Contrato {_e(contrato)} · Hospital HUEB<br>Edital de Credenciamento nº 07/2025</div>
</div>""", unsafe_allow_html=True)


def cabecalho(etapa: int, titulo: str, subtitulo: str = "", trilha: list[str] | None = None) -> None:
    """Trilha, indicador de etapas (1–4), título e subtítulo da tela.

    trilha: os últimos níveis da trilha (padrão: o nome da etapa); o último fica destacado.
    """
    niveis = ["Início", "Fiscalização"] + (trilha or [ETAPAS[etapa - 1]])
    trilha_html = " &nbsp;/&nbsp; ".join(_e(n) for n in niveis[:-1]) + \
        f' &nbsp;/&nbsp; <span class="at">{_e(niveis[-1])}</span>'
    passos = []
    for i, nome in enumerate(ETAPAS, start=1):
        cls = "atual" if i == etapa else ("feita" if i < etapa else "")
        linha = '<span class="l"></span>' if i < len(ETAPAS) else ""
        passos.append(f'<div class="gx-etapa {cls}"><span class="n">{i}</span>{nome}{linha}</div>')
    st.markdown(f"""
<div class="gx-trilha">{trilha_html}</div>
<div class="gx-etapas">{''.join(passos)}</div>
<div class="gx-titulo">{_e(titulo)}</div>
<div class="gx-sub">{_e(subtitulo)}</div>""", unsafe_allow_html=True)


def cartoes(itens: list[tuple]) -> None:
    """itens: (rótulo, valor[, detalhe[, estado]]) — estado: ok, alerta, erro, neutro."""
    partes = []
    for it in itens:
        rot, val = it[0], it[1]
        det = it[2] if len(it) > 2 else ""
        est = it[3] if len(it) > 3 else ""
        partes.append(f'<div class="gx-card {est}"><div class="r">{_e(rot)}</div><div class="v">{_e(val)}</div>'
                      f'{f"<div class=d>{_e(det)}</div>" if det else ""}</div>')
    st.markdown(f'<div class="gx-cards">{"".join(partes)}</div>', unsafe_allow_html=True)


TAGS_PERMITIDAS = ("<b>", "</b>", "<br>")


def _seguro(texto: str) -> str:
    """Escapa tudo e devolve só as marcações que o próprio sistema usa (plano B5).
    Nome, chave, AIH ou motivo digitado nunca viram HTML."""
    out = html.escape(str(texto), quote=False)
    for t in TAGS_PERMITIDAS:
        out = out.replace(html.escape(t, quote=False), t)
    return out


def mensagem(texto: str, tipo: str = "info", itens: list[str] | None = None) -> None:
    """Mensagem no padrão do DS. 'texto' aceita só <b> e <br>; itens viram lista."""
    lista = f"<ul>{''.join(f'<li>{_e(i)}</li>' for i in itens)}</ul>" if itens else ""
    st.markdown(f'<div class="gx-msg {tipo}">{_seguro(texto)}{lista}</div>', unsafe_allow_html=True)


def aviso_fechada(comp: dict) -> bool:
    """Mostra o aviso de competência fechada. Devolve True se estiver fechada (para travar os botões)."""
    if comp and comp.get("status") == "fechada":
        mensagem(f"<b>Competência {_e(comp['rotulo'])} fechada.</b> Só consulta: para alterar, reabra-a na etapa "
                 "Fechamento (a reabertura pede justificativa).", "alerta")
        return True
    return False


def secao(titulo: str) -> None:
    st.markdown(f'<div class="gx-secao">{_e(titulo)}</div>', unsafe_allow_html=True)


def tag(texto: str, tipo: str = "") -> str:
    return f'<span class="gx-tag {tipo}">{_e(texto)}</span>'


CHAVE_CONEXAO = "_conexao_banco"


def conexao():
    """Uma conexão por sessão do navegador (plano M9).

    Antes era uma só para todas as sessões (cache_resource), dividida entre threads.
    Se o código mudou de versão de esquema enquanto a sessão estava aberta, aplica a migração.
    """
    conn = st.session_state.get(CHAVE_CONEXAO)
    if conn is None:
        params()   # garante os parâmetros sincronizados no banco
        conn = banco.conectar()
        st.session_state[CHAVE_CONEXAO] = conn
    elif conn.execute("PRAGMA user_version").fetchone()[0] < banco.VERSAO_ATUAL:
        banco.migrar(conn)
    return conn


@st.cache_resource
def params():
    """Lê os YAML e espelha no banco uma vez por processo (conexão própria, fechada em seguida)."""
    p = carregar()
    conn = banco.conectar()
    try:
        banco.sincronizar_parametros(conn, p)
    finally:
        conn.close()
    return p


def competencia_ativa(obrigatoria: bool = True) -> dict | None:
    """Seletor de competência na barra lateral; guarda a escolha na sessão."""
    conn = conexao()
    comps = banco.linhas(conn, "SELECT * FROM competencia ORDER BY ano DESC, mes DESC, id DESC")
    if not comps:
        if obrigatoria:
            mensagem("Nenhuma competência importada. Acesse <b>Competências</b> e importe a planilha de entrada.")
            st.stop()
        return None
    ids = [c["id"] for c in comps]
    atual = st.session_state.get("comp_id")
    if atual not in ids:
        atual = ids[0]
    status = {"aberta": "aberta", "em_analise": "em análise", "fechada": "fechada"}
    rot = {c["id"]: f"{c['rotulo']}  ·  {status.get(c['status'], c['status'])}" for c in comps}
    escolha = st.sidebar.selectbox("Competência em análise", ids, index=ids.index(atual), format_func=rot.get)
    st.session_state["comp_id"] = escolha
    return servico.competencia(conn, escolha)


__all__ = ["aviso_fechada", "conexao", "params", "competencia_ativa", "brl", "aplicar_estilo", "topo", "cabecalho", "cartoes",
           "mensagem", "secao", "tag"]
