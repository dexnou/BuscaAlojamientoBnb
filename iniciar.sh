#!/usr/bin/env bash
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  echo "Primero ejecutá ./instalar.sh"
  exit 1
fi
echo "Abriendo el Agente de alojamientos en tu navegador (Ctrl+C para cerrar)..."
exec .venv/bin/python -m airbnb_agente web
