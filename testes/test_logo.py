"""Logo AuditCare: arquivos presentes, cores certas no claro e no escuro, nome acessível e nenhuma fonte ou site externo."""
import re
from pathlib import Path

import ui_comum

RAIZ = Path(__file__).resolve().parent.parent
MARCA = RAIZ / "marca"


def test_logo_da_pagina_usa_classes_e_tem_nome():
    svg = ui_comum.logo_marca()
    assert 'role="img"' in svg and 'aria-label="AuditCare"' in svg
    assert not re.search(r"#[0-9A-Fa-f]{6}", svg) and "\n" not in svg   # cor fixa não acompanharia o tema
    for classe in ("gx-m-traco", "gx-m", "gx-m-texto"):
        assert f'class="{classe}"' in svg


def test_cores_do_tema_claro_e_escuro():
    assert ":root { --marca:#7B3FE4; --marca-texto:#1D1D1F; }" in ui_comum.CSS
    assert 'html[data-gx-tema="escuro"] { --marca:#9566F2; --marca-texto:#F5F5F7; }' in ui_comum.CSS


def test_arquivos_da_marca():
    cores = {"claro": {"#7B3FE4", "#1D1D1F"}, "escuro": {"#9566F2", "#F5F5F7"}, "uma-cor": {"#1D1D1F"}}
    for nome, esperadas in cores.items():
        svg = (MARCA / f"logo-{nome}.svg").read_text(encoding="utf-8")
        assert set(re.findall(r"#[0-9A-F]{6}", svg)) == esperadas
        assert "<text" not in svg and "font" not in svg and "href" not in svg
        assert (MARCA / f"simbolo-{nome}.svg").is_file()
    assert (MARCA / "simbolo-192.png").read_bytes().startswith(b"\x89PNG")


def test_logo_do_web_tem_o_mesmo_desenho():
    desenho = re.findall(r' d="([^"]+)"', (MARCA / "logo-claro.svg").read_text(encoding="utf-8"))
    web = re.findall(r' d="([^"]+)"', (RAIZ / "web" / "src" / "Logo.tsx").read_text(encoding="utf-8"))
    assert desenho == web and len(web) == 4
