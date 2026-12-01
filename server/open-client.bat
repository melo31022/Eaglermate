@echo off
setlocal
set "CLIENT=%LOCALAPPDATA%\EaglerMate\server\EaglercraftX_1.8_Offline_International.html"
if not exist "%CLIENT%" (
  echo Cliente nao encontrado. Execute primeiro server\setup-server.ps1.
  pause
  exit /b 1
)
start "" "%CLIENT%"
endlocal
