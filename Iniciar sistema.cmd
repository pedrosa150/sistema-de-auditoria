@echo off
rem Abre o Sistema de Apoio a Fiscalizacao SEM LOGIN, so neste computador (endereco 127.0.0.1).
rem O modo sem login vale so para esta janela; nada e gravado nas variaveis do Windows.
rem Na publicacao (servidor), o sistema NAO e aberto por este atalho: la vale o login com Google.
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo.
    echo  Falta instalar o sistema nesta pasta ^(.venv nao encontrada^). Rode o Instalar sistema.cmd.
    echo.
    pause
    exit /b 1
)

if "%FISCALIZACAO_DADOS%"=="" (
    echo.
    echo  Falta dizer onde ficam os dados ^(variavel FISCALIZACAO_DADOS^).
    echo  Os dados de pacientes nunca ficam dentro da pasta do sistema. Rode o Instalar sistema.cmd.
    echo.
    pause
    exit /b 1
)

set FISCALIZACAO_SEM_LOGIN=1
echo.
echo  Abrindo o sistema sem login ^(so neste computador^). Dados em: %FISCALIZACAO_DADOS%
echo  Para fechar o sistema, feche esta janela.
echo.
".venv\Scripts\python.exe" -m streamlit run app.py --server.address 127.0.0.1 --server.headless false --server.showEmailPrompt false
pause
