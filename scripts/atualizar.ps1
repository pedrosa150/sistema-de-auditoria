# Atualiza o sistema para a versão liberada mais nova (plano de 26/11/2026, Parte B). Usado pelo auditor.
#
# O que faz, parando no primeiro problema:
#   1. confere que o git existe, que a pasta não tem alterações no código e que a pasta de dados está definida;
#   2. busca as versões liberadas (tags vAAAA.MM.DD) no GitHub e mostra o que mudou (NOVIDADES.md);
#   3. com o seu "sim": confere que o sistema está FECHADO e faz backup de todos os bancos (acesso.db e cada contrato);
#   4. troca o código para a versão nova e instala as dependências, se mudaram;
#   5. guarda a versão anterior para poder voltar.
# Na primeira abertura depois de atualizar, o sistema revalida as competências abertas se as regras mudaram
# (decisões que mudarem de valor aparecem como "desatualizadas" na Validação).
#
# Uso (na pasta do sistema):
#   powershell -ExecutionPolicy Bypass -File scripts\atualizar.ps1            atualiza para a versão mais nova
#   powershell -ExecutionPolicy Bypass -File scripts\atualizar.ps1 -Voltar    volta para a versão anterior
param([switch]$Voltar, [switch]$Sim)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8   # acentos do git (NOVIDADES.md) e das mensagens
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz
$python = Join-Path $raiz ".venv\Scripts\python.exe"
$arquivoAnterior = Join-Path $raiz ".versao_anterior"

function Parar($texto) { Write-Host "`n$texto`n" -ForegroundColor Red; exit 1 }
function RodarGit { & git.exe @args; if ($LASTEXITCODE -ne 0) { Parar "O git falhou ao rodar: git $args" } }

if (-not (Get-Command git -ErrorAction SilentlyContinue)) { Parar "O git não está instalado. Veja o INSTALAR.md." }
if (-not (Test-Path $python)) { Parar "Falta instalar o sistema nesta pasta (.venv). Veja o INSTALAR.md." }
if (-not $env:FISCALIZACAO_DADOS) { Parar "Falta a variável FISCALIZACAO_DADOS (pasta dos dados). Veja o INSTALAR.md." }
if (& git.exe status --porcelain --untracked-files=no) {
    Parar ("Há alterações no código desta pasta. A atualização não apaga trabalho de ninguém: avise o Pedro antes " +
           "(ou, se não precisar delas, rode 'git checkout -- .' e tente de novo).")
}

$atual = (& git.exe describe --tags --always 2>$null)
if (-not $atual) { $atual = "desconhecida" }

if ($Voltar) {
    if (-not (Test-Path $arquivoAnterior)) { Parar "Não há versão anterior registrada nesta pasta." }
    $destino = (Get-Content $arquivoAnterior -Raw).Trim()
    Write-Host "`nVersão atual: $atual"
    Write-Host "Voltar para:  $destino`n"
} else {
    Write-Host "`nBuscando as versões liberadas..." -ForegroundColor Cyan
    RodarGit fetch --tags --quiet origin
    $destino = (& git.exe tag --list "v*" --sort=-v:refname | Select-Object -First 1)
    if (-not $destino) { Parar "Nenhuma versão liberada ainda (nenhuma tag v*)." }
    $atualTag = (& git.exe describe --tags --exact-match 2>$null)
    if ($atualTag -eq $destino) { Write-Host "`nVocê já está na versão mais nova ($destino). Nada a fazer.`n" -ForegroundColor Green; exit 0 }
    Write-Host "`nVersão atual: $atual"
    Write-Host "Versão nova:  $destino`n"
    $novidades = (& git.exe show "${destino}:NOVIDADES.md" 2>$null)
    if ($novidades) {
        Write-Host "O que mudou:" -ForegroundColor Cyan
        $novidades | Select-Object -First 40 | ForEach-Object { Write-Host "  $_" }
        Write-Host ""
    }
}

if (-not $Sim) {
    $resp = Read-Host "Confirma? O sistema precisa estar FECHADO. (s/n)"
    if ($resp -notmatch '^[sS]') { Write-Host "Nada foi alterado."; exit 0 }
}

Write-Host "`nFazendo backup dos bancos..." -ForegroundColor Cyan
& $python scripts\backup_antes_de_atualizar.py $destino
if ($LASTEXITCODE -ne 0) { Parar "Atualização cancelada: nada foi alterado no código." }

$reqAntes = (Get-FileHash requirements.txt).Hash
RodarGit checkout --quiet $destino
Set-Content -Path $arquivoAnterior -Value $atual -Encoding utf8

if ((Get-FileHash requirements.txt).Hash -ne $reqAntes) {
    Write-Host "`nInstalando as dependências novas..." -ForegroundColor Cyan
    & $python -m pip install --quiet -r requirements.txt
    if ($LASTEXITCODE -ne 0) {
        Parar ("As dependências não instalaram. Para voltar à versão anterior: " +
               "powershell -ExecutionPolicy Bypass -File scripts\atualizar.ps1 -Voltar")
    }
}

Write-Host "`nPronto: sistema na versão $destino." -ForegroundColor Green
Write-Host "Abra pelo atalho 'Iniciar sistema.cmd'. Na primeira abertura ele pode demorar um pouco (revalida as competências abertas)."
if (-not $Voltar) { Write-Host "Se algo der errado: powershell -ExecutionPolicy Bypass -File scripts\atualizar.ps1 -Voltar" }
Write-Host ""
