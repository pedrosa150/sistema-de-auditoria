@echo off
rem Atualiza o sistema para a versao liberada mais nova (faz backup dos bancos antes). Feche o sistema primeiro.
chcp 65001 >nul
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\atualizar.ps1" %*
pause
