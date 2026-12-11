"""Peças compartilhadas pelas telas: conexão, parâmetros, competência ativa e o visual.

Visual no padrão Apple: fundo cinza-claro, superfícies brancas, fonte do sistema e
vidro (material translúcido) só no que flutua: barra superior, menu lateral e barra de ações.
O roxo é o único accent; verde, laranja e vermelho (cores de sistema da Apple) ficam só
para situação (conferido, pendente, glosa), para nunca se confundirem com a marca.
"""
from __future__ import annotations

import html
import os
import re
from pathlib import Path

import streamlit as st

from nucleo import acesso, banco, servico, versao
from nucleo.parametros import brl, carregar, contratos_disponiveis

# Paleta (os mesmos valores estão como variáveis CSS em :root)
ROXO = "#7B3FE4"
ROXO_ESCURO = "#2A1259"
VERDE, AMARELO, VERMELHO = "#34C759", "#FF9F0A", "#FF3B30"

# Etapas do fluxo: (nome, página, ícone Material)
ETAPAS = [
    ("Competências", "paginas/competencias.py", "folder_open"),
    ("Conferência", "paginas/conferencia.py", "fact_check"),
    ("Validação", "paginas/validacao.py", "gavel"),
    ("Fechamento", "paginas/fechamento.py", "task_alt"),
    ("Recurso", "paginas/recurso.py", "undo"),     # só com a competência fechada (etapas)
]
PAGINA_RECURSO = "paginas/recurso.py"

CSS = """
<style>
/* ======================================================================
   Tokens (cores no padrão de sistema da Apple; roxo é o único accent)
   ====================================================================== */
:root {
  /* accent (marca) */
  --roxo-50:#F6F2FE; --roxo-100:#EEE6FD; --roxo-200:#DCCCFB; --roxo-300:#C2A8F7; --roxo-400:#A47CF0;
  --roxo-500:#8E5AEA; --roxo-600:#7B3FE4; --roxo-700:#6A2FD1; --roxo-900:#2A1259;
  --accent: var(--roxo-600); --accent-texto: var(--roxo-700); --accent-tinta: rgba(123,63,228,.10);

  /* rótulos e superfícies (label / secondaryLabel / systemGroupedBackground) */
  --texto:#1D1D1F; --sub:rgba(60,60,67,.62); --terciario:rgba(60,60,67,.36);
  --fundo:#F5F5F7; --superficie:#FFFFFF; --preench:rgba(118,118,128,.12); --preench-2:rgba(118,118,128,.08);
  --linha:rgba(60,60,67,.14); --linha-forte:rgba(60,60,67,.24);

  /* cores de situação (systemGreen / systemOrange / systemRed / systemGray) */
  --verde:#34C759; --verde-txt:#248A3D; --verde-tinta:rgba(52,199,89,.14);
  --amarelo:#FF9F0A; --amarelo-txt:#B25000; --amarelo-tinta:rgba(255,159,10,.16);
  --vermelho:#FF3B30; --vermelho-txt:#D70015; --vermelho-tinta:rgba(255,59,48,.12);
  --cinza:#8E8E93; --cinza-txt:#636366; --cinza-tinta:rgba(142,142,147,.16);
  --gx-verde:var(--verde); --gx-amarelo:var(--amarelo); --gx-vermelho:var(--vermelho); --gx-azul:var(--accent);

  /* materiais (vidro só no que flutua: barra superior, menu lateral, barra de ações) */
  --material: rgba(250,250,252,.72); --material-grosso: rgba(255,255,255,.80);
  --borda-material: rgba(255,255,255,.55); --lateral: rgba(242,242,247,.82); --lateral-solida: #F2F2F7;
  --realce: rgba(255,255,255,.55); --segmento: #FFFFFF; --anel: rgba(123,63,228,.40); --accent-tinta-2: rgba(123,63,228,.16);
  --accent-tinta-3: rgba(123,63,228,.22); --brilho: rgba(255,255,255,.35); --linha-topo: 0 .5px 0 var(--linha);

  /* profundidade: quanto maior a superfície, mais "grossa" a sombra */
  --sombra-1: 0 0 0 .5px rgba(0,0,0,.04), 0 1px 2px rgba(0,0,0,.04), 0 2px 8px -2px rgba(0,0,0,.05);
  --sombra-2: 0 0 0 .5px rgba(0,0,0,.05), 0 2px 6px rgba(0,0,0,.04), 0 12px 28px -12px rgba(0,0,0,.12);
  --sombra-3: 0 0 0 .5px rgba(0,0,0,.06), 0 8px 20px -6px rgba(0,0,0,.10), 0 24px 56px -20px rgba(0,0,0,.22);

  --raio: 16px; --raio-m: 12px; --raio-p: 9px;
  /* curva sem overshoot (equivale a mola criticamente amortecida) */
  --mola: cubic-bezier(.22,.9,.32,1);
}

/* ======================================================================
   Tipografia: fonte do sistema, tracking por tamanho, números tabulares
   ====================================================================== */
html, body, [class*="st-"], .stMarkdown, button, input, textarea, select {
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI Variable Text", "Segoe UI",
               system-ui, "Helvetica Neue", Arial, sans-serif;
  font-variant-numeric: lining-nums tabular-nums; font-feature-settings: "lnum" 1, "tnum" 1;
  -webkit-font-smoothing: antialiased; -moz-osx-font-smoothing: grayscale;
  font-optical-sizing: auto; letter-spacing: -0.006em;
}
[data-testid="stIconMaterial"], [data-testid$="Icon"], span[translate="no"][aria-hidden="true"],
.material-symbols-rounded, span[class*="Icon"], .gx-ic {
  font-family: 'Material Symbols Rounded' !important; font-variant-numeric: normal; letter-spacing: normal;
}
.gx-ic { font-weight: normal; font-style: normal; line-height: 1; display: inline-block; white-space: nowrap;
  -webkit-font-smoothing: antialiased; font-feature-settings: 'liga'; vertical-align: middle; }
h1, h2, h3 { letter-spacing: -0.022em; color: var(--texto); }

/* ======================================================================
   Fundo e página
   ====================================================================== */
/* o fundo da página vem do tema do Streamlit (config.toml): é por ele que o script descobre se está claro ou escuro */
.stApp { color: var(--texto); }
[data-testid="stHeader"] { background: transparent; height: 0; }
.block-container { padding-top: 0; max-width: 1280px; }
.st-key-gx_script, [data-testid="stLayoutWrapper"]:has(> .st-key-gx_script),
[data-testid="stElementContainer"]:has(.st-key-gx_script) { display: none; }

/* superfícies de conteúdo: sólidas e brancas (nada de vidro sobre vidro) */
/* containers com borda: o Streamlit não marca no HTML quais têm borda, então vão por chave
   (comp_*, gx_filtros*, gxc_*); gxc_sub_* é um grupo dentro de outro cartão (preenchimento cinza) */
.gx-vidro, [data-testid="stExpander"] details, [data-testid="stForm"],
[class*="st-key-comp_"], .st-key-gx_filtros, .st-key-gx_filtros_val, [class*="st-key-gxc_"] {
  background: var(--superficie) !important; border: none !important;
  border-radius: var(--raio) !important; box-shadow: var(--sombra-1);
}
[class*="st-key-gxc_sub_"] { background: var(--preench-2) !important; box-shadow: none; border-radius: var(--raio-m) !important; }

/* ======================================================================
   Barra superior: material translúcido fixo, o conteúdo rola por baixo
   ====================================================================== */
[data-testid="stElementContainer"]:has(> div > div > .gx-topo),
[data-testid="stElementContainer"]:has(.gx-topo) {
  position: sticky; top: 0; z-index: 990; }
.gx-topo { display:flex; align-items:center; justify-content:space-between; gap:16px; flex-wrap:wrap;
  padding: 12px 20px; margin-bottom: 14px; border-radius: 0 0 var(--raio) var(--raio) !important;
  background: var(--material) !important;
  -webkit-backdrop-filter: blur(24px) saturate(180%); backdrop-filter: blur(24px) saturate(180%);
  box-shadow: var(--linha-topo), 0 10px 24px -18px rgba(0,0,0,.25) !important; }
.gx-marca { display:flex; align-items:center; gap:12px; }
.gx-chips { display:flex; gap:8px; flex-wrap:wrap; }
.gx-chip { display:inline-flex; align-items:center; gap:6px; padding:5px 11px; border-radius:100em; font-size:.8125rem;
  font-weight:500; color: var(--texto); background: var(--preench); }
.gx-chip .gx-ic { font-size: 16px; color: var(--sub); }

/* ======================================================================
   Etapas: controle segmentado (segmented control)
   ====================================================================== */
.st-key-gx_etapas { margin: 0 0 12px 0; padding: 3px; background: var(--preench); border-radius: 12px; }
.st-key-gx_etapas [data-testid="stHorizontalBlock"] { gap: 2px !important; }
.st-key-gx_etapas [data-testid="stPageLink"] a, .gx-etapa-atual {
  border-radius: 9px !important; padding: 6px 12px !important; justify-content: center; min-height: 34px;
  background: transparent; border: none; box-shadow: none; }
.st-key-gx_etapas [data-testid="stPageLink"] a { transition: background .2s var(--mola); }
.st-key-gx_etapas [data-testid="stPageLink"] a:hover { background: var(--realce); }
.st-key-gx_etapas [data-testid="stPageLink"] a span { color: var(--sub) !important; font-weight: 500; font-size: .875rem; }
.gx-etapa-atual { display:flex; align-items:center; gap:7px; font-weight:600; font-size:.875rem; color: var(--texto);
  background: var(--segmento); box-shadow: 0 3px 8px rgba(0,0,0,.08), 0 0 0 .5px rgba(0,0,0,.04); }
.gx-etapa-atual .gx-ic { font-size: 18px; color: var(--accent); }

/* ======================================================================
   Títulos (Large Title / Title 3 / Headline / Footnote)
   ====================================================================== */
.gx-trilha { font-size:.8125rem; color: var(--sub); margin: 2px 0 2px 2px; }
.gx-trilha b { color: var(--texto); font-weight: 600; }
.gx-titulo { display:flex; align-items:center; gap:12px; font-size:2rem !important; font-weight:700;
  color: var(--texto); margin: 10px 0 4px 0; line-height:1.1; letter-spacing: -0.026em; }
.gx-titulo .gx-ic { font-size: 32px; color: var(--accent); }
.gx-sub { color: var(--sub); font-size:.9375rem; line-height:1.45; margin-bottom: 18px; max-width: 860px; }

/* ======================================================================
   Cartões de indicador (ícone em quadrado sólido, como em Ajustes)
   ====================================================================== */
.gx-cards { display:grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap:12px; margin: 4px 0 20px; }
.gx-card { padding: 14px 16px 15px; position: relative; overflow: hidden; }
.gx-card .topo-card { display:flex; align-items:center; justify-content:space-between; gap: 8px; flex-direction: row-reverse; }
.gx-card .r { font-size:.8125rem; color: var(--sub); font-weight:500; letter-spacing: -0.002em; flex: 1; }
.gx-card .ic { width:28px; height:28px; border-radius:7px; display:flex; align-items:center; justify-content:center;
  background: var(--accent); color: #fff; flex: none; }
.gx-card .ic .gx-ic { font-size: 18px; }
.gx-card .v { font-size:1.5rem; font-weight:700; color: var(--texto); margin-top:10px; white-space:nowrap;
  letter-spacing: -0.022em; line-height: 1.1; }
.gx-card .d { font-size:.75rem; color: var(--sub); margin-top:4px; }
.gx-card.ok .ic { background: var(--verde); }
.gx-card.alerta .ic { background: var(--amarelo); }
.gx-card.erro .ic { background: var(--vermelho); }
.gx-card.neutro .ic { background: var(--cinza); }
.gx-card.ok .v { color: var(--verde-txt); } .gx-card.erro .v { color: var(--vermelho-txt); }

/* ======================================================================
   Mensagens (status, conclusão, aviso, erro)
   ====================================================================== */
.gx-msg { display:flex; gap:12px; align-items:flex-start; padding: 12px 16px; margin: 6px 0 14px; font-size:.9375rem;
  line-height: 1.45; color: var(--texto); border-radius: var(--raio-m); background: var(--superficie);
  box-shadow: var(--sombra-1), inset 3px 0 0 var(--accent); }
.gx-msg > .gx-ic { font-size: 21px; color: var(--accent); margin-top: 1px; }
.gx-msg.sucesso { box-shadow: var(--sombra-1), inset 3px 0 0 var(--verde); } .gx-msg.sucesso > .gx-ic { color: var(--verde); }
.gx-msg.alerta { box-shadow: var(--sombra-1), inset 3px 0 0 var(--amarelo); } .gx-msg.alerta > .gx-ic { color: var(--amarelo); }
.gx-msg.erro { box-shadow: var(--sombra-1), inset 3px 0 0 var(--vermelho); } .gx-msg.erro > .gx-ic { color: var(--vermelho); }
.gx-msg b { font-weight: 600; }
.gx-msg ul { margin: 6px 0 0 18px; padding: 0; }
[data-testid="stAlert"] > div { border-radius: var(--raio-m); }

/* ======================================================================
   Etiquetas
   ====================================================================== */
.gx-tag { display:inline-flex; align-items:center; gap:4px; padding:2px 9px; border-radius:100em; font-size:.75rem;
  font-weight:600; letter-spacing: .005em; background: var(--accent-tinta); color: var(--accent-texto);
  margin-right:6px; vertical-align: middle; }
.gx-tag.ok { background: var(--verde-tinta); color: var(--verde-txt); }
.gx-tag.alerta { background: var(--amarelo-tinta); color: var(--amarelo-txt); }
.gx-tag.erro { background: var(--vermelho-tinta); color: var(--vermelho-txt); }
.gx-tag.neutro { background: var(--cinza-tinta); color: var(--cinza-txt); }

.gx-secao { display:flex; align-items:center; gap:10px; font-size:1.25rem; font-weight:700; color: var(--texto);
  margin: 28px 0 10px; letter-spacing: -0.02em; line-height: 1.2; }
.gx-secao .gx-ic { font-size: 22px; color: var(--accent); }
.gx-faixa { padding: 8px 16px; font-weight:600; font-size:.8125rem; color: var(--sub); margin-top: 14px;
  border-radius: var(--raio-m) var(--raio-m) 0 0; background: var(--preench-2); border-bottom: .5px solid var(--linha); }
.gx-paciente { font-size:1.375rem; font-weight:700; color: var(--texto); margin:0; letter-spacing: -0.02em; }
.gx-paciente-sub { font-size:.875rem; color: var(--sub); margin-top: 4px; display:flex; flex-wrap:wrap; gap:6px 4px;
  align-items:center; }
.num { font-weight: 600; color: var(--texto); }

/* ======================================================================
   Botões: resposta no toque (pointer-down), sólidos, sem degradê
   ====================================================================== */
.stButton button, .stDownloadButton button, [data-testid="stFormSubmitButton"] button, [data-testid="stPopover"] button {
  border-radius: 100em !important; min-height: 40px; padding: 0 18px; font-weight: 600; font-size: .9375rem;
  letter-spacing: -0.01em;
  transition: transform .25s var(--mola), background-color .2s var(--mola), filter .2s var(--mola), opacity .2s; }
.stButton button:active, .stDownloadButton button:active, [data-testid="stFormSubmitButton"] button:active,
[data-testid="stPopover"] button:active, [data-testid="stPageLink"] a:active {
  transform: scale(.97); transition: transform .1s ease-out; }
button[kind="primary"], button[kind="primaryFormSubmit"], [data-testid^="stBaseButton-primary"] {
  background: var(--accent) !important; border: none !important; color: #fff !important;
  box-shadow: 0 1px 2px rgba(0,0,0,.10), inset 0 .5px 0 rgba(255,255,255,.25) !important; }
button[kind="primary"]:hover, [data-testid^="stBaseButton-primary"]:hover { filter: brightness(1.07); }
button[kind="primary"]:active, [data-testid^="stBaseButton-primary"]:active { filter: brightness(.92); }
/* secundário = estilo "tinted" do iOS */
button[kind="secondary"], button[kind="secondaryFormSubmit"], [data-testid^="stBaseButton-secondary"] {
  background: var(--accent-tinta) !important; color: var(--accent-texto) !important; border: none !important;
  box-shadow: none !important; }
button[kind="secondary"]:hover, [data-testid^="stBaseButton-secondary"]:hover { background: var(--accent-tinta-2) !important; }
button[kind="secondary"]:active, [data-testid^="stBaseButton-secondary"]:active { background: var(--accent-tinta-3) !important; }
button[kind="tertiary"], [data-testid^="stBaseButton-tertiary"] { color: var(--accent-texto) !important; font-weight: 500; }
button:disabled, button[disabled] { opacity: .38; filter: none; box-shadow: none !important; }
button:focus-visible, a:focus-visible { outline: none; box-shadow: 0 0 0 3px var(--anel) !important; }

/* links de página (voltar, ir para…) */
[data-testid="stPageLink"] a { border-radius: 100em; padding: 5px 13px; background: var(--preench); border: none;
  transition: background .2s var(--mola), transform .25s var(--mola); }
[data-testid="stPageLink"] a span { color: var(--accent-texto) !important; font-weight: 500; }
[data-testid="stPageLink"] a:hover { background: rgba(118,118,128,.18); }

/* ======================================================================
   Campos (preenchimento cinza, sem borda; anel de foco no accent)
   ====================================================================== */
[data-baseweb="input"], [data-baseweb="select"] > div, [data-baseweb="textarea"], [data-baseweb="base-input"],
[data-testid="stDateInputField"], [data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"] {
  border-radius: 10px !important; background: var(--superficie) !important; border-color: var(--linha-forte) !important;
  border-width: .5px !important; transition: box-shadow .2s var(--mola), border-color .2s var(--mola); }
[data-testid="stDateInputField"] { border: .5px solid var(--linha-forte); }
[data-testid="stDateInputField"]:has(input:disabled) { background: var(--preench-2) !important; }
[data-baseweb="input"]:focus-within, [data-baseweb="select"] > div:focus-within, [data-baseweb="textarea"]:focus-within,
[data-testid="stDateInputField"]:focus-within {
  border-color: var(--accent) !important; box-shadow: 0 0 0 3.5px var(--accent-tinta-3); }
[data-testid="stWidgetLabel"] p { font-weight: 500; font-size: .8125rem; color: var(--sub); }
[data-testid="stFileUploaderDropzone"] { border-radius: var(--raio); background: var(--superficie);
  border: 1.5px dashed var(--linha-forte); transition: border-color .2s var(--mola), background .2s var(--mola); }
[data-testid="stFileUploaderDropzone"]:hover { border-color: var(--accent); background: var(--roxo-50); }
/* área de upload em português (o Streamlit escreve em inglês) */
[data-testid="stFileUploaderDropzoneInstructions"] small, [data-testid="stFileUploaderDropzoneInstructions"] span { display: none; }
[data-testid="stFileUploaderDropzoneInstructions"]::after { content: "Arraste a planilha (.xlsx) para cá ou clique em Escolher arquivo";
  font-size: .875rem; color: var(--sub); }
[data-testid="stFileUploaderDropzone"] button { font-size: 0 !important; }
[data-testid="stFileUploaderDropzone"] button [data-testid="stMarkdownContainer"] { display: none; }
[data-testid="stFileUploaderDropzone"] button::after { content: "Escolher arquivo"; font-size: .9375rem; }

/* ======================================================================
   Abas como segmented control
   ====================================================================== */
[data-testid="stTabs"] [role="tablist"] { gap: 2px; background: var(--preench); padding: 3px; border-radius: 10px;
  border: none !important; box-shadow: none !important; width: fit-content; margin-bottom: 6px; }
[data-testid="stTabs"] [role="tablist"]::after, [data-testid="stTabs"] [role="tablist"]::before { display: none; }
[data-testid="stTabs"] .react-aria-SelectionIndicator { display: none; }   /* sublinhado padrão da aba ativa */
[data-testid="stTab"] { font-weight: 500; color: var(--texto); padding: 6px 16px !important; border-radius: 8px;
  height: auto; font-size: .875rem; border: none !important; transition: background .2s var(--mola); }
[data-testid="stTab"]:hover { background: var(--realce); color: var(--texto); }
[data-testid="stTab"] p { font-size: .875rem; }
[data-testid="stTab"][aria-selected="true"] { font-weight: 600; background: var(--segmento); color: var(--texto);
  box-shadow: 0 3px 8px rgba(0,0,0,.10), 0 0 0 .5px rgba(0,0,0,.04); }
[data-testid="stTab"][aria-selected="true"] p { font-weight: 600; }
[data-baseweb="tab-list"] { gap: 2px; background: var(--preench); padding: 3px; border-radius: 10px;
  border: none; width: fit-content; }
[data-baseweb="tab"] { font-weight: 500; color: var(--texto); padding: 6px 16px; border-radius: 8px; height: auto;
  font-size: .875rem; transition: background .2s var(--mola); }
[data-baseweb="tab"][aria-selected="true"] { font-weight: 600; background: var(--segmento);
  box-shadow: 0 3px 8px rgba(0,0,0,.10), 0 0 0 .5px rgba(0,0,0,.04); }
[data-baseweb="tab-highlight"], [data-baseweb="tab-border"] { display: none; }

/* Conferência: quadrados de Recebido, Irregular e Cobrado (e o "?" ao lado) com o dobro do tamanho, para acertar
   o clique sem esforço (cliente, 13/11/2026). zoom aumenta o desenho E a área de clique; a linha continua
   centralizada porque a coluna já alinha ao centro. Só nestes campos (chaves rec_, irr_, cob_). */
/* o quadrado é o div logo depois do <span> com o input escondido (Streamlit 1.67) */
[class*="st-key-rec_"] [data-testid="stCheckbox"] label > span + div,
[class*="st-key-irr_"] [data-testid="stCheckbox"] label > span + div,
[class*="st-key-cob_"] [data-testid="stCheckbox"] label > span + div { zoom: 2; }
[class*="st-key-irr_"] [data-testid="stTooltipIcon"] { zoom: 1.6; }
[class*="st-key-rec_"] [data-testid="stCheckbox"] label,
[class*="st-key-irr_"] [data-testid="stCheckbox"] label,
[class*="st-key-cob_"] [data-testid="stCheckbox"] label { align-items: center; min-height: 40px; }

/* ======================================================================
   Expansores, tabelas, pílulas, progresso
   ====================================================================== */
[data-testid="stExpander"] summary { font-weight: 600; border-radius: var(--raio); letter-spacing: -0.012em; }
[data-testid="stExpander"] summary:hover { color: var(--accent-texto); }
[data-testid="stDataFrame"], [data-testid="stDataEditor"] { border-radius: var(--raio-m); overflow: hidden;
  border: none; box-shadow: var(--sombra-1); background: var(--superficie); }
[data-testid="stPills"] button, [data-testid="stButtonGroup"] button { border-radius: 100em !important; }
[data-testid="stProgress"] > div > div { border-radius: 100em; }
hr { border-color: var(--linha) !important; }

/* ======================================================================
   Menu lateral: material mais "grosso" (região estrutural)
   ====================================================================== */
[data-testid="stSidebar"] { background: var(--lateral) !important;
  -webkit-backdrop-filter: blur(30px) saturate(180%); backdrop-filter: blur(30px) saturate(180%);
  border-right: .5px solid var(--linha); }
[data-testid="stSidebarNav"] a { border-radius: 8px; margin: 1px 8px; transition: background .2s var(--mola); }
[data-testid="stSidebarNav"] a:hover { background: var(--preench-2); }
[data-testid="stSidebarNav"] a span { font-weight: 500; color: var(--texto); }
[data-testid="stSidebarNav"] a[aria-current="page"] { background: var(--accent-tinta); }
[data-testid="stSidebarNav"] a[aria-current="page"] span { color: var(--accent-texto); font-weight: 600; }
.gx-lateral-tit { font-size:.6875rem; text-transform:uppercase; letter-spacing:.06em; color: var(--sub); font-weight:600;
  margin: 8px 0 4px; }
.gx-lateral-txt { font-size:.8125rem; color: var(--texto); line-height:1.5; }

/* ======================================================================
   Barra de ações flutuante (material sobre o conteúdo)
   ====================================================================== */
.st-key-gx_acoes { position: fixed; right: 28px; bottom: 22px; z-index: 999; width: min(880px, calc(100vw - 380px));
  padding: 10px 14px; background: var(--material-grosso);
  -webkit-backdrop-filter: blur(28px) saturate(190%); backdrop-filter: blur(28px) saturate(190%);
  border: .5px solid var(--borda-material); border-radius: 24px; box-shadow: var(--sombra-3);
  animation: gx-materializar .45s var(--mola) both; }
.block-container:has(.st-key-gx_acoes) { padding-bottom: 130px; }   /* o fim da página não fica escondido atrás da barra */
@keyframes gx-materializar {
  from { opacity: 0; transform: translateY(12px) scale(.98); -webkit-backdrop-filter: blur(0); backdrop-filter: blur(0); }
  to   { opacity: 1; transform: none; }
}

/* ======================================================================
   Linhas do checklist e dos itens
   ====================================================================== */
.gx-col { font-size:.6875rem; text-transform:uppercase; letter-spacing:.05em; color: var(--sub); font-weight:600; }
.gx-doc { font-size:.9375rem; font-weight:500; color: var(--texto); line-height:1.3; letter-spacing: -0.01em; }
.gx-doc-sub { font-size:.8125rem; color: var(--sub); margin-top:1px; }
.gx-div { height:.5px; background: var(--linha-forte); margin: 3px 0 7px; }
.gx-grupo { display:flex; align-items:center; gap:8px; font-size:1.0625rem; font-weight:600; color: var(--texto);
  margin: 8px 0 10px; letter-spacing: -0.015em; }

/* ======================================================================
   Cálculo do paciente como extrato
   ====================================================================== */
.gx-ext { padding: 4px 22px 16px; }
.gx-it { display:grid; grid-template-columns:26px 1fr 210px 140px; gap:14px; align-items:center; padding:12px 0;
  border-bottom:.5px solid var(--linha-forte); }
.gx-it .d { font-weight:500; font-size:.9375rem; }
.gx-it .s { font-size:.8125rem; color: var(--sub); margin-top:2px; }
.gx-it .q { font-size:.8125rem; color: var(--sub); } .gx-it .q b { color: var(--texto); font-weight: 600; }
.gx-it .v { text-align:right; }
.gx-glosa { color: var(--vermelho-txt); font-weight: 600; }
.gx-glosa-p { color: var(--vermelho-txt); font-weight: 600; font-size: .8125rem; }
.gx-tots { margin-top: 10px; }
.gx-tot { display:flex; justify-content:space-between; padding:6px 0; font-size:.9375rem; }
.gx-tot.f { border-top: .5px solid var(--linha-forte); margin-top:8px; padding-top:12px; font-size:1.1875rem;
  font-weight:700; color: var(--texto); letter-spacing: -0.018em; }
.gx-ap { display:grid; grid-template-columns: 1fr auto auto; gap:14px; align-items:center; padding:12px 16px 12px 18px;
  border-radius: var(--raio-m); margin-top: 8px; font-size:.9375rem; background: var(--superficie);
  box-shadow: var(--sombra-1), inset 3px 0 0 var(--c); }
.gx-ap .msg { margin-top: 2px; }
.gx-ef { font-size: .75rem; color: var(--sub); margin-left: 6px; }
.gx-ap .cl { font-size:.75rem; color: var(--sub); margin-top: 2px; }

/* ======================================================================
   Lista de pacientes (linhas agrupadas, estilo lista "inset grouped")
   ====================================================================== */
.st-key-gx_prox { padding: 16px 22px; border-radius: var(--raio); background: var(--superficie);
  box-shadow: var(--sombra-2), inset 0 0 0 1.5px var(--accent-tinta-3); }
.gx-prox-t { display:flex; align-items:center; gap:6px; font-size:.75rem; font-weight:600; color: var(--accent-texto);
  letter-spacing: -0.002em; }
.gx-prox-n { font-size:1.375rem; font-weight:700; color: var(--texto); margin:3px 0; letter-spacing: -0.02em; }
.gx-grp { display:flex; align-items:center; gap:8px; margin:26px 0 8px 4px; font-weight:600; color: var(--texto);
  font-size:1.0625rem; letter-spacing: -0.015em; }
.gx-grp .bol { width:9px; height:9px; border-radius:50%; }
.gx-grp .ct { font-size:.75rem; background: var(--preench); border-radius:100em; padding: 1px 8px; color: var(--sub);
  font-weight:600; }
div[class*="st-key-lin_"] { padding: 8px 14px; margin-bottom: 6px; border-radius: var(--raio-m);
  background: var(--superficie); box-shadow: var(--sombra-1);
  transition: box-shadow .25s var(--mola), transform .25s var(--mola); }
div[class*="st-key-lin_"]:hover { box-shadow: var(--sombra-2); }
.gx-lin-n { display:inline-flex; width:28px; height:28px; border-radius:50%; align-items:center; justify-content:center;
  background: var(--preench); color: var(--sub); font-size:.8125rem; font-weight:600; }
.gx-lin-nome { font-weight: 500; font-size: .9375rem; color: var(--texto); letter-spacing: -0.01em; }
.gx-lin-sub { font-size: .8125rem; color: var(--sub); }
.gx-lin-sub b { color: var(--amarelo-txt); font-weight: 600; }

/* ======================================================================
   Competências como cartões
   ====================================================================== */
.gx-comp-tit { display:flex; align-items:center; gap:10px; font-size:1.25rem; font-weight:700; color: var(--texto);
  letter-spacing: -0.02em; }
.gx-comp-meta { font-size:.8125rem; color: var(--sub); margin-top: 2px; }

/* ======================================================================
   Login: cartão centralizado; usuário no menu lateral
   ====================================================================== */
.st-key-gx_login { max-width: 420px; margin: 12vh auto 0; padding: 36px 32px 28px; text-align: center;
  background: var(--superficie); border-radius: 22px; box-shadow: var(--sombra-2);
  animation: gx-materializar .45s var(--mola) both; }
.gx-login-logo { width:64px; height:64px; border-radius:15px; margin: 0 auto 18px; display:flex; align-items:center;
  justify-content:center; background: var(--accent); color:#fff; box-shadow: inset 0 .5px 0 var(--brilho), 0 6px 16px -6px rgba(0,0,0,.3); }
.gx-login-logo .gx-ic { font-size: 36px; }
.gx-login-logo.erro { background: var(--vermelho); } .gx-login-logo.alerta { background: var(--amarelo); }
.gx-login-tit { font-size: 1.625rem; font-weight: 700; letter-spacing: -0.024em; color: var(--texto); line-height: 1.15; }
.gx-login-sub { font-size: .9375rem; color: var(--sub); margin: 8px 0 24px; line-height: 1.45; }
.gx-login-pe { font-size: .75rem; color: var(--sub); margin-top: 18px; line-height: 1.45; }
.gx-login-pe code { font-size: .75rem; }
.gx-usuario { display:flex; align-items:center; gap:10px; margin: 6px 0 8px; }
.gx-avatar { width:34px; height:34px; border-radius:50%; flex:none; display:flex; align-items:center; justify-content:center;
  background: var(--accent); color:#fff; font-size:.8125rem; font-weight:600; letter-spacing:.02em; }
.gx-usuario-nome { font-size:.875rem; font-weight:600; color: var(--texto); line-height:1.2; letter-spacing:-0.01em; }
.gx-usuario > div:last-child { min-width: 0; }
.gx-usuario-sub { font-size:.75rem; color: var(--sub); line-height:1.3; white-space: nowrap; overflow: hidden;
  text-overflow: ellipsis; }
.st-key-gx_login [data-testid="stMarkdownContainer"], .st-key-gx_login p { text-align: center; }
.gx-faixa-local { position: fixed; left: 50%; bottom: 10px; transform: translateX(-50%); z-index: 1000;
  padding: 5px 14px; border-radius: 100em; font-size: .75rem; font-weight: 600; color: var(--amarelo-txt);
  background: var(--amarelo-tinta); -webkit-backdrop-filter: blur(16px); backdrop-filter: blur(16px);
  box-shadow: 0 0 0 .5px var(--linha); pointer-events: none; }
/* Revisão v3, 0.1: qual banco está em uso (real em vermelho, desenvolvimento em verde) */
.gx-faixa-banco { margin: -6px 0 10px; padding: 5px 14px; border-radius: 10px; font-size: .75rem; font-weight: 700;
  letter-spacing: .04em; text-align: center; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.gx-faixa-banco.real { color: var(--vermelho-txt); background: rgba(255,59,48,.12); box-shadow: 0 0 0 1px rgba(255,59,48,.35); }
.gx-faixa-banco.dev { color: #248A3D; background: rgba(52,199,89,.12); box-shadow: 0 0 0 1px rgba(52,199,89,.35); }

/* ======================================================================
   Acessibilidade: menos movimento, menos transparência, mais contraste
   ====================================================================== */
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { transition-duration: .01ms !important; animation: none !important; }
  .stButton button:active, .stDownloadButton button:active, [data-testid="stPageLink"] a:active { transform: none; }
}
@media (prefers-reduced-transparency: reduce) {
  .gx-topo, [data-testid="stSidebar"], .st-key-gx_acoes {
    -webkit-backdrop-filter: none !important; backdrop-filter: none !important; }
  .gx-topo, .st-key-gx_acoes { background: var(--superficie) !important; }
  [data-testid="stSidebar"] { background: var(--lateral-solida) !important; }
}
@media (prefers-contrast: more) {
  :root { --sub: rgba(60,60,67,.85); --linha: rgba(60,60,67,.40); --linha-forte: rgba(60,60,67,.55); }
  .gx-vidro, [data-testid="stExpander"] details, [data-testid="stForm"], div[class*="st-key-lin_"], .gx-msg, .gx-ap {
    outline: 1px solid var(--linha-forte); }
  .gx-topo, .st-key-gx_acoes, [data-testid="stSidebar"] { background: var(--superficie) !important;
    -webkit-backdrop-filter: none !important; backdrop-filter: none !important; }
}
/* ======================================================================
   Tema escuro (cores de sistema da Apple no modo escuro).
   Vale quando o Streamlit está no tema escuro (o script marca <html data-gx-tema="escuro">);
   antes do script rodar, segue a preferência do sistema.
   ====================================================================== */
html[data-gx-tema="escuro"] {
  --roxo-50: rgba(149,102,242,.14);
  --accent:#9566F2; --accent-texto:#B999FF; --accent-tinta: rgba(149,102,242,.20);
  --accent-tinta-2: rgba(149,102,242,.28); --accent-tinta-3: rgba(149,102,242,.36); --anel: rgba(149,102,242,.55);
  --texto:#F5F5F7; --sub:rgba(235,235,245,.62); --terciario:rgba(235,235,245,.32);
  --fundo:#000000; --superficie:#1C1C1E; --segmento:#636366; --preench:rgba(118,118,128,.24); --preench-2:rgba(118,118,128,.16);
  --linha:rgba(84,84,88,.55); --linha-forte:rgba(84,84,88,.75);
  --verde:#30D158; --verde-txt:#30D158; --verde-tinta:rgba(48,209,88,.18);
  --amarelo:#FF9F0A; --amarelo-txt:#FFB340; --amarelo-tinta:rgba(255,159,10,.20);
  --vermelho:#FF453A; --vermelho-txt:#FF6961; --vermelho-tinta:rgba(255,69,58,.20);
  --cinza:#8E8E93; --cinza-txt:#AEAEB2; --cinza-tinta:rgba(142,142,147,.22);
  --material: rgba(28,28,30,.72); --material-grosso: rgba(44,44,46,.78); --borda-material: rgba(255,255,255,.10);
  --lateral: rgba(22,22,24,.82); --lateral-solida: #161618; --realce: rgba(255,255,255,.08); --brilho: rgba(255,255,255,.20);
  --linha-topo: 0 .5px 0 rgba(255,255,255,.10);
  /* no escuro a profundidade vem de um contorno claro sutil, não da sombra */
  --sombra-1: 0 0 0 .5px rgba(255,255,255,.07);
  --sombra-2: 0 0 0 .5px rgba(255,255,255,.10), 0 12px 28px -12px rgba(0,0,0,.6);
  --sombra-3: 0 0 0 .5px rgba(255,255,255,.12), 0 24px 56px -20px rgba(0,0,0,.8);
  color-scheme: dark;
}
html[data-gx-tema="escuro"] .gx-etapa-atual, html[data-gx-tema="escuro"] [data-testid="stTab"][aria-selected="true"] {
  box-shadow: 0 3px 8px rgba(0,0,0,.35); }
html[data-gx-tema="escuro"] .gx-etapa-atual .gx-ic { color: #fff; }
@media (prefers-color-scheme: dark) {
  html:not([data-gx-tema]) { --texto:#F5F5F7; --sub:rgba(235,235,245,.62); --superficie:#1C1C1E; --fundo:#000000;
    --material: rgba(28,28,30,.72); --lateral: rgba(22,22,24,.82); --linha:rgba(84,84,88,.55); }
}
/* logo AuditCare: um só desenho (marca/logo-claro.svg); a cor acompanha o tema. Impressão e alto contraste: uma cor */
:root { --marca:#7B3FE4; --marca-texto:#1D1D1F; }
html[data-gx-tema="escuro"] { --marca:#9566F2; --marca-texto:#F5F5F7; }
@media (prefers-color-scheme: dark) { html:not([data-gx-tema]) { --marca:#9566F2; --marca-texto:#F5F5F7; } }
@media print { html:not([data-gx-tema]), html[data-gx-tema] { --marca:#1D1D1F; --marca-texto:#1D1D1F; } }
@media (forced-colors: active) { html:not([data-gx-tema]), html[data-gx-tema] { --marca:CanvasText; --marca-texto:CanvasText; } }
.gx-logo-marca { display:block; flex:none; height:36px; width:auto; aspect-ratio:304/60; max-width:100%; forced-color-adjust:none; }
.gx-logo-marca .gx-m-traco { fill:none; stroke:var(--marca); }
.gx-logo-marca .gx-m { fill:var(--marca); }
.gx-logo-marca .gx-m-texto { fill:var(--marca-texto); }
.gx-marca-sub { font-size:.8125rem; color:var(--sub); letter-spacing:-0.002em; padding-left:12px; border-left:1px solid var(--linha); }
/* com contrato aberto, em tela menor, a linha sai para o topo não passar a ocupar mais altura */
@media (max-width: 1560px) { .gx-topo:has(.gx-chip) .gx-marca-sub { display:none; } }
.gx-login-marca { display:flex; justify-content:center; margin-bottom:18px; }
.gx-login-marca .gx-logo-marca { height:48px; }
@media (prefers-contrast: more) {
  html[data-gx-tema="escuro"] { --sub: rgba(235,235,245,.85); --linha: rgba(235,235,245,.30); --linha-forte: rgba(235,235,245,.45); }
}
</style>
"""

ICONE_MSG = {"info": "info", "sucesso": "check_circle", "alerta": "warning", "erro": "error"}


# Descobre se o Streamlit está no tema claro ou escuro (pelo fundo da página) e marca <html data-gx-tema>,
# para o CSS acompanhar. Confere de novo a cada 400 ms: a troca pelo menu ⋮ › Settings não recarrega a página.
SCRIPT_TEMA = r"""
<script>
(function () {
  if (window.__gxTema) return;
  window.__gxTema = true;
  function aplicar() {
    var app = document.querySelector('.stApp');
    if (!app) return;
    var m = getComputedStyle(app).backgroundColor.match(/[\d.]+/g);
    if (!m) return;
    var luz = (0.299 * m[0] + 0.587 * m[1] + 0.114 * m[2]) / 255;
    var tema = luz < 0.5 ? 'escuro' : 'claro';
    if (document.documentElement.dataset.gxTema !== tema) document.documentElement.dataset.gxTema = tema;
  }
  aplicar();
  setInterval(aplicar, 400);
})();
</script>
"""


def aplicar_estilo() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    with st.container(key="gx_script"):
        st.html(SCRIPT_TEMA, unsafe_allow_javascript=True)


def _e(t) -> str:
    return html.escape(str(t)) if t is not None else ""


def icone(nome: str, tamanho: int | None = None) -> str:
    """Ícone Material Symbols (o mesmo conjunto que o Streamlit já carrega)."""
    estilo = f' style="font-size:{tamanho}px"' if tamanho else ""
    return f'<span class="gx-ic"{estilo}>{_e(nome)}</span>'


LOGO = Path(__file__).resolve().parent / "marca" / "logo-claro.svg"


def logo_marca() -> str:
    """Logo AuditCare embutida na página. As cores fixas do arquivo viram classes, para o CSS trocar com o tema."""
    svg = LOGO.read_text(encoding="utf-8").strip()
    for cor, classe in (('fill="none" stroke="#7B3FE4"', "gx-m-traco"), ('fill="#7B3FE4"', "gx-m"),
                        ('fill="#1D1D1F"', "gx-m-texto")):
        svg = svg.replace(cor, f'class="{classe}"')
    return svg.replace("<svg ", '<svg class="gx-logo-marca" role="img" aria-label="AuditCare" ', 1)


def faixa_banco() -> None:
    """Revisão v3, 0.1: deixa claro, em toda tela, se o sistema está gravando nos dados de verdade.
    Organização antiga (só FISCALIZACAO_DB): aviso para rodar scripts/organizar_bancos.py."""
    real = banco.dados_reais()
    if real:
        rotulo = "BANCO REAL"
    elif banco.copia_de_desenvolvimento():
        rotulo = "CÓPIA DE DESENVOLVIMENTO (dados reais)"   # revisão v6, 0.7: não é dado fictício
    else:
        rotulo = "BANCO DE TESTE"
    # revisão v6, 3.3: o caminho da pasta de dados (do servidor) só para o administrador
    u = usuario_atual() or {}
    onde = f" · {_e(banco.caminho_acesso().parent)}" if u.get("papel") == "admin" else ""
    st.markdown(f'<div class="gx-faixa-banco {"real" if real else "dev"}">{_e(rotulo)}{onde}</div>',
                unsafe_allow_html=True)
    if banco.organizacao_antiga():
        mensagem("<b>Bancos na organização antiga</b> (só FISCALIZACAO_DB): os usuários ainda ficam no banco do HUEB. "
                 "Rode <b>scripts/organizar_bancos.py</b> e defina FISCALIZACAO_DADOS.", "alerta")


def topo() -> None:
    """Faixa do topo: marca e, com um contrato escolhido, o número e o hospital dele."""
    cid = contrato_atual()
    chips = ""
    if cid:
        p = params_do_contrato(cid)
        chips = (f'<span class="gx-chip">{icone("description")} Contrato {_e(p.contrato["numero"])}</span>'
                 f'<span class="gx-chip">{icone("local_hospital")} {_e(p.rotulo_contrato)}</span>')
    st.markdown(f"""
<div class="gx-topo gx-vidro">
  <div class="gx-marca">
    {logo_marca()}
    <div class="gx-marca-sub">Fiscalização de Contratos · SES/DF</div>
  </div>
  <div class="gx-chips">{chips}</div>
</div>""", unsafe_allow_html=True)


def etapas(atual: int) -> None:
    """Indicador das 5 etapas; as outras etapas são clicáveis (só existem com um contrato escolhido).
    A 5 (Recurso de glosa) só abre com a competência escolhida fechada."""
    if contrato_atual() is None:
        return
    comp = servico.competencia(conexao(), st.session_state["comp_id"]) if st.session_state.get("comp_id") else None
    fechada = bool(comp) and servico.esta_fechada(comp)
    with st.container(key="gx_etapas"):
        cols = st.columns(len(ETAPAS))
        for i, ((nome, pagina, ic), col) in enumerate(zip(ETAPAS, cols), start=1):
            if i == atual:
                col.markdown(f'<div class="gx-etapa-atual">{icone(ic)} {i}. {_e(nome)}</div>', unsafe_allow_html=True)
            elif pagina == PAGINA_RECURSO and not fechada:
                col.page_link(pagina, label=f"{i}. {nome}", icon=f":material/{ic}:", width="stretch", disabled=True,
                              help="O recurso de glosa abre depois que a competência é fechada.")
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


def sem_markdown(texto) -> str:
    """Texto do usuário dentro de st.markdown sem virar link, imagem ou ênfase (revisão v6, 3.4)."""
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|<>~])", r"\\\1", str(texto or ""))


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


CHAVE_CONEXAO = "_conexao_banco"          # (contrato, conexão) do contrato escolhido
CHAVE_CONEXAO_ACESSO = "_conexao_acesso"  # banco do contrato padrão: usuários e login
CHAVE_CONTRATO = "contrato_id"
PAGINA_CONTRATOS = "paginas/contratos.py"


# ------------------------------------------------------------------ contrato escolhido (aba Contratos)
def contratos() -> list[str]:
    return contratos_disponiveis()


def contrato_atual() -> str | None:
    """Contrato escolhido na aba Contratos (vale para a sessão do navegador)."""
    cid = st.session_state.get(CHAVE_CONTRATO)
    return cid if cid in contratos() else None


def escolher_contrato(cid: str) -> None:
    """Troca de contrato: a competência e o paciente abertos eram do outro banco, então saem da sessão."""
    if st.session_state.get(CHAVE_CONTRATO) != cid:
        for chave in ("comp_id", "sel_competencia", "at_id", "lista_ids"):
            st.session_state.pop(chave, None)
    st.session_state[CHAVE_CONTRATO] = cid


def exigir_contrato() -> str:
    """Telas de trabalho só abrem com um contrato escolhido; sem ele, mostram o caminho para a aba Contratos."""
    cid = contrato_atual()
    if cid is None:
        mensagem("Escolha primeiro o contrato na aba <b>Contratos</b>.")
        st.page_link(PAGINA_CONTRATOS, label="Ir para Contratos", icon=":material/arrow_forward:")
        st.stop()
    return cid


def _fechar(conn) -> None:
    try:
        conn.close()
    except Exception:  # noqa: BLE001
        pass


def conexao():
    """Uma conexão por sessão do navegador (plano M9), com o banco do contrato escolhido.

    Trocar de contrato fecha a conexão do anterior. Se o código mudou de versão de esquema enquanto a sessão
    estava aberta, aplica a migração.
    """
    cid = exigir_contrato()
    atual = st.session_state.get(CHAVE_CONEXAO)
    if atual is not None and atual[0] != cid:
        _fechar(atual[1])
        atual = None
    if atual is None:
        p = params()   # garante os parâmetros sincronizados no banco
        conn = banco.conectar(banco.caminho_contrato(cid), cid)   # banco de outro contrato: ContratoErrado (v3, 1.2)
        servico.atualizar_regras(conn, p)   # regras novas: refaz apontamentos e rascunhos
        st.session_state[CHAVE_CONEXAO] = (cid, conn)
        return conn
    conn = atual[1]
    if conn.execute("PRAGMA user_version").fetchone()[0] < banco.VERSAO_ATUAL:
        banco.migrar(conn)
    return conn


def conexao_acesso():
    """Conexão com o banco de acesso (acesso.db): usuários, login e o registro de todas as ações, fora de qualquer
    contrato (revisão v3, 1.1). Na organização antiga (só FISCALIZACAO_DB), ainda é o banco do HUEB."""
    conn = st.session_state.get(CHAVE_CONEXAO_ACESSO)
    if conn is None:
        conn = banco.conectar(banco.caminho_acesso())
        st.session_state[CHAVE_CONEXAO_ACESSO] = conn
    elif conn.execute("PRAGMA user_version").fetchone()[0] < banco.VERSAO_ATUAL:
        banco.migrar(conn)
    return conn


@st.cache_resource
def params_do_contrato(cid: str):
    """Lê os YAML de um contrato e espelha no banco dele, uma vez por processo (conexão própria, fechada)."""
    p = carregar(cid)
    conn = banco.conectar(banco.caminho_contrato(cid), cid)
    try:
        banco.sincronizar_parametros(conn, p)
    finally:
        conn.close()
    return p


def params():
    """Parâmetros do contrato escolhido."""
    return params_do_contrato(exigir_contrato())


def resumo_contrato(cid: str) -> dict:
    """Números do cartão de um contrato na aba Contratos (competências e a mais recente)."""
    conn = banco.conectar(banco.caminho_contrato(cid), cid)
    try:
        comps = banco.linhas(conn, "SELECT rotulo, status FROM competencia ORDER BY ano DESC, mes DESC, id DESC")
    finally:
        conn.close()
    return {"competencias": len(comps), "ultima": comps[0] if comps else None,
            "abertas": sum(1 for c in comps if c["status"] != "fechada")}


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


# ------------------------------------------------------------------ login (Google, via st.login)
CHAVE_USUARIO = "_usuario"
VARIAVEL_SEM_LOGIN = "FISCALIZACAO_SEM_LOGIN"   # só para desenvolvimento local; nunca ligar no servidor
# Modo local: um usuário por papel, para ver o sistema como cada um (seletor "Ver como" no menu lateral)
USUARIOS_LOCAIS = {
    "admin": {"email": "admin@modo.local", "nome": "Admin (modo local)"},
    "auditor": {"email": "auditor@modo.local", "nome": "Auditor (modo local)"},
}
CHAVE_PAPEL_LOCAL = "_papel_local"


def _segredo(secao: str) -> dict:
    """Seção do .streamlit/secrets.toml, ou {} se o arquivo/seção não existir."""
    try:
        return dict(st.secrets[secao]) if secao in st.secrets else {}
    except Exception:  # noqa: BLE001  (sem secrets.toml o Streamlit levanta erro ao ler)
        return {}


def admins_configurados() -> list[str]:
    return list(_segredo("acesso").get("admins", []))


def auditores_configurados() -> list[str]:
    return list(_segredo("acesso").get("auditores", []))


def sem_login() -> bool:
    """Modo local sem login: só com a variável FISCALIZACAO_SEM_LOGIN=1 e o servidor escutando apenas
    neste computador (server.address 127.0.0.1/localhost). O secrets.toml não liga este modo."""
    return acesso.sem_login_permitido(os.environ.get(VARIAVEL_SEM_LOGIN), st.get_option("server.address"))


def _cartao_login(icone_nome: str, titulo: str, texto: str, tipo: str = "") -> None:
    st.markdown(f'<div class="gx-login-logo {tipo}">{icone(icone_nome)}</div>'
                f'<div class="gx-login-tit">{_e(titulo)}</div><div class="gx-login-sub">{_seguro(texto)}</div>',
                unsafe_allow_html=True)


def _tela_login() -> None:
    with st.container(key="gx_login"):
        st.markdown(f'<div class="gx-login-marca">{logo_marca()}</div><div class="gx-login-sub">Sistema de Apoio à '
                    'Fiscalização · SES/DF<br>Entre com a sua conta Google para continuar.</div>',
                    unsafe_allow_html=True)
        if st.button("Entrar com Google", type="primary", icon=":material/login:", width="stretch"):
            st.login()
        st.markdown('<div class="gx-login-pe">Acesso restrito a pessoas autorizadas pelo administrador.</div>',
                    unsafe_allow_html=True)


def _tela_negado(email: str, motivo: str) -> None:
    with st.container(key="gx_login"):
        _cartao_login("block", "Acesso não autorizado", motivo, "erro")
        st.markdown(f'<div class="gx-login-pe" style="margin:-8px 0 16px">Conta: <b>{_e(email or "sem e-mail")}</b></div>',
                    unsafe_allow_html=True)
        if st.button("Sair e entrar com outra conta", type="primary", icon=":material/logout:", width="stretch"):
            st.logout()


def _tela_sem_configuracao() -> None:
    with st.container(key="gx_login"):
        _cartao_login("settings_alert", "Login não configurado",
                      "Faltam as chaves do Google em <b>.streamlit/secrets.toml</b> (seção [auth]). "
                      "Veja o passo a passo no README.", "alerta")
        st.markdown('<div class="gx-login-pe">Para usar sem login neste computador, feche esta janela e abra o '
                    'sistema pelo atalho <b>Iniciar sistema.cmd</b>, na pasta do sistema '
                    f'(ou rode com <code>{VARIAVEL_SEM_LOGIN}=1</code> e o servidor em 127.0.0.1).</div>',
                    unsafe_allow_html=True)


def exigir_login() -> dict:
    """Portão de entrada: devolve o usuário autorizado ou mostra a tela adequada e para a página.

    Roda a cada clique: se o admin desativar alguém, o acesso cai na hora.
    Sem chaves configuradas, mostra erro (nunca abre sem proteção), a não ser no modo local explícito.
    """
    if sem_login():
        # Máquina de uma pessoa só (o auditor): FISCALIZACAO_USUARIO dá o nome, que vira o autor das decisões.
        # Sem ela (máquina de desenvolvimento): os usuários de teste, com o seletor "Ver como".
        nomeado = acesso.usuario_local_do_nome(os.environ.get(acesso.VARIAVEL_USUARIO))
        papel = "admin" if nomeado else (st.session_state.get(CHAVE_PAPEL_LOCAL) or "admin")
        dados = nomeado or USUARIOS_LOCAIS[papel]
        marca = f"{dados['email']}|{papel}"
        if st.session_state.get("_local_ok") != marca:   # grava uma vez por troca, não a cada clique
            acesso.garantir_usuario_local(conexao_acesso(), dados["email"], papel, dados["nome"])
            st.session_state["_local_ok"] = marca
        usuario = {**dados, "papel": papel, "local": True, "nomeado": bool(nomeado)}
        st.session_state[CHAVE_USUARIO] = usuario
        quem = _e(dados["nome"]) if nomeado else f"vendo como {_e(acesso.ROTULO_PAPEL[papel].lower())}"
        st.markdown(f'<div class="gx-faixa-local">Modo local, sem login · {quem} · {_e(versao.versao())}</div>',
                    unsafe_allow_html=True)
        return usuario
    if not _segredo("auth").get("client_id"):
        _tela_sem_configuracao()
        st.stop()
    if not st.user.is_logged_in:
        st.session_state.pop(CHAVE_USUARIO, None)
        _tela_login()
        st.stop()

    conn = conexao_acesso()
    if not st.session_state.get("_admins_ok"):
        acesso.garantir_admins(conn, admins_configurados())
        acesso.garantir_auditores(conn, auditores_configurados())
        st.session_state["_admins_ok"] = True
    email = acesso.normalizar_email(st.user.get("email"))
    verificado = bool(st.user.get("email_verified", False))
    u = acesso.autorizar(conn, email, verificado)
    if not u:
        if st.session_state.get("_negado") != email:   # registra uma vez por sessão, não a cada clique
            acesso.registrar(conn, email or None, "acesso_negado",
                             detalhe="e-mail não confirmado" if not verificado else "fora da lista ou desativado")
            st.session_state["_negado"] = email
        st.session_state.pop(CHAVE_USUARIO, None)
        _tela_negado(email, "Seu e-mail não foi confirmado pelo Google." if not verificado else
                     "Esta conta não está liberada no sistema. Peça ao administrador para cadastrar o seu e-mail.")
        st.stop()

    anterior = st.session_state.get(CHAVE_USUARIO) or {}
    if anterior.get("email") != email:
        acesso.marcar_entrada(conn, email, st.user.get("name"))
        u = acesso.usuario(conn, email)
    usuario = {"email": u["email"], "nome": u["nome"] or st.user.get("name") or u["email"], "papel": u["papel"],
               "local": False}
    st.session_state[CHAVE_USUARIO] = usuario
    return usuario


def usuario_atual() -> dict | None:
    return st.session_state.get(CHAVE_USUARIO)


def por() -> str | None:
    """E-mail de quem está usando (para gravar o autor de cada ação)."""
    u = usuario_atual()
    return u["email"] if u else None


def pode(acao: str) -> bool:
    u = usuario_atual()
    return bool(u) and acesso.pode(u["papel"], acao)


def usuario_lateral() -> None:
    """Nome, papel e botão Sair no fim do menu lateral."""
    u = usuario_atual()
    if not u:
        return
    iniciais_ = acesso.iniciais(u["nome"])
    sb = st.sidebar
    sb.markdown('<div style="height:14px"></div><div class="gx-lateral-tit">Conectado como</div>'
                f'<div class="gx-usuario"><div class="gx-avatar">{_e(iniciais_)}</div><div>'
                f'<div class="gx-usuario-nome">{_e(u["nome"])}</div>'
                f'<div class="gx-usuario-sub">{_e(acesso.ROTULO_PAPEL.get(u["papel"], u["papel"]))} · {_e(u["email"])}</div>'
                '</div></div>', unsafe_allow_html=True)
    sb.markdown(f'<div class="gx-lateral-txt" style="margin-top:6px;opacity:.7">Versão {_e(versao.versao())}</div>',
                unsafe_allow_html=True)
    if u.get("local") and not u.get("nomeado"):
        sb.segmented_control("Ver como", list(USUARIOS_LOCAIS), format_func=acesso.ROTULO_PAPEL.get,
                             default=u["papel"], key=CHAVE_PAPEL_LOCAL, width="stretch",
                             help="Só no modo local: mostra o sistema como cada papel vê")
    if not u.get("local") and sb.button("Sair", icon=":material/logout:", width="stretch", key="gx_sair"):
        st.session_state.pop(CHAVE_USUARIO, None)
        st.logout()


__all__ = ["aviso_fechada", "conexao", "conexao_acesso", "params", "params_do_contrato", "competencia_ativa", "brl",
           "aplicar_estilo", "topo", "cabecalho", "cartoes", "mensagem", "secao", "tag", "icone", "etapas",
           "exigir_login", "usuario_atual", "por", "pode", "usuario_lateral", "admins_configurados",
           "contratos", "contrato_atual", "escolher_contrato", "exigir_contrato", "resumo_contrato", "faixa_banco"]
