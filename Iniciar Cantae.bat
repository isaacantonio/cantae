@echo off
rem Inicia o servidor do Cantae! e abre o navegador. Feche esta janela para parar.
title Cantae! - servidor
cd /d "%~dp0"

set "URL=http://127.0.0.1:8765"
set "PY=%USERPROFILE%\.cantae\venv\Scripts\python.exe"
if not exist "%PY%" set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Ambiente Python nao encontrado. Veja a secao "Instalacao" do README.
  pause
  exit /b 1
)

rem Se o servidor ja estiver rodando, so abre o navegador.
powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }"
if %errorlevel%==0 (
  echo O Cantae! ja esta rodando.
  if "%CANTAE_LAN%"=="1" (
    echo Para usar o celular, feche a janela do servidor que esta aberta e abra este atalho de novo.
    pause
  )
  call :abrir
  exit /b 0
)

rem Abre o navegador quando o servidor responder.
start "" /b powershell -NoProfile -Command "for ($i=0; $i -lt 60; $i++) { try { Invoke-WebRequest -UseBasicParsing '%URL%/api/config' -TimeoutSec 1 | Out-Null; break } catch { Start-Sleep -Milliseconds 500 } }; try { Start-Process chrome '%URL%' -ErrorAction Stop } catch { Start-Process '%URL%' }"

echo Cantae! rodando em %URL%  (feche esta janela para parar)
if "%CANTAE_LAN%"=="1" echo Modo celular: se o Windows perguntar sobre o Firewall, permita em "Redes privadas".
"%PY%" -m cantae
echo.
echo O servidor parou.
pause
exit /b 0

:abrir
powershell -NoProfile -Command "try { Start-Process chrome '%URL%' -ErrorAction Stop } catch { Start-Process '%URL%' }"
exit /b 0
