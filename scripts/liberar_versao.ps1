# Libera uma versão para o auditor (plano de 26/11/2026, Parte B). Usado pelo Pedro.
#
# O auditor só recebe versões liberadas (tags vAAAA.MM.DD), nunca o trabalho do dia. Este script:
#   1. recusa se houver arquivo alterado e não commitado;
#   2. roda o comando oficial de testes (scripts\testar.ps1, com todos os gabaritos) e recusa se falhar;
#   3. pede o texto do que mudou, em linguagem de auditor, e grava no topo do NOVIDADES.md;
#   4. faz o commit do NOVIDADES.md, cria a tag e envia branch e tag para o GitHub.
# Depois, o auditor roda o atalho "Atualizar sistema.cmd".
#
# Uso (na pasta do sistema, na branch main):
#   powershell -ExecutionPolicy Bypass -File scripts\liberar_versao.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\liberar_versao.ps1 -Texto "Nova regra X; correção Y"
# No -Texto, NÃO use aspas duplas dentro do texto: o Windows corta o texto nelas (aconteceu na v2026.11.26).
# Para citar um nome, use aspas simples ou escreva o texto quando o script perguntar (sem -Texto).
param([string]$Texto)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8   # acentos do git (NOVIDADES.md) e das mensagens
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz

function Parar($t) { Write-Host "`n$t`n" -ForegroundColor Red; exit 1 }
function RodarGit { & git.exe @args; if ($LASTEXITCODE -ne 0) { Parar "O git falhou ao rodar: git $args" } }

if (& git.exe status --porcelain) { Parar "Há arquivos alterados e não commitados. Faça o commit (ou descarte) antes de liberar." }
$branch = (& git.exe branch --show-current)
if ($branch -ne "main") {
    $r = Read-Host "Você está na branch '$branch', não na main. Liberar mesmo assim? (s/n)"
    if ($r -notmatch '^[sS]') { exit 0 }
}

Write-Host "`nRodando os testes (com os gabaritos)..." -ForegroundColor Cyan
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "testar.ps1")
if ($LASTEXITCODE -ne 0) { Parar "Os testes falharam: a versão NÃO foi liberada." }

$base = "v" + (Get-Date -Format "yyyy.MM.dd")
$tag = $base
$n = 2
while (& git.exe tag --list $tag) { $tag = "$base.$n"; $n++ }

if (-not $Texto) {
    Write-Host "`nO que mudou nesta versão? Escreva para o auditor (uma linha por novidade; linha vazia termina):"
    $linhas = @()
    while ($true) { $l = Read-Host "-"; if (-not $l) { break }; $linhas += $l }
    if (-not $linhas) { Parar "Sem texto de novidades: a versão NÃO foi liberada." }
} else {
    $linhas = $Texto -split ";\s*" | Where-Object { $_ }
}

$arquivo = Join-Path $raiz "NOVIDADES.md"
$cabecalho = "# Novidades do sistema`n`nVersões liberadas para uso, da mais nova para a mais antiga.`n"
# tira o cabeçalho antigo (com qualquer quebra de linha: o git pode ter trocado LF por CRLF) antes de juntar
$anterior = if (Test-Path $arquivo) {
    ((Get-Content $arquivo -Raw -Encoding utf8) -replace '(?s)^\s*#\s*Novidades do sistema.*?mais antiga\.\s*', '') -replace "`r`n", "`n"
} else { "" }
$bloco = "`n## $tag ($(Get-Date -Format 'dd/MM/yyyy'))`n`n" + (($linhas | ForEach-Object { "- $_" }) -join "`n") + "`n"
$resto = $anterior.Trim("`n")
Set-Content -Path $arquivo -Value ($cabecalho + $bloco + $(if ($resto) { "`n" + $resto + "`n" } else { "" })) -Encoding utf8 -NoNewline

RodarGit add NOVIDADES.md
RodarGit commit --quiet -m "Versão $tag"
RodarGit tag -a $tag -m "Versão $tag"
Write-Host "`nEnviando para o GitHub..." -ForegroundColor Cyan
RodarGit push --quiet origin HEAD
RodarGit push --quiet origin $tag
Write-Host "`nVersão $tag liberada. O auditor atualiza pelo atalho 'Atualizar sistema.cmd'.`n" -ForegroundColor Green
