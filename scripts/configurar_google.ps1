# Configura o login com Google nos dois sistemas, guardando os segredos FORA do OneDrive e do repositório.
#
# - Streamlit: grava C:\Users\<você>\.streamlit\secrets.toml (arquivo global do Streamlit)
# - Sistema web: grava variáveis de ambiente do seu usuário do Windows
#
# Uso (no PowerShell, na pasta do projeto):   powershell -ExecutionPolicy Bypass -File scripts\configurar_google.ps1
# Pede o ID do cliente e a chave secreta (digitada escondida). Gera sozinho os textos aleatórios de cookie e sessão.

param([string]$Admin = "pdroliveirasilvarodrigues@gmail.com")

$ErrorActionPreference = "Stop"

function Novo-Segredo {
    $bytes = New-Object byte[] 32
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    -join ($bytes | ForEach-Object { $_.ToString("x2") })
}

$id = (Read-Host "Cole o ID do cliente (termina em .apps.googleusercontent.com)").Trim()
if ($id -notmatch '\.apps\.googleusercontent\.com$') { throw "Esse não parece um ID do cliente do Google." }
$seguro = Read-Host "Cole a chave secreta do cliente (não aparece na tela)" -AsSecureString
$segredo = [System.Net.NetworkCredential]::new("", $seguro).Password.Trim()
if ($segredo.Length -lt 10) { throw "Chave secreta vazia ou curta demais." }

# ---- Streamlit: secrets.toml global (UTF-8 sem BOM, que o leitor de TOML exige)
$pasta = Join-Path $HOME ".streamlit"
New-Item -ItemType Directory -Force $pasta | Out-Null
$arquivo = Join-Path $pasta "secrets.toml"
if (Test-Path $arquivo) {
    $resp = Read-Host "Já existe $arquivo. Substituir? (s/n)"
    if ($resp -ne "s") { throw "Nada foi alterado." }
}
$toml = @"
[auth]
redirect_uri = "http://127.0.0.1:8501/oauth2callback"
cookie_secret = "$(Novo-Segredo)"
client_id = "$id"
client_secret = "$segredo"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"

[acesso]
admins = ["$Admin"]
"@
[System.IO.File]::WriteAllText($arquivo, $toml, (New-Object System.Text.UTF8Encoding($false)))
Write-Host "Streamlit: gravado $arquivo"

# ---- Sistema web: variáveis de ambiente do usuário
[Environment]::SetEnvironmentVariable("GOOGLE_CLIENT_ID", $id, "User")
[Environment]::SetEnvironmentVariable("GOOGLE_CLIENT_SECRET", $segredo, "User")
[Environment]::SetEnvironmentVariable("FISCALIZACAO_SESSAO", (Novo-Segredo), "User")
[Environment]::SetEnvironmentVariable("FISCALIZACAO_ADMINS", $Admin, "User")
Write-Host "Sistema web: variáveis GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, FISCALIZACAO_SESSAO e FISCALIZACAO_ADMINS gravadas."
Write-Host ""
Write-Host "Feche e abra de novo o terminal (ou o VS Code) para as variáveis valerem."
