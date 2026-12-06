@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Agente de alojamientos
if not exist ".venv\Scripts\python.exe" (
  echo.
  echo  Primero hace doble click en instalar.bat
  echo.
  pause
  exit /b 1
)
echo.
echo  Abriendo el Agente de alojamientos en tu navegador...
echo  Deja esta ventana abierta mientras lo uses. Para cerrarlo, cerra esta ventana.
echo.
".venv\Scripts\python.exe" -m airbnb_agente web
pause
