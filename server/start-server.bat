@echo off
setlocal
set "SERVER_DIR=%LOCALAPPDATA%\EaglerMate\server"
if not exist "%SERVER_DIR%\paper-1.12.2.jar" (
  echo Servidor ainda nao configurado.
  echo Execute primeiro: powershell -ExecutionPolicy Bypass -File server\setup-server.ps1
  pause
  exit /b 1
)
if not exist "%SERVER_DIR%\eula.txt" (
  echo EULA nao configurada. Execute novamente setup-server.ps1.
  pause
  exit /b 1
)
pushd "%SERVER_DIR%"
call run.bat
popd
endlocal
