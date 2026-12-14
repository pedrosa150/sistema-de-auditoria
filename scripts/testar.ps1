# Comando oficial de testes (revisão v3, 4.1). Roda TUDO, inclusive os onze gabaritos, e falha se faltar algum.
#
# Os gabaritos têm dados de saúde e ficam fora do repositório. Defina as variáveis uma vez (PowerShell):
#   setx FISCALIZACAO_GABARITO "C:\Users\osrod\fiscalizacao-dados\gabarito\julho-2026\v2_gabarito"
#   setx FISCALIZACAO_GABARITO_VASCULAR "<planilha de análise do vascular, ex.: ...\fiscalizacao-dados\gabarito\vascular\Hospital das Clinicas-VARIZES- EDITAL 2025.xlsx>"
#   setx FISCALIZACAO_GABARITO_VASCULAR_HUEB "C:\Users\osrod\fiscalizacao-dados\gabarito\hueb-vascular\junho-2026"
#   setx FISCALIZACAO_GABARITO_VASCULAR_LAGOSUL "C:\Users\osrod\fiscalizacao-dados\gabarito\lago-sul-vascular\agosto-2026"
#   setx FISCALIZACAO_GABARITO_CABECA_PESCOCO_LAGOSUL "C:\Users\osrod\fiscalizacao-dados\gabarito\lago-sul-cabeca-pescoco\agosto-2026"
#   setx FISCALIZACAO_GABARITO_CABECA_PESCOCO_SAOMATEUS "C:\Users\osrod\fiscalizacao-dados\gabarito\sao-mateus-cabeca-pescoco\agosto-2026"
#   setx FISCALIZACAO_GABARITO_CIRURGIA_GERAL_SAOMATEUS "C:\Users\osrod\fiscalizacao-dados\gabarito\sao-mateus-cirurgia-geral"
#   setx FISCALIZACAO_GABARITO_CIRURGIA_GERAL_LAGOSUL "C:\Users\osrod\fiscalizacao-dados\gabarito\lago-sul-cirurgia-geral"
#   setx FISCALIZACAO_GABARITO_CIRURGIA_GERAL_HC "C:\Users\osrod\fiscalizacao-dados\gabarito\hc-cirurgia-geral"
#   setx FISCALIZACAO_GABARITO_VASCULAR_SAOMATEUS "C:\Users\osrod\fiscalizacao-dados\gabarito\sao-mateus-vascular"
#   setx FISCALIZACAO_GABARITO_OTORRINO_HUEB "C:\Users\osrod\fiscalizacao-dados\gabarito\hueb-otorrino"
# e abra um terminal novo.
#
# Uso (na pasta do projeto):  powershell -ExecutionPolicy Bypass -File scripts\testar.ps1
# Os testes nunca usam o banco real: o conftest aponta os bancos para uma pasta temporária.

$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz

$faltando = @()
if (-not $env:FISCALIZACAO_GABARITO) { $faltando += "FISCALIZACAO_GABARITO (retrato do HUEB, Julho/26 v2)" }
elseif (-not (Test-Path (Join-Path $env:FISCALIZACAO_GABARITO "retrato_07-2026.json"))) {
    $faltando += "FISCALIZACAO_GABARITO aponta para uma pasta sem retrato_07-2026.json: $env:FISCALIZACAO_GABARITO" }
if (-not $env:FISCALIZACAO_GABARITO_VASCULAR) { $faltando += "FISCALIZACAO_GABARITO_VASCULAR (planilha de análise do vascular)" }
elseif (-not (Test-Path $env:FISCALIZACAO_GABARITO_VASCULAR)) {
    $faltando += "FISCALIZACAO_GABARITO_VASCULAR aponta para um arquivo que não existe: $env:FISCALIZACAO_GABARITO_VASCULAR" }
if (-not $env:FISCALIZACAO_GABARITO_VASCULAR_HUEB) { $faltando += "FISCALIZACAO_GABARITO_VASCULAR_HUEB (entrada e análise de junho do HUEB Vascular)" }
elseif (-not (Test-Path (Join-Path $env:FISCALIZACAO_GABARITO_VASCULAR_HUEB "entrada_06-2026.xlsx"))) {
    $faltando += "FISCALIZACAO_GABARITO_VASCULAR_HUEB aponta para uma pasta sem entrada_06-2026.xlsx: $env:FISCALIZACAO_GABARITO_VASCULAR_HUEB" }
if (-not $env:FISCALIZACAO_GABARITO_VASCULAR_LAGOSUL) { $faltando += "FISCALIZACAO_GABARITO_VASCULAR_LAGOSUL (entrada e análise de agosto do Lago Sul Vascular)" }
elseif (-not (Test-Path (Join-Path $env:FISCALIZACAO_GABARITO_VASCULAR_LAGOSUL "entrada_08-2026.xlsx"))) {
    $faltando += "FISCALIZACAO_GABARITO_VASCULAR_LAGOSUL aponta para uma pasta sem entrada_08-2026.xlsx: $env:FISCALIZACAO_GABARITO_VASCULAR_LAGOSUL" }
if (-not $env:FISCALIZACAO_GABARITO_CABECA_PESCOCO_LAGOSUL) { $faltando += "FISCALIZACAO_GABARITO_CABECA_PESCOCO_LAGOSUL (entrada e análise de agosto do Lago Sul - Cabeça e Pescoço)" }
elseif (-not (Test-Path (Join-Path $env:FISCALIZACAO_GABARITO_CABECA_PESCOCO_LAGOSUL "entrada_08-2026.xlsx"))) {
    $faltando += "FISCALIZACAO_GABARITO_CABECA_PESCOCO_LAGOSUL aponta para uma pasta sem entrada_08-2026.xlsx: $env:FISCALIZACAO_GABARITO_CABECA_PESCOCO_LAGOSUL" }
if (-not $env:FISCALIZACAO_GABARITO_CABECA_PESCOCO_SAOMATEUS) { $faltando += "FISCALIZACAO_GABARITO_CABECA_PESCOCO_SAOMATEUS (entrada e análise de agosto do São Mateus - Cabeça e Pescoço)" }
elseif (-not (Test-Path (Join-Path $env:FISCALIZACAO_GABARITO_CABECA_PESCOCO_SAOMATEUS "entrada_08-2026.xlsx"))) {
    $faltando += "FISCALIZACAO_GABARITO_CABECA_PESCOCO_SAOMATEUS aponta para uma pasta sem entrada_08-2026.xlsx: $env:FISCALIZACAO_GABARITO_CABECA_PESCOCO_SAOMATEUS" }
if (-not $env:FISCALIZACAO_GABARITO_CIRURGIA_GERAL_SAOMATEUS) { $faltando += "FISCALIZACAO_GABARITO_CIRURGIA_GERAL_SAOMATEUS (análise de julho e entrada de agosto do São Mateus - Cirurgia Geral)" }
elseif (-not (Test-Path (Join-Path $env:FISCALIZACAO_GABARITO_CIRURGIA_GERAL_SAOMATEUS "julho-2026\analise_auditores_055157.xlsx"))) {
    $faltando += "FISCALIZACAO_GABARITO_CIRURGIA_GERAL_SAOMATEUS aponta para uma pasta sem julho-2026\analise_auditores_055157.xlsx: $env:FISCALIZACAO_GABARITO_CIRURGIA_GERAL_SAOMATEUS" }
if (-not $env:FISCALIZACAO_GABARITO_CIRURGIA_GERAL_LAGOSUL) { $faltando += "FISCALIZACAO_GABARITO_CIRURGIA_GERAL_LAGOSUL (entrada de agosto do Lago Sul - Cirurgia Geral, transcrita do PDF)" }
elseif (-not (Test-Path (Join-Path $env:FISCALIZACAO_GABARITO_CIRURGIA_GERAL_LAGOSUL "agosto-2026\entrada_08-2026.xlsx"))) {
    $faltando += "FISCALIZACAO_GABARITO_CIRURGIA_GERAL_LAGOSUL aponta para uma pasta sem agosto-2026\entrada_08-2026.xlsx: $env:FISCALIZACAO_GABARITO_CIRURGIA_GERAL_LAGOSUL" }
if (-not $env:FISCALIZACAO_GABARITO_CIRURGIA_GERAL_HC) { $faltando += "FISCALIZACAO_GABARITO_CIRURGIA_GERAL_HC (entrada e análise de julho do HC Ceilândia - Cirurgia Geral)" }
elseif (-not (Test-Path (Join-Path $env:FISCALIZACAO_GABARITO_CIRURGIA_GERAL_HC "julho-2026\analise_auditores_055147.xlsx"))) {
    $faltando += "FISCALIZACAO_GABARITO_CIRURGIA_GERAL_HC aponta para uma pasta sem julho-2026\analise_auditores_055147.xlsx: $env:FISCALIZACAO_GABARITO_CIRURGIA_GERAL_HC" }
if (-not $env:FISCALIZACAO_GABARITO_VASCULAR_SAOMATEUS) { $faltando += "FISCALIZACAO_GABARITO_VASCULAR_SAOMATEUS (análise de julho e agosto e entrada de setembro do São Mateus - Vascular)" }
elseif (-not (Test-Path (Join-Path $env:FISCALIZACAO_GABARITO_VASCULAR_SAOMATEUS "analise_auditores_055176.xlsx"))) {
    $faltando += "FISCALIZACAO_GABARITO_VASCULAR_SAOMATEUS aponta para uma pasta sem analise_auditores_055176.xlsx: $env:FISCALIZACAO_GABARITO_VASCULAR_SAOMATEUS" }
if (-not $env:FISCALIZACAO_GABARITO_OTORRINO_HUEB) { $faltando += "FISCALIZACAO_GABARITO_OTORRINO_HUEB (entrada, análise e conferência de outubro do HUEB Otorrino)" }
elseif (-not (Test-Path (Join-Path $env:FISCALIZACAO_GABARITO_OTORRINO_HUEB "outubro-2026\conferencia_auditoras_10-2026.json"))) {
    $faltando += "FISCALIZACAO_GABARITO_OTORRINO_HUEB aponta para uma pasta sem outubro-2026\conferencia_auditoras_10-2026.json: $env:FISCALIZACAO_GABARITO_OTORRINO_HUEB" }
if ($faltando.Count -gt 0) {
    Write-Host "Faltam os gabaritos (os testes passariam sem conferir os meses auditados à mão):" -ForegroundColor Red
    $faltando | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
    exit 1
}

Write-Host "1/2  Sistema atual (Streamlit), com os onze gabaritos" -ForegroundColor Cyan
& .\.venv\Scripts\python -m pytest testes -q -rs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "2/2  Sistema web (FastAPI + PostgreSQL de teste)" -ForegroundColor Cyan
$pyweb = $null
foreach ($v in @("3.12", "3.13", "3.14")) {
    & py "-$v" -c "import sqlalchemy, fastapi, pgserver" 2>$null
    if ($LASTEXITCODE -eq 0) { $pyweb = $v; break }
}
if (-not $pyweb) {
    Write-Host "Nenhum Python com as dependências do web (requirements-web-dev.txt). Instale e rode de novo." -ForegroundColor Red
    exit 1
}
& py "-$pyweb" -m pytest testes_web -q
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "Tudo certo." -ForegroundColor Green
