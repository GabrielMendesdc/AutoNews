@echo off
title Conflito Ira 2026 - Servidor Local

echo.
echo  Conflito Ira 2026
echo  ====================================
echo.

where cloudflared >nul 2>&1
if errorlevel 1 (
    echo  [ERRO] cloudflared nao encontrado.
    echo  Instale com: winget install Cloudflare.cloudflared
    echo.
    pause
    exit /b 1
)

where python >nul 2>&1
if errorlevel 1 (
    echo  [ERRO] Python nao encontrado.
    pause
    exit /b 1
)

set PORT=8080

echo  Subindo servidor local na porta %PORT%...
start "Servidor HTTP" /min python -m http.server %PORT%

timeout /t 2 /nobreak > nul

echo  Subindo Cloudflare Tunnel...
echo.
echo  ====================================
echo  Aguarde a URL aparecer abaixo.
echo  Compartilhe com seus amigos!
echo  (a URL muda a cada vez que rodar)
echo  ====================================
echo.

cloudflared --no-autoupdate tunnel --url http://localhost:%PORT%

echo.
echo  Encerrando servidor...
for /f "tokens=5" %%a in ('netstat -aon ^| find ":%PORT%" ^| find "LISTENING"') do (
    taskkill /PID %%a /F >nul 2>&1
)

echo  Servidor encerrado.
pause
