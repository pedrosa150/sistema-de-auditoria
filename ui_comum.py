"""Peças compartilhadas pelas telas: conexão, parâmetros, competência ativa e o visual.

Visual: branco e roxo com efeito de vidro (inspirado no "Liquid Glass" do iOS).
O roxo é a cor do sistema; verde, amarelo e vermelho ficam só para situação
(conferido, pendente, glosa), para nunca se confundirem com a marca.
"""
from __future__ import annotations

import html

import streamlit as st

from nucleo import banco, servico
from nucleo.parametros import brl, carregar

# Paleta (os mesmos valores estão como variáveis CSS em :root)
ROXO = "#7C3AED"
ROXO_ESCURO = "#2E1065"
VERDE, AMARELO, VERMELHO = "#16A34A", "#EAB308", "#DC2626"

# Etapas do fluxo: (nome, página, ícone Material)
ETAPAS = [
    ("Competências", "paginas/competencias.py", "folder_open"),
    ("Conferência", "paginas/conferencia.py", "fact_check"),
    ("Validação", "paginas/validacao.py", "gavel"),
    ("Fechamento", "paginas/fechamento.py", "task_alt"),
]

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

:root {
  --roxo-50:#F7F4FF; --roxo-100:#EDE7FF; --roxo-200:#DDD3FF; --roxo-300:#C4B5FD; --roxo-400:#A78BFA;
  --roxo-500:#8B5CF6; --roxo-600:#7C3AED; --roxo-700:#6D28D9; --roxo-900:#2E1065;
  --texto:#1F1B2E; --sub:#6B6680; --linha:rgba(76,29,149,.10);
  --verde:#16A34A; --amarelo:#EAB308; --vermelho:#DC2626;
  --gx-verde:#16A34A; --gx-amarelo:#EAB308; --gx-vermelho:#DC2626; --gx-azul:#7C3AED;
  --vidro: rgba(255,255,255,.62); --vidro-forte: rgba(255,255,255,.80);
  --borda-vidro: rgba(255,255,255,.75);
  --sombra: 0 1px 0 rgba(255,255,255,.9) inset, 0 12px 32px -14px rgba(76,29,149,.28), 0 2px 6px -2px rgba(76,29,149,.08);
  --raio: 20px; --raio-m: 14px;
}

html, body, [class*="st-"], .stMarkdown, button, input, textarea, select {
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Inter", "Segoe UI", sans-serif;
  font-variant-numeric: lining-nums tabular-nums; font-feature-settings: "lnum" 1, "tnum" 1;
  letter-spacing: -0.005em;
}
[data-testid="stIconMaterial"], [data-testid$="Icon"], span[translate="no"][aria-hidden="true"],
.material-symbols-rounded, span[class*="Icon"], .gx-ic {
  font-family: 'Material Symbols Rounded' !important; font-variant-numeric: normal; letter-spacing: normal;
}
.gx-ic { font-weight: normal; font-style: normal; line-height: 1; display: inline-block; white-space: nowrap;
  -webkit-font-smoothing: antialiased; font-feature-settings: 'liga'; vertical-align: middle; }

/* ---------- fundo: manchas lilás suaves, fixas, para o vidro ter o que desfocar ---------- */
.stApp {
  background:
    radial-gradient(900px 520px at 8% -8%, rgba(196,181,253,.55), transparent 60%),
    radial-gradient(760px 520px at 102% 4%, rgba(221,214,254,.75), transparent 58%),
    radial-gradient(820px 620px at 60% 112%, rgba(237,231,255,.9), transparent 62%),
    linear-gradient(180deg, #FBFAFF 0%, #F6F3FF 100%);
  background-attachment: fixed;
  color: var(--texto);
}
[data-testid="stHeader"] { background: transparent; height: 0; }
.block-container { padding-top: 1.1rem; max-width: 1320px; }

/* ---------- vidro ---------- */
.gx-vidro, [data-testid="stExpander"] details, [data-testid="stForm"],
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) {
  background: var(--vidro) !important; -webkit-backdrop-filter: blur(22px) saturate(180%);
  backdrop-filter: blur(22px) saturate(180%);
  border: 1px solid var(--borda-vidro) !important; border-radius: var(--raio) !important; box-shadow: var(--sombra);
}

/* ---------- barra superior ---------- */
.gx-topo { display:flex; align-items:center; justify-content:space-between; gap:16px; flex-wrap:wrap;
  padding: 12px 18px; margin-bottom: 18px; }
.gx-marca { display:flex; align-items:center; gap:12px; }
.gx-logo { width:40px; height:40px; border-radius:12px; display:flex; align-items:center; justify-content:center;
  background: linear-gradient(145deg, var(--roxo-500), var(--roxo-700)); color:#fff;
  box-shadow: 0 6px 16px -6px rgba(109,40,217,.7), inset 0 1px 0 rgba(255,255,255,.35); }
.gx-logo .gx-ic { font-size: 22px; }
.gx-nome { font-weight: 700; font-size: 1.02rem; color: var(--roxo-900); line-height: 1.15; }
.gx-nome small { display:block; font-weight: 500; font-size: .78rem; color: var(--sub); }
.gx-chips { display:flex; gap:8px; flex-wrap:wrap; }
.gx-chip { display:inline-flex; align-items:center; gap:6px; padding:6px 12px; border-radius:100em; font-size:.78rem;
  font-weight:600; color: var(--roxo-700); background: rgba(237,231,255,.75); border: 1px solid rgba(255,255,255,.8); }
.gx-chip .gx-ic { font-size: 16px; }

/* ---------- etapas (clicáveis) ---------- */
.st-key-gx_etapas { margin: 0 0 10px 0; }
.st-key-gx_etapas [data-testid="stPageLink"] a, .gx-etapa-atual {
  border-radius: 100em !important; padding: 7px 14px !important; justify-content: center;
  background: rgba(255,255,255,.55); border: 1px solid rgba(255,255,255,.8); }
.st-key-gx_etapas [data-testid="stPageLink"] a:hover { background: var(--roxo-100); }
.st-key-gx_etapas [data-testid="stPageLink"] a span { color: var(--sub) !important; font-weight: 600; font-size: .86rem; }
.gx-etapa-atual { display:flex; align-items:center; gap:8px; font-weight:700; font-size:.86rem; color:#fff;
  background: linear-gradient(145deg, var(--roxo-500), var(--roxo-700)); border-color: transparent;
  box-shadow: 0 8px 18px -8px rgba(109,40,217,.8), inset 0 1px 0 rgba(255,255,255,.3); min-height: 40px; }
.gx-etapa-atual .gx-ic { font-size: 18px; }

/* ---------- títulos ---------- */
.gx-trilha { font-size:.8rem; color: var(--sub); margin: 2px 0 2px 2px; }
.gx-trilha b { color: var(--roxo-700); font-weight: 600; }
.gx-titulo { display:flex; align-items:center; gap:12px; font-size:1.7rem !important; font-weight:700;
  color: var(--roxo-900); margin: 6px 0 2px 0; line-height:1.2; letter-spacing: -0.02em; }
.gx-titulo .gx-ic { font-size: 30px; color: var(--roxo-600); }
.gx-sub { color: var(--sub); font-size:.93rem; margin-bottom: 16px; max-width: 920px; }

/* ---------- cartões de indicador ---------- */
.gx-cards { display:grid; grid-template-columns: repeat(auto-fit, minmax(165px, 1fr)); gap:14px; margin: 4px 0 18px; }
.gx-card { padding: 14px 16px; position: relative; overflow: hidden; }
.gx-card .topo-card { display:flex; align-items:center; justify-content:space-between; gap: 8px; }
.gx-card .r { font-size:.74rem; text-transform:uppercase; letter-spacing:.05em; color: var(--sub); font-weight:700; }
.gx-card .ic { width:32px; height:32px; border-radius:10px; display:flex; align-items:center; justify-content:center;
  background: var(--roxo-100); color: var(--roxo-700); }
.gx-card .ic .gx-ic { font-size: 19px; }
.gx-card .v { font-size:1.28rem; font-weight:700; color: var(--roxo-900); margin-top:8px; white-space:nowrap; }
.gx-card .d { font-size:.77rem; color: var(--sub); margin-top:2px; }
.gx-card::before { content:""; position:absolute; left:0; top:14px; bottom:14px; width:4px; border-radius:0 4px 4px 0;
  background: var(--roxo-300); }
.gx-card.ok::before { background: var(--verde); }  .gx-card.ok .ic { background:#DCFCE7; color:#15803D; }
.gx-card.alerta::before { background: var(--amarelo); } .gx-card.alerta .ic { background:#FEF9C3; color:#A16207; }
.gx-card.erro::before { background: var(--vermelho); } .gx-card.erro .ic { background:#FEE2E2; color:#B91C1C; }
.gx-card.neutro::before { background: #CBD5E1; } .gx-card.neutro .ic { background:#F1F5F9; color:#475569; }

/* ---------- mensagens ---------- */
.gx-msg { display:flex; gap:12px; align-items:flex-start; padding: 12px 16px; margin: 6px 0 14px; font-size:.92rem;
  color: var(--texto); border-radius: var(--raio-m); border: 1px solid rgba(255,255,255,.8);
  background: rgba(237,231,255,.70); -webkit-backdrop-filter: blur(16px); backdrop-filter: blur(16px);
  box-shadow: 0 8px 22px -14px rgba(76,29,149,.35); }
.gx-msg > .gx-ic { font-size: 22px; color: var(--roxo-600); margin-top: 1px; }
.gx-msg.sucesso { background: rgba(220,252,231,.78); } .gx-msg.sucesso > .gx-ic { color: #15803D; }
.gx-msg.alerta { background: rgba(254,249,195,.80); } .gx-msg.alerta > .gx-ic { color: #A16207; }
.gx-msg.erro { background: rgba(254,226,226,.82); } .gx-msg.erro > .gx-ic { color: #B91C1C; }
.gx-msg b { font-weight: 700; }
.gx-msg ul { margin: 6px 0 0 18px; padding: 0; }
[data-testid="stAlert"] > div { border-radius: var(--raio-m); }

/* ---------- etiquetas ---------- */
.gx-tag { display:inline-flex; align-items:center; gap:4px; padding:3px 10px; border-radius:100em; font-size:.74rem;
  font-weight:700; background: var(--roxo-100); color: var(--roxo-700); margin-right:6px; vertical-align: middle; }
.gx-tag.ok { background:#DCFCE7; color:#166534; } .gx-tag.alerta { background:#FEF9C3; color:#854D0E; }
.gx-tag.erro { background:#FEE2E2; color:#991B1B; } .gx-tag.neutro { background:#F1F5F9; color:#475569; }

.gx-secao { display:flex; align-items:center; gap:10px; font-size:1.1rem; font-weight:700; color: var(--roxo-900);
  margin: 24px 0 10px; }
.gx-secao .gx-ic { font-size: 22px; color: var(--roxo-600); }
.gx-faixa { padding: 9px 14px; font-weight:700; font-size:.85rem; color: var(--roxo-900); margin-top: 14px;
  border-radius: 12px 12px 0 0; background: rgba(221,214,254,.75); }
.gx-paciente { font-size:1.25rem; font-weight:700; color: var(--roxo-900); margin:0; }
.gx-paciente-sub { font-size:.86rem; color: var(--sub); margin-top: 4px; display:flex; flex-wrap:wrap; gap:6px 4px;
  align-items:center; }
.num { font-weight: 700; color: var(--roxo-900); }

/* ---------- botões (pílula; primário em roxo com brilho de vidro) ---------- */
.stButton button, .stDownloadButton button, [data-testid="stFormSubmitButton"] button, [data-testid="stPopover"] button {
  border-radius: 100em !important; min-height: 42px; padding: 0 20px; font-weight: 600; font-size: .9rem;
  transition: transform .08s ease, box-shadow .15s ease, background .15s ease; }
.stButton button:active, .stDownloadButton button:active { transform: scale(.98); }
button[kind="primary"], button[kind="primaryFormSubmit"], [data-testid^="stBaseButton-primary"] {
  background: linear-gradient(160deg, #9F7AEA 0%, var(--roxo-600) 45%, var(--roxo-700) 100%) !important;
  border: 1px solid rgba(255,255,255,.25) !important; color: #fff !important;
  box-shadow: 0 10px 22px -10px rgba(109,40,217,.75), inset 0 1px 0 rgba(255,255,255,.35) !important; }
button[kind="primary"]:hover, [data-testid^="stBaseButton-primary"]:hover { filter: brightness(1.06); }
button[kind="secondary"], button[kind="secondaryFormSubmit"], [data-testid^="stBaseButton-secondary"] {
  background: rgba(255,255,255,.72) !important; color: var(--roxo-700) !important;
  border: 1px solid rgba(124,58,237,.22) !important; -webkit-backdrop-filter: blur(12px); backdrop-filter: blur(12px);
  box-shadow: 0 6px 16px -10px rgba(76,29,149,.35), inset 0 1px 0 rgba(255,255,255,.9) !important; }
button[kind="secondary"]:hover, [data-testid^="stBaseButton-secondary"]:hover { background: var(--roxo-100) !important; }
button[kind="tertiary"], [data-testid^="stBaseButton-tertiary"] { color: var(--roxo-700) !important; font-weight: 600; }
button:disabled { opacity: .45; filter: grayscale(.3); box-shadow: none !important; }

/* links de página (voltar, ir para…) como pílulas de vidro */
[data-testid="stPageLink"] a { border-radius: 100em; padding: 6px 14px; background: rgba(255,255,255,.6);
  border: 1px solid rgba(124,58,237,.18); }
[data-testid="stPageLink"] a span { color: var(--roxo-700) !important; font-weight: 600; }
[data-testid="stPageLink"] a:hover { background: var(--roxo-100); }

/* ---------- campos ---------- */
[data-baseweb="input"], [data-baseweb="select"] > div, [data-baseweb="textarea"], [data-baseweb="base-input"] {
  border-radius: 12px !important; background: rgba(255,255,255,.85) !important; border-color: rgba(124,58,237,.18) !important; }
[data-baseweb="input"]:focus-within, [data-baseweb="select"] > div:focus-within { border-color: var(--roxo-500) !important;
  box-shadow: 0 0 0 3px rgba(139,92,246,.18); }
[data-testid="stWidgetLabel"] p { font-weight: 600; font-size: .84rem; color: var(--texto); }
[data-testid="stFileUploaderDropzone"] { border-radius: var(--raio-m); background: rgba(255,255,255,.6);
  border: 1.5px dashed rgba(124,58,237,.35); }
/* área de upload em português (o Streamlit escreve em inglês) */
[data-testid="stFileUploaderDropzoneInstructions"] small, [data-testid="stFileUploaderDropzoneInstructions"] span { display: none; }
[data-testid="stFileUploaderDropzoneInstructions"]::after { content: "Arraste a planilha (.xlsx) para cá ou clique em Escolher arquivo";
  font-size: .86rem; color: var(--sub); }
[data-testid="stFileUploaderDropzone"] button { font-size: 0 !important; }
[data-testid="stFileUploaderDropzone"] button::after { content: "Escolher arquivo"; font-size: .9rem; }

/* ---------- abas no estilo "segmented control" do iOS ---------- */
[data-baseweb="tab-list"] { gap: 4px; background: rgba(118,108,160,.12); padding: 4px; border-radius: 14px;
  border: none; width: fit-content; }
[data-baseweb="tab"] { font-weight: 600; color: var(--sub); padding: 7px 16px; border-radius: 10px; height: auto; }
[data-baseweb="tab"][aria-selected="true"] { color: var(--roxo-700); background: #fff;
  box-shadow: 0 3px 10px -4px rgba(76,29,149,.35); }
[data-baseweb="tab-highlight"], [data-baseweb="tab-border"] { display: none; }

/* ---------- expansores, tabelas, pílulas ---------- */
[data-testid="stExpander"] summary { font-weight: 600; border-radius: var(--raio); }
[data-testid="stExpander"] summary:hover { color: var(--roxo-700); }
[data-testid="stDataFrame"], [data-testid="stDataEditor"] { border-radius: var(--raio-m); overflow: hidden;
  border: 1px solid rgba(255,255,255,.8); box-shadow: var(--sombra); }
[data-testid="stPills"] button, [data-testid="stButtonGroup"] button { border-radius: 100em !important; }
[data-testid="stProgress"] > div > div { border-radius: 100em; }

/* ---------- menu lateral de vidro ---------- */
[data-testid="stSidebar"] { background: rgba(255,255,255,.55) !important; -webkit-backdrop-filter: blur(24px) saturate(170%);
  backdrop-filter: blur(24px) saturate(170%); border-right: 1px solid rgba(255,255,255,.8); }
[data-testid="stSidebarNav"] a { border-radius: 12px; margin: 2px 6px; }
[data-testid="stSidebarNav"] a span { font-weight: 500; color: var(--texto); }
[data-testid="stSidebarNav"] a[aria-current="page"] { background: linear-gradient(145deg, rgba(139,92,246,.18), rgba(124,58,237,.10)); }
[data-testid="stSidebarNav"] a[aria-current="page"] span { color: var(--roxo-700); font-weight: 700; }
.gx-lateral-tit { font-size:.7rem; text-transform:uppercase; letter-spacing:.07em; color: var(--sub); font-weight:700;
  margin: 8px 0 3px; }
.gx-lateral-txt { font-size:.84rem; color: var(--texto); line-height:1.45; }

/* ---------- barra de ações fixa (fica visível enquanto rola o formulário) ---------- */
.st-key-gx_acoes { position: fixed; right: 28px; bottom: 22px; z-index: 999; width: min(880px, calc(100vw - 380px));
  padding: 10px 14px; background: rgba(255,255,255,.80); -webkit-backdrop-filter: blur(24px) saturate(180%);
  backdrop-filter: blur(24px) saturate(180%); border: 1px solid rgba(255,255,255,.9); border-radius: 26px;
  box-shadow: 0 20px 44px -16px rgba(76,29,149,.50), 0 2px 8px -2px rgba(76,29,149,.15); }
.block-container:has(.st-key-gx_acoes) { padding-bottom: 130px; }   /* o fim da página não fica escondido atrás da barra */

/* ---------- linhas do checklist e dos itens ---------- */
.gx-col { font-size:.68rem; text-transform:uppercase; letter-spacing:.06em; color: var(--sub); font-weight:700; }
.gx-doc { font-size:.92rem; font-weight:600; color: var(--texto); line-height:1.3; }
.gx-doc-sub { font-size:.78rem; color: var(--sub); margin-top:1px; }
.gx-div { height:1px; background: var(--linha); margin: 2px 0 6px; }
.gx-grupo { display:flex; align-items:center; gap:8px; font-size:.98rem; font-weight:700; color: var(--roxo-900);
  margin: 8px 0 10px; }

/* ---------- cálculo do paciente como extrato ---------- */
.gx-ext { padding: 4px 22px 16px; }
.gx-it { display:grid; grid-template-columns:26px 1fr 210px 140px; gap:14px; align-items:center; padding:12px 0;
  border-bottom:1px solid var(--linha); }
.gx-it .d { font-weight:600; font-size:.92rem; }
.gx-it .s { font-size:.78rem; color: var(--sub); margin-top:2px; }
.gx-it .q { font-size:.82rem; color: var(--sub); } .gx-it .q b { color: var(--texto); }
.gx-it .v { text-align:right; }
.gx-glosa { color: var(--vermelho); font-weight: 700; }
.gx-glosa-p { color: var(--vermelho); font-weight: 700; font-size: .78rem; }
.gx-tots { margin-top: 10px; }
.gx-tot { display:flex; justify-content:space-between; padding:6px 0; font-size:.92rem; }
.gx-tot.f { border-top: 2px solid var(--roxo-900); margin-top:8px; padding-top:12px; font-size:1.08rem;
  font-weight:700; color: var(--roxo-900); }
.gx-ap { display:grid; grid-template-columns: 1fr auto auto; gap:14px; align-items:center; padding:12px 16px;
  border-radius: var(--raio-m); margin-top: 8px; font-size:.9rem; background: rgba(255,255,255,.66);
  border: 1px solid rgba(255,255,255,.85); border-left: 5px solid var(--c); box-shadow: 0 8px 20px -16px rgba(76,29,149,.4); }
.gx-ap .msg { margin-top: 2px; }
.gx-ef { font-size: .74rem; color: var(--sub); margin-left: 6px; }
.gx-ap .cl { font-size:.76rem; color: var(--sub); margin-top: 2px; }

/* ---------- lista de pacientes ---------- */
.st-key-gx_prox { padding: 16px 22px; border-radius: var(--raio);
  background: linear-gradient(135deg, rgba(139,92,246,.16), rgba(255,255,255,.7)); border: 1px solid rgba(255,255,255,.85);
  -webkit-backdrop-filter: blur(20px); backdrop-filter: blur(20px); box-shadow: var(--sombra); }
.gx-prox-t { display:flex; align-items:center; gap:6px; font-size:.74rem; text-transform:uppercase; letter-spacing:.06em;
  color: var(--roxo-700); font-weight:800; }
.gx-prox-n { font-size:1.22rem; font-weight:700; color: var(--roxo-900); margin:3px 0; }
.gx-grp { display:flex; align-items:center; gap:10px; margin:24px 0 6px; font-weight:700; color: var(--roxo-900); font-size:1rem; }
.gx-grp .bol { width:10px; height:10px; border-radius:50%; }
.gx-grp .ct { font-size:.74rem; background: rgba(255,255,255,.75); border:1px solid var(--linha); border-radius:100em;
  padding: 1px 9px; color: var(--sub); font-weight:700; }
div[class*="st-key-lin_"] { padding: 8px 14px; margin-bottom: 6px; border-radius: 16px; background: rgba(255,255,255,.58);
  border: 1px solid rgba(255,255,255,.85); box-shadow: 0 6px 16px -14px rgba(76,29,149,.45);
  transition: background .15s ease, box-shadow .15s ease; }
div[class*="st-key-lin_"]:hover { background: rgba(255,255,255,.88); box-shadow: 0 10px 22px -14px rgba(76,29,149,.55); }
.gx-lin-n { display:inline-flex; width:30px; height:30px; border-radius:50%; align-items:center; justify-content:center;
  background: var(--roxo-100); color: var(--roxo-700); font-size:.8rem; font-weight:700; }
.gx-lin-nome { font-weight: 600; font-size: .95rem; color: var(--texto); }
.gx-lin-sub { font-size: .8rem; color: var(--sub); }
.gx-lin-sub b { color: #A16207; }

/* ---------- competências como cartões ---------- */
.gx-comp-tit { display:flex; align-items:center; gap:10px; font-size:1.15rem; font-weight:700; color: var(--roxo-900); }
.gx-comp-meta { font-size:.8rem; color: var(--sub); margin-top: 2px; }
</style>
"""

ICONE_MSG = {"info": "info", "sucesso": "check_circle", "alerta": "warning", "erro": "error"}


def aplicar_estilo() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def _e(t) -> str:
    return html.escape(str(t)) if t is not None else ""


def icone(nome: str, tamanho: int | None = None) -> str:
    """Ícone Material Symbols (o mesmo conjunto que o Streamlit já carrega)."""
    estilo = f' style="font-size:{tamanho}px"' if tamanho else ""
    return f'<span class="gx-ic"{estilo}>{_e(nome)}</span>'


def topo(contrato: str = "055041/2025") -> None:
    st.markdown(f"""
<div class="gx-topo gx-vidro">
  <div class="gx-marca">
    <div class="gx-logo">{icone("verified")}</div>
    <div class="gx-nome">Fiscalização de Contratos<small>SES/DF · Sistema de Apoio à Fiscalização</small></div>
  </div>
  <div class="gx-chips">
    <span class="gx-chip">{icone("description")} Contrato {_e(contrato)}</span>
    <span class="gx-chip">{icone("local_hospital")} Hospital HUEB · Urologia</span>
  </div>
</div>""", unsafe_allow_html=True)


def etapas(atual: int) -> None:
    """Indicador das 4 etapas; as outras etapas são clicáveis."""
    with st.container(key="gx_etapas"):
        cols = st.columns(len(ETAPAS))
        for i, ((nome, pagina, ic), col) in enumerate(zip(ETAPAS, cols), start=1):
            if i == atual:
                col.markdown(f'<div class="gx-etapa-atual">{icone(ic)} {i}. {_e(nome)}</div>', unsafe_allow_html=True)
            else:
                col.page_link(pagina, label=f"{i}. {nome}", icon=f":material/{'check_circle' if i < atual else ic}:",
                              width="stretch")


def cabecalho(etapa: int, titulo: str, subtitulo: str = "", trilha: list[str] | None = None,
              voltar: tuple[str, str] | None = None, icone_titulo: str | None = None):
    """Etapas clicáveis, botão de voltar (opcional), trilha (opcional), título com ícone e subtítulo.

    voltar: (rótulo, página) — mostra uma pílula "← rótulo" que leva à página.
    Com voltar, devolve a coluna da direita da mesma linha (para navegação da tela, ex.: anterior/próximo).
    """
    etapas(etapa)
    direita = None
    if voltar:
        c1, c2, direita = st.columns([1.35, 2.4, 2.2], vertical_alignment="center")
        c1.page_link(voltar[1], label=voltar[0], icon=":material/arrow_back:")
        if trilha:
            c2.markdown('<div class="gx-trilha">' + " › ".join(_e(t) for t in trilha[:-1]) +
                        f' › <b>{_e(trilha[-1])}</b></div>', unsafe_allow_html=True)
    ic = icone_titulo or ETAPAS[etapa - 1][2]
    st.markdown(f'<div class="gx-titulo">{icone(ic)}<span>{_e(titulo)}</span></div>'
                f'{f"<div class=gx-sub>{_e(subtitulo)}</div>" if subtitulo else ""}', unsafe_allow_html=True)
    return direita


def cartoes(itens: list[tuple]) -> None:
    """itens: (rótulo, valor[, detalhe[, estado[, ícone]]]) — estado: ok, alerta, erro, neutro."""
    partes = []
    for it in itens:
        rot, val = it[0], it[1]
        det = it[2] if len(it) > 2 else ""
        est = it[3] if len(it) > 3 else ""
        ic = it[4] if len(it) > 4 else ""
        partes.append(
            f'<div class="gx-card gx-vidro {est}"><div class="topo-card"><div class="r">{_e(rot)}</div>'
            f'{f"<div class=ic>{icone(ic)}</div>" if ic else ""}</div><div class="v">{_e(val)}</div>'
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
    """Mensagem com ícone. 'texto' aceita só <b> e <br>; itens viram lista."""
    lista = f"<ul>{''.join(f'<li>{_e(i)}</li>' for i in itens)}</ul>" if itens else ""
    st.markdown(f'<div class="gx-msg {tipo}">{icone(ICONE_MSG.get(tipo, "info"))}'
                f'<div>{_seguro(texto)}{lista}</div></div>', unsafe_allow_html=True)


def aviso_fechada(comp: dict) -> bool:
    """Mostra o aviso de competência fechada. Devolve True se estiver fechada (para travar os botões)."""
    if comp and comp.get("status") == "fechada":
        mensagem(f"<b>Competência {_e(comp['rotulo'])} fechada.</b> Só consulta: para alterar, reabra-a na etapa "
                 "Fechamento (a reabertura pede justificativa).", "alerta")
        return True
    return False


def secao(titulo: str, ic: str | None = None) -> None:
    st.markdown(f'<div class="gx-secao">{icone(ic) if ic else ""}{_e(titulo)}</div>', unsafe_allow_html=True)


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
        servico.atualizar_regras(conn, params())   # regras novas: refaz apontamentos e rascunhos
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
    """Seletor de competência na barra lateral (o mesmo em todas as telas); guarda a escolha na sessão."""
    conn = conexao()
    comps = banco.linhas(conn, "SELECT * FROM competencia ORDER BY ano DESC, mes DESC, id DESC")
    if not comps:
        if obrigatoria:
            mensagem("Nenhuma competência importada ainda. Comece pela etapa <b>Competências</b>, importando a "
                     "planilha de faturamento do hospital.")
            st.page_link("paginas/competencias.py", label="Ir para Competências", icon=":material/arrow_forward:")
            st.stop()
        return None
    ids = [c["id"] for c in comps]
    atual = st.session_state.get("comp_id")
    if atual not in ids:
        atual = ids[0]
    status = {"aberta": "aberta", "em_analise": "em análise", "fechada": "fechada"}
    rot = {c["id"]: f"{c['rotulo']}  ·  {status.get(c['status'], c['status'])}" for c in comps}
    st.session_state["comp_id"] = atual
    st.session_state["sel_competencia"] = atual          # acompanha trocas feitas por outras telas
    escolha = st.sidebar.selectbox("Competência em análise", ids, format_func=rot.get, key="sel_competencia",
                                   on_change=lambda: st.session_state.update(comp_id=st.session_state["sel_competencia"]))
    return servico.competencia(conn, escolha)


__all__ = ["aviso_fechada", "conexao", "params", "competencia_ativa", "brl", "aplicar_estilo", "topo", "cabecalho",
           "cartoes", "mensagem", "secao", "tag", "icone", "etapas"]
