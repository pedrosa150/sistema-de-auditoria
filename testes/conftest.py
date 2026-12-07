import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Revisão v3, 1.5: nenhum teste toca o banco real. FISCALIZACAO_DB é variável de usuário e aponta para os dados
# de verdade. Isto roda ao carregar os testes, ANTES de qualquer fixture (inclusive as de módulo, como a do
# gabarito do vascular, que rodam antes das fixtures por teste): o banco de acesso, onde o registro de ações é
# gravado, fica numa pasta temporária. Os gabaritos leem o retrato pelas variáveis próprias, nunca pelo banco.
_SESSAO = Path(tempfile.mkdtemp(prefix="fiscalizacao-testes-"))
os.environ["FISCALIZACAO_DADOS"] = str(_SESSAO / "dados")
os.environ["FISCALIZACAO_DB"] = str(_SESSAO / "dados" / "antigo.db")


VARIAVEIS_GABARITO = ("FISCALIZACAO_GABARITO", "FISCALIZACAO_GABARITO_VASCULAR", "FISCALIZACAO_GABARITO_VASCULAR_HUEB",
                      "FISCALIZACAO_GABARITO_VASCULAR_LAGOSUL", "FISCALIZACAO_GABARITO_CABECA_PESCOCO_LAGOSUL",
                      "FISCALIZACAO_GABARITO_CABECA_PESCOCO_SAOMATEUS", "FISCALIZACAO_GABARITO_CIRURGIA_GERAL_SAOMATEUS",
                      "FISCALIZACAO_GABARITO_CIRURGIA_GERAL_LAGOSUL", "FISCALIZACAO_GABARITO_CIRURGIA_GERAL_HC",
                      "FISCALIZACAO_GABARITO_VASCULAR_SAOMATEUS")


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    """Revisão v4, 2.2: `pytest testes` direto pula os gabaritos e fica verde. Avisa em destaque no fim."""
    faltam = [v for v in VARIAVEIS_GABARITO if not os.environ.get(v)]
    if faltam:
        terminalreporter.write_sep("!", "GABARITOS NÃO CONFERIDOS", red=True, bold=True)
        terminalreporter.write_line(f"Faltam as variáveis: {', '.join(faltam)}. Os meses auditados à mão (Julho/26 do "
                                    "HUEB Urologia, Setembro/26 do HC Ceilândia, Junho/26 do HUEB Vascular, "
                                    "Agosto/26 do Lago Sul Vascular, do Lago Sul - Cabeça e Pescoço e do São Mateus - "
                                    "Cabeça e Pescoço, Julho/26 do São Mateus - Cirurgia Geral, também com os "
                                    "parâmetros do Lago Sul - Cirurgia Geral, e do HC Ceilândia - Cirurgia Geral) não "
                                    "foram comparados.",
                                    red=True, bold=True)
        terminalreporter.write_line("Rode o comando oficial: powershell -ExecutionPolicy Bypass -File scripts\\testar.ps1",
                                    red=True, bold=True)


@pytest.fixture(autouse=True)
def _bancos_temporarios(monkeypatch, tmp_path):
    """Cada teste com a sua pasta de dados (isolados entre si)."""
    monkeypatch.setenv("FISCALIZACAO_DADOS", str(tmp_path / "dados"))
    monkeypatch.setenv("FISCALIZACAO_DB", str(tmp_path / "dados" / "antigo.db"))
