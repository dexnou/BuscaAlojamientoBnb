#!/usr/bin/env bash
# Instalación para macOS / Linux
set -e
cd "$(dirname "$0")"

echo "== Agente de alojamientos: instalación =="

PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
    PY="$c"; break
  fi
done
if [ -z "$PY" ]; then
  echo "No encontré Python 3.10 o superior."
  echo "macOS: instalalo desde https://www.python.org/downloads/ (o con 'brew install python')."
  exit 1
fi
echo "[1/3] Python: $PY"

[ -x .venv/bin/python ] || "$PY" -m venv .venv
echo "[2/3] Instalando dependencias..."
.venv/bin/python -m pip install --upgrade pip --quiet
.venv/bin/python -m pip install -r requirements.txt --quiet
echo "[3/3] Descargando Chromium (una sola vez)..."
.venv/bin/python -m playwright install chromium
chmod +x iniciar.sh
echo
echo "Listo. Para usarlo: ./iniciar.sh"
