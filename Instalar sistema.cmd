<# :
@echo off
rem Instala o Sistema de Apoio a Fiscalizacao neste computador: Git, Python 3.12, sistema, dependencias e atalhos.
rem Pode rodar de novo: continua de onde parou. Nao apaga nada e nao guarda senha. Detalhes no INSTALAR.md.
chcp 65001 >nul
set "INSTALADOR_ARQUIVO=%~f0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "& ([ScriptBlock]::Create([IO.File]::ReadAllText($env:INSTALADOR_ARQUIVO, [Text.Encoding]::UTF8)))"
set "INSTALADOR_CODIGO=%ERRORLEVEL%"
if not "%INSTALADOR_TESTE%"=="1" pause
exit /b %INSTALADOR_CODIGO%
#>
# Só para testes (variáveis de ambiente):
#   INSTALADOR_TESTE=1         não grava variáveis do Windows nem atalhos, não pergunta nada e não usa as variáveis do usuário
#   INSTALADOR_SO_CONFERIR=1   mostra o que faria e não altera nada
#   INSTALADOR_ORIGEM, INSTALADOR_DESTINO, INSTALADOR_DADOS   trocam o repositório e as pastas
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"   # sem isso, o download no PowerShell 5.1 fica muito lento
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

$teste = $env:INSTALADOR_TESTE -eq "1"
$soConferir = $env:INSTALADOR_SO_CONFERIR -eq "1"
$origem = if ($env:INSTALADOR_ORIGEM) { $env:INSTALADOR_ORIGEM } else { "https://github.com/pedrosa150/sistema-de-auditoria.git" }
$destino = if ($env:INSTALADOR_DESTINO) { $env:INSTALADOR_DESTINO } else { Join-Path $env:USERPROFILE "sistema-glosa" }
$dadosPadrao = if ($env:INSTALADOR_DADOS) { $env:INSTALADOR_DADOS } else { Join-Path $env:USERPROFILE "fiscalizacao-dados\dados" }
$registro = Join-Path $env:TEMP "instalar-sistema.log"

# Instaladores de reserva (sem winget). Para trocar a versão, troque a URL e o SHA-256 juntos.
$gitUrl = "https://github.com/git-for-windows/git/releases/download/v2.56.1.windows.1/Git-2.56.1-64-bit.exe"
$gitSha = "c330c72e10b408cc39994bfefdb63542b0d93d21699325c3e0bd874af8a5a559"
$pyUrl = "https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe"
$pySha = "67b5635e80ea51072b87941312d00ec8927c4db9ba18938f7ad2d27b328b95fb"

function Parar($texto) {
    Write-Host "`n$texto`n" -ForegroundColor Red
    if (-not $teste -and -not $soConferir) { Write-Host "Se precisar de ajuda, mande ao Pedro uma foto desta janela. Registro: $registro`n" }
    exit 1
}
function Etapa($texto) { Write-Host "`n$texto" -ForegroundColor Cyan }
function Variavel($nome) {
    $valor = [Environment]::GetEnvironmentVariable($nome, "Process")
    if (-not $valor -and -not $teste) { $valor = [Environment]::GetEnvironmentVariable($nome, "User") }
    return $valor
}
function Gravar($nome, $valor) {
    if (-not $teste) { [Environment]::SetEnvironmentVariable($nome, $valor, "User") }
    [Environment]::SetEnvironmentVariable($nome, $valor, "Process")
}
function Recusar-Sincronizada($caminho, $oque) {
    $suspeito = $caminho -match '\\(OneDrive[^\\]*|Google ?Drive|Meu Drive|My Drive|Dropbox[^\\]*)(\\|$)'
    if ($env:OneDrive -and "$caminho\".StartsWith("$($env:OneDrive)\", [StringComparison]::OrdinalIgnoreCase)) { $suspeito = $true }
    if ($suspeito) { Parar "$oque não pode ficar em pasta sincronizada (OneDrive, Google Drive, Dropbox): $caminho" }
}
function Achar-Git {
    $c = Get-Command git.exe -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($c) { return $c.Source }
    foreach ($p in "$env:ProgramFiles\Git\cmd\git.exe", "$env:LOCALAPPDATA\Programs\Git\cmd\git.exe") { if (Test-Path $p) { return $p } }
}
function Achar-Python {
    # sem depender do PATH (que só muda em janelas novas) e sem o Python da Microsoft Store
    foreach ($raizReg in "HKCU:", "HKLM:") {
        $chave = "$raizReg\Software\Python\PythonCore\3.12\InstallPath"
        if (Test-Path $chave) {
            $pasta = (Get-Item $chave).GetValue("")
            if ($pasta -and $pasta -notmatch "WindowsApps") {
                $exe = Join-Path $pasta "python.exe"
                if (Test-Path $exe) { return $exe }
            }
        }
    }
    foreach ($p in "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe", "$env:ProgramFiles\Python312\python.exe") { if (Test-Path $p) { return $p } }
}
function Pelo-Winget($id) {
    if (-not (Get-Command winget.exe -ErrorAction SilentlyContinue)) { return }
    & winget.exe install --id $id -e --source winget --scope user --silent --accept-package-agreements --accept-source-agreements --disable-interactivity | Out-Host
}
function Pelo-Site($nome, $url, $sha, $argumentos) {
    Write-Host "Baixando o instalador oficial do $nome..."
    $pasta = Join-Path $env:TEMP ("instalador-" + [Guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory $pasta | Out-Null
    try {
        $arquivo = Join-Path $pasta "instalador.exe"
        Invoke-WebRequest -UseBasicParsing $url -OutFile $arquivo
        if ((Get-FileHash $arquivo -Algorithm SHA256).Hash -ne $sha) { Parar "O download do $nome veio diferente do oficial. Nada foi instalado dele." }
        if ((Get-AuthenticodeSignature $arquivo).Status -ne "Valid") { Parar "A assinatura do instalador do $nome não é válida. Nada foi instalado dele." }
        $p = Start-Process $arquivo -ArgumentList $argumentos -Wait -PassThru
        Write-Host "Instalador do $nome terminou (código $($p.ExitCode))."
    } finally { Remove-Item -LiteralPath $pasta -Recurse -Force -ErrorAction SilentlyContinue }
}
function Conferir-Origem($git) {
    $origemAtual = & $git -C $destino remote get-url origin
    if ($origemAtual -ne $origem) { Parar "A pasta $destino é de outro repositório ($origemAtual). Fale com o Pedro." }
}

function Instalar {
    Write-Host "Instalação do Sistema de Apoio à Fiscalização"

    # 1. Conferências (nada é alterado aqui)
    if (-not [Environment]::Is64BitOperatingSystem -or [Environment]::OSVersion.Version.Major -lt 10) { Parar "O sistema precisa de Windows 10 ou 11 de 64 bits." }
    $eu = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    if (-not $teste -and $eu.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        Parar "Não rode como administrador: feche esta janela e dê só um duplo clique no arquivo." }
    if (Variavel "FISCALIZACAO_DB") { Parar "Este computador já tem dados da organização antiga (FISCALIZACAO_DB). Fale com o Pedro antes de instalar." }
    $dados = Variavel "FISCALIZACAO_DADOS"
    $gravarDados = -not $dados
    if ($gravarDados) { $dados = $dadosPadrao }
    Recusar-Sincronizada $dados "A pasta dos dados"
    Recusar-Sincronizada $destino "A pasta do sistema"
    if ("$dados\".StartsWith("$destino\", [StringComparison]::OrdinalIgnoreCase)) { Parar "A pasta dos dados não pode ficar dentro da pasta do sistema: $dados" }

    $git = Achar-Git
    $python = Achar-Python
    $jaClonado = Test-Path (Join-Path $destino ".git")
    if (-not $jaClonado -and (Test-Path $destino) -and (Get-ChildItem -LiteralPath $destino -Force | Select-Object -First 1)) {
        Parar "A pasta $destino já existe e não é o sistema instalado pelo Git. Nada foi apagado: renomeie essa pasta e rode de novo." }
    if ($jaClonado -and $git) { Conferir-Origem $git }

    if ($soConferir) {
        Write-Host "Só conferir: nada será alterado."
        Write-Host "Git: $(if ($git) { $git } else { 'seria instalado' })"
        Write-Host "Python 3.12: $(if ($python) { $python } else { 'seria instalado' })"
        Write-Host "Sistema: $destino $(if ($jaClonado) { '(já baixado)' } else { '(seria baixado)' })"
        Write-Host "Dados: $dados"
        return
    }
    if (-not $teste) { Start-Transcript -Path $registro -Force | Out-Null }

    # 2. Nome
    $nome = Variavel "FISCALIZACAO_USUARIO"
    $gravarNome = -not $nome
    while (-not $nome) {
        if ($teste) { Parar "Falta FISCALIZACAO_USUARIO." }
        $nome = (Read-Host "`nSeu nome completo (aparece como autor das suas decisões)").Trim()
        if ($nome -and (Read-Host "Confirma '$nome'? (s/n)") -notmatch '^[sS]') { $nome = $null }
    }

    # 3. Git
    Etapa "1/5  Git"
    if (-not $git) { Pelo-Winget "Git.Git"; $git = Achar-Git }
    if (-not $git) { Pelo-Site "Git" $gitUrl $gitSha "/VERYSILENT /NORESTART /SP- /SUPPRESSMSGBOXES /CURRENTUSER"; $git = Achar-Git }
    if (-not $git) { Parar "O Git não instalou. Se o computador for da SES, peça à TI para instalar o Git e rode este arquivo de novo." }
    $env:PATH = (Split-Path $git) + ";" + $env:PATH
    Write-Host "Pronto: $git"

    # 4. Python
    Etapa "2/5  Python 3.12"
    if (-not $python) { Pelo-Winget "Python.Python.3.12"; $python = Achar-Python }
    if (-not $python) { Pelo-Site "Python" $pyUrl $pySha "/quiet InstallAllUsers=0 InstallLauncherAllUsers=0 PrependPath=1"; $python = Achar-Python }
    if (-not $python) { Parar "O Python 3.12 não instalou. Se o computador for da SES, peça à TI para instalar o Python 3.12 e rode este arquivo de novo." }
    Write-Host "Pronto: $python"

    # 5. Sistema. Instalação já completa não muda de versão aqui: isso é do "Atualizar sistema.cmd", que faz backup antes.
    Etapa "3/5  Sistema"
    if (-not $jaClonado) {
        if (-not $teste) { Write-Host "Se o navegador abrir pedindo o GitHub, entre com a conta que recebeu o convite do Pedro." }
        & $git clone --quiet --no-checkout $origem $destino
        if ($LASTEXITCODE -ne 0) {
            Parar "Não consegui baixar o sistema. Confira a internet, se você aceitou o convite do GitHub e se entrou com a conta certa. Depois rode de novo." }
    } else { Conferir-Origem $git }
    if (-not (Test-Path (Join-Path $destino ".git\index"))) {   # clone novo, ou interrompido antes de escolher a versão
        & $git -C $destino fetch --quiet --tags origin
        if ($LASTEXITCODE -ne 0) { Parar "Não consegui buscar as versões do sistema. Confira a internet e rode de novo." }
        $tag = & $git -C $destino tag --list "v*" --sort=-v:refname | Select-Object -First 1
        if (-not $tag) { Parar "Nenhuma versão liberada ainda. Fale com o Pedro." }
        & $git -C $destino -c advice.detachedHead=false checkout --quiet $tag
        if ($LASTEXITCODE -ne 0) { Parar "Não consegui preparar a versão $tag. Fale com o Pedro." }
    }
    if (-not (Test-Path (Join-Path $destino "app.py"))) { Parar "A pasta $destino está incompleta. Nada foi apagado: renomeie essa pasta e rode de novo." }
    Write-Host "Pronto: $destino, versão $(& $git -C $destino describe --tags --always)"

    # 6. Componentes
    Etapa "4/5  Componentes (pode levar alguns minutos)"
    $venv = Join-Path $destino ".venv"
    $pyVenv = Join-Path $venv "Scripts\python.exe"
    if (Test-Path $pyVenv) {
        $versao = & $pyVenv -c "import sys; print(sys.version_info[0] * 100 + sys.version_info[1])"
        if ($versao -ne "312") { Parar "A pasta $venv não usa o Python 3.12. Nada foi apagado: renomeie essa pasta e rode de novo." }
    }
    & $python -m venv $venv   # também completa uma .venv interrompida
    if ($LASTEXITCODE -ne 0) { Parar "Não consegui criar a pasta $venv. Se o sistema estiver aberto, feche e rode de novo." }
    & $pyVenv -m pip install --quiet --disable-pip-version-check -r (Join-Path $destino "requirements.txt")
    if ($LASTEXITCODE -ne 0) { Parar "Os componentes não instalaram. Confira a internet e rode de novo: ele continua daqui." }
    & $pyVenv -c "import streamlit, pandas, openpyxl, yaml, authlib, httpx"
    if ($LASTEXITCODE -ne 0) { Parar "Os componentes instalaram com defeito. Fale com o Pedro." }
    Write-Host "Pronto."

    # 7. Variáveis e atalhos
    Etapa "5/5  Configuração e atalhos"
    if ($gravarDados) { Gravar "FISCALIZACAO_DADOS" $dados }
    if ($gravarNome) { Gravar "FISCALIZACAO_USUARIO" $nome }
    if (-not $teste) {
        $shell = New-Object -ComObject WScript.Shell
        foreach ($a in "Iniciar sistema", "Atualizar sistema") {
            $atalho = $shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath("Desktop")) "$a.lnk"))
            $atalho.TargetPath = Join-Path $destino "$a.cmd"
            $atalho.WorkingDirectory = $destino
            $atalho.Save()
        }
    }
    Write-Host "Dados em: $dados"
    Write-Host "`nInstalação concluída. Para abrir o sistema: duplo clique em 'Iniciar sistema', na Área de Trabalho." -ForegroundColor Green
    if (-not $teste -and (Read-Host "Abrir agora? (s/n)") -match '^[sS]') { Start-Process (Join-Path $destino "Iniciar sistema.cmd") -WorkingDirectory $destino }
}

try { Instalar } catch { Parar "Erro inesperado: $($_.Exception.Message)" }
exit 0
