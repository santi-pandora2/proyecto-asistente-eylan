@echo off
setlocal
cd /d "%~dp0"

set "RUN_APP=1"
if /I "%~1"=="--no-run" set "RUN_APP=0"
if /I "%~1"=="--autostart" set "AUTOSTART=1"

where py >nul 2>nul
if errorlevel 1 (
  where python >nul 2>nul
  if errorlevel 1 (
    echo ERROR: Python no esta instalado. Instala Python 3.10+ desde https://www.python.org/
    pause
    exit /b 1
  )
  set "PY=python"
) else (
  set "PY=py -3"
)

echo ==^> Creando entorno virtual...
if not exist ".venv\Scripts\python.exe" (
  %PY% -m venv .venv
)

echo ==^> Actualizando pip...
".venv\Scripts\python.exe" -m pip install --upgrade pip

echo ==^> Instalando dependencias de Python...
".venv\Scripts\python.exe" -m pip install -r requirements.txt

if not exist ".env" (
  echo ==^> Creando .env desde .env.example...
  copy /Y ".env.example" ".env" >nul
)

echo ==^> Comprobando IA local (Ollama)...
where ollama >nul 2>nul
if errorlevel 1 (
  echo Ollama no esta instalado. Eylan funcionara, pero sin IA local.
  echo Instalalo desde: https://ollama.com/  y luego: ollama pull llama3.2
) else (
  ollama list | findstr /I "llama3.2" >nul
  if errorlevel 1 (
    echo Ollama esta instalado, pero falta el modelo llama3.2.
    echo Ejecuta: ollama pull llama3.2
  ) else (
    echo Ollama y llama3.2 listos.
  )
)

if defined AUTOSTART (
  echo ==^> Activando inicio automatico...
  ".venv\Scripts\python.exe" tools\autostart.py enable
)

echo ==^> Instalacion terminada.
if "%RUN_APP%"=="1" (
  echo ==^> Iniciando Eylan...
  ".venv\Scripts\python.exe" main.py
) else (
  echo Puedes iniciar Eylan con: run.bat
)
