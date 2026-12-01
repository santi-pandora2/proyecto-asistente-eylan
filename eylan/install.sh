#!/usr/bin/env sh
# Instalación automática de Eylan para Linux/Kali (compatible con sh/bash).
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$SCRIPT_DIR"

RUN_APP=1
ENABLE_AUTOSTART=0
INSTALL_SYSTEM_DEPS=0
INSTALL_OLLAMA=0

for arg in "$@"; do
  case "$arg" in
    --no-run) RUN_APP=0 ;;
    --autostart) ENABLE_AUTOSTART=1 ;;
    --system) INSTALL_SYSTEM_DEPS=1 ;;
    --ollama) INSTALL_OLLAMA=1 ;;
    -h|--help)
      cat <<'HELP'
Uso: ./install.sh [opciones]

  --no-run     Instala pero no inicia Eylan.
  --autostart  Añade Eylan al inicio automático de sesión.
  --system     Instala dependencias opcionales con sudo (apt).
  --ollama     Instala Ollama y descarga el modelo llama3.2 (puede tardar).
  -h, --help   Muestra esta ayuda.
HELP
      exit 0
      ;;
    *)
      echo "Opción desconocida: $arg"
      exit 1
      ;;
  esac
done

if ! command -v python3 >/dev/null 2>&1; then
  echo "ERROR: falta python3. Instálalo con: sudo apt install -y python3 python3-venv python3-pip"
  exit 1
fi

if ! python3 -m venv --help >/dev/null 2>&1; then
  echo "ERROR: falta el módulo venv. Instálalo con: sudo apt install -y python3-venv"
  exit 1
fi

echo "==> Creando entorno virtual..."
if [ ! -d .venv ]; then
  python3 -m venv .venv
fi

VENV_PY=".venv/bin/python"

echo "==> Actualizando pip..."
"$VENV_PY" -m pip install --upgrade pip >/dev/null

echo "==> Instalando dependencias de Python..."
"$VENV_PY" -m pip install -r requirements.txt

if [ ! -f .env ]; then
  echo "==> Creando .env desde .env.example..."
  cp .env.example .env
fi

echo "==> Comprobando dependencias opcionales..."
MISSING=""
if ! command -v espeak-ng >/dev/null 2>&1; then
  MISSING="espeak-ng"
fi

if [ -n "$MISSING" ]; then
  echo "Opcional: falta $MISSING (solo se usa como respaldo si Edge TTS falla)."
  echo "Puedes instalarlo con: sudo apt install -y $MISSING"
  if [ "$INSTALL_SYSTEM_DEPS" -eq 1 ]; then
    echo "==> Instalando dependencias opcionales con sudo..."
    sudo apt-get update
    # shellcheck disable=SC2086
    sudo apt-get install -y $MISSING
  fi
else
  echo "Dependencias opcionales OK."
fi

echo "==> Comprobando IA local (Ollama)..."
if command -v ollama >/dev/null 2>&1; then
  if ! ollama list 2>/dev/null | grep -qi "llama3.2"; then
    echo "Ollama está instalado, pero falta el modelo llama3.2."
    if [ "$INSTALL_OLLAMA" -eq 1 ]; then
      echo "==> Descargando modelo llama3.2..."
      ollama pull llama3.2
    else
      echo "Ejecuta: ollama pull llama3.2   (o usa ./install.sh --ollama)"
    fi
  else
    echo "Ollama y llama3.2 listos."
  fi
else
  echo "Ollama no está instalado. Eylan funcionará, pero sin IA local."
  if [ "$INSTALL_OLLAMA" -eq 1 ]; then
    echo "==> Instalando Ollama..."
    if command -v curl >/dev/null 2>&1; then
      curl -fsSL https://ollama.com/install.sh | sh
      echo "==> Descargando modelo llama3.2..."
      ollama pull llama3.2
    else
      echo "No se encontró curl. Instala Ollama manualmente desde https://ollama.com/"
    fi
  else
    echo "Instálalo desde https://ollama.com/ o ejecuta: ./install.sh --ollama"
  fi
fi

if [ "$ENABLE_AUTOSTART" -eq 1 ]; then
  echo "==> Activando inicio automático..."
  "$VENV_PY" tools/autostart.py enable || true
fi

echo "==> Instalación terminada."
if [ "$RUN_APP" -eq 1 ]; then
  echo "==> Iniciando Eylan..."
  exec ./run.sh
else
  echo "Puedes iniciar Eylan con: ./run.sh"
fi
