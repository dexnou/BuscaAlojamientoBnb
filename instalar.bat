@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Instalando Agente de alojamientos

echo.
echo  ===============================================
echo    Agente de alojamientos - instalacion
echo  ===============================================
echo.

rem --- 1. Python ------------------------------------------------------------
call :buscar_python
if not defined PY (
  echo  No encontre Python 3.10 o superior. Lo instalo con winget...
  echo  ^(si Windows te pide permiso, acepta^)
  echo.
  winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
  call :buscar_python
)
if not defined PY (
  echo.
  echo  [ERROR] No pude instalar Python automaticamente.
  echo  Instalalo a mano desde https://www.python.org/downloads/
  echo  IMPORTANTE: en el instalador marca la casilla "Add python.exe to PATH".
  echo  Despues volve a ejecutar instalar.bat
  echo.
  pause
  exit /b 1
)
echo  [1/4] Python encontrado: %PY%

rem --- 2. Entorno virtual ---------------------------------------------------
if exist ".venv\Scripts\python.exe" (
  echo  [2/4] Entorno ya creado, lo reutilizo
) else (
  echo  [2/4] Creando entorno...
  %PY% -m venv .venv || goto :error
)

rem --- 3. Dependencias + navegador ------------------------------------------
echo  [3/4] Instalando dependencias ^(puede tardar unos minutos^)...
".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet --disable-pip-version-check
".venv\Scripts\python.exe" -m pip install -r requirements.txt --quiet --disable-pip-version-check || goto :error
echo        Descargando el navegador Chromium ^(~150 MB, una sola vez^)...
".venv\Scripts\python.exe" -m playwright install chromium || goto :error

rem --- 4. Acceso directo en el escritorio -----------------------------------
if not defined AGENTE_SIN_ACCESO (
  powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Agente de alojamientos.lnk');" ^
    "$s.TargetPath='%~dp0iniciar.bat'; $s.WorkingDirectory='%~dp0'; $s.IconLocation='%SystemRoot%\System32\shell32.dll,13'; $s.Save()" >nul 2>&1
  echo  [4/4] Acceso directo "Agente de alojamientos" creado en el escritorio
) else (
  echo  [4/4] Acceso directo omitido
)

echo.
echo  ===============================================
echo    Listo! Para usarlo: doble click en iniciar.bat
echo    ^(o en el acceso directo del escritorio^)
echo  ===============================================
echo.
if not defined AGENTE_SIN_PAUSA pause
exit /b 0

:error
echo.
echo  [ERROR] Algo fallo durante la instalacion. Revisa el mensaje de arriba.
echo  Si no sabes que hacer, sacale una captura y pasasela a quien te compartio esto.
echo.
pause
exit /b 1

rem --- Busca un Python 3.10+ ------------------------------------------------
:buscar_python
set "PY="
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1 && (set "PY=py -3" & goto :eof)
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1 && (set "PY=python" & goto :eof)
for %%V in (313 312 311 310) do (
  if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" (
    set PY="%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
    goto :eof
  )
)
goto :eof
