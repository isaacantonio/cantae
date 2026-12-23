@echo off
rem Instala tudo o que o Cantae! precisa e cria os atalhos na Area de Trabalho.
rem Pode ser executado de novo sem problema: o que ja estiver instalado e mantido.
title Cantae! - instalacao
cd /d "%~dp0"

echo ============================================
echo   Cantae! - instalacao
echo ============================================
echo.
echo Isso pode levar de 10 a 30 minutos na primeira vez
echo (baixa cerca de 4 GB: Python, PyTorch e bibliotecas de IA).
echo.

where winget >nul 2>nul
if errorlevel 1 (
  echo [ERRO] O winget nao foi encontrado. Atualize o "Instalador de Aplicativo" pela Microsoft Store e tente de novo.
  goto :falhou
)

rem Pastas onde o winget e o uv colocam os programas (para usar sem reiniciar o terminal).
set "PATH=%PATH%;%LOCALAPPDATA%\Microsoft\WinGet\Links;%USERPROFILE%\.local\bin"

echo [1/4] uv (gerenciador do Python)...
where uv >nul 2>nul
if errorlevel 1 (
  winget install --id astral-sh.uv -e --silent --accept-package-agreements --accept-source-agreements
  where uv >nul 2>nul
  if errorlevel 1 (
    echo [ERRO] Nao foi possivel instalar o uv.
    goto :falhou
  )
) else (
  echo       ja instalado.
)

echo [2/4] ffmpeg (leitura e conversao de audio)...
where ffmpeg >nul 2>nul
if errorlevel 1 (
  dir /b /s "%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg*\ffmpeg.exe" >nul 2>nul
  if errorlevel 1 (
    winget install --id Gyan.FFmpeg -e --silent --accept-package-agreements --accept-source-agreements
  ) else (
    echo       ja instalado.
  )
) else (
  echo       ja instalado.
)

echo [3/4] Python, servidor e modelos de IA...
set "UV_PROJECT_ENVIRONMENT=%USERPROFILE%\.cantae\venv"
uv sync --extra ai
if errorlevel 1 (
  echo [ERRO] A instalacao das bibliotecas falhou. Verifique a internet e rode este instalador de novo.
  goto :falhou
)

rem Apaga do cache do uv as versoes antigas que nao sao mais usadas (evita acumular GB a cada atualizacao).
uv cache prune >nul 2>nul

echo [4/4] Atalhos na Area de Trabalho...
rem CANTAE_ATALHOS permite escolher outra pasta para os atalhos (usado nos testes).
powershell -NoProfile -Command "$d=$env:CANTAE_ATALHOS; if (-not $d) { $d=[Environment]::GetFolderPath('Desktop') }; $s=New-Object -ComObject WScript.Shell; foreach ($n in 'Iniciar Cantae','Iniciar Cantae (com celular)') { $l=$s.CreateShortcut($d + '\' + $n.Replace('Iniciar ','') + '.lnk'); $l.TargetPath='%~dp0' + $n + '.bat'; $l.WorkingDirectory='%~dp0'; $l.IconLocation='%~dp0web\cantae.ico,0'; $l.Description='Cantae! - karaoke com pontuacao'; $l.Save() }"
if errorlevel 1 (echo       nao foi possivel criar os atalhos; abra o "Iniciar Cantae.bat" desta pasta.) else (echo       criados: "Cantae" e "Cantae (com celular)".)

where chrome >nul 2>nul
if errorlevel 1 if not exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" if not exist "%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe" (
  echo.
  echo [AVISO] O Google Chrome nao foi encontrado. O Cantae! funciona melhor nele:
  echo         winget install Google.Chrome
)

echo.
echo ============================================
echo   Pronto! Abra o atalho "Cantae" na Area de Trabalho.
echo   A primeira musica preparada demora mais: os modelos
echo   de IA sao baixados nesse momento (cerca de 1 GB).
echo ============================================
pause
exit /b 0

:falhou
echo.
echo A instalacao nao terminou. Nada foi apagado; corrija o problema acima e rode de novo.
pause
exit /b 1
