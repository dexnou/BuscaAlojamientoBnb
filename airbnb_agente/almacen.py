"""Guardado de búsquedas en disco: data/busquedas/<id>/{parametros,progreso,resultado}.json"""

from __future__ import annotations

import json
import os
import re
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any

from .modelos import RAIZ, Busqueda

DATA = RAIZ / "data"
BUSQUEDAS = DATA / "busquedas"
CACHE = DATA / "cache"


def _slug(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    t = re.sub(r"[^a-zA-Z0-9]+", "-", t).strip("-").lower()
    return t[:40] or "busqueda"


def escribir_json(ruta: Path, datos: Any) -> None:
    """Escritura atómica (el frontend puede estar leyendo el archivo)."""
    tmp = ruta.with_suffix(ruta.suffix + ".tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    for _ in range(20):
        try:
            os.replace(tmp, ruta)
            return
        except PermissionError:  # Windows: archivo abierto por otro proceso
            time.sleep(0.1)
    os.replace(tmp, ruta)


def leer_json(ruta: Path, default: Any = None) -> Any:
    for _ in range(5):
        try:
            return json.loads(ruta.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return default
        except (json.JSONDecodeError, PermissionError):
            time.sleep(0.1)
    return default


def nueva_carpeta(b: Busqueda) -> Path:
    BUSQUEDAS.mkdir(parents=True, exist_ok=True)
    nombre = f"{datetime.now():%Y%m%d-%H%M%S}-{_slug(b.titulo())}"
    carpeta = BUSQUEDAS / nombre
    carpeta.mkdir()
    escribir_json(carpeta / "parametros.json", b.model_dump(mode="json"))
    return carpeta


class Progreso:
    """Estado de una búsqueda en curso, visible desde el frontend."""

    def __init__(self, carpeta: Path, eco: bool = True):
        self.ruta = carpeta / "progreso.json"
        self.eco = eco
        self.datos: dict[str, Any] = {
            "estado": "ejecutando",
            "mensaje": "Arrancando…",
            "porcentaje": 0,
            "encontrados": 0,
            "pid": os.getpid(),
            "inicio": datetime.now().isoformat(timespec="seconds"),
            "actualizado": time.time(),
            "log": [],
        }
        self._guardar()

    def _guardar(self) -> None:
        self.datos["actualizado"] = time.time()
        escribir_json(self.ruta, self.datos)

    def log(self, msg: str) -> None:
        if self.eco:
            try:
                print(msg, flush=True)
            except UnicodeEncodeError:
                print(msg.encode("ascii", "replace").decode(), flush=True)
        self.datos["log"] = (self.datos["log"] + [f"{datetime.now():%H:%M:%S} {msg}"])[-300:]
        self._guardar()

    def avance(self, porcentaje: float | None = None, mensaje: str | None = None, **extra) -> None:
        if porcentaje is not None:
            self.datos["porcentaje"] = round(max(0, min(100, porcentaje)), 1)
        if mensaje:
            self.datos["mensaje"] = mensaje
        self.datos.update(extra)
        self._guardar()

    def terminar(self, estado: str, mensaje: str) -> None:
        self.datos.update(estado=estado, mensaje=mensaje, fin=datetime.now().isoformat(timespec="seconds"))
        if estado == "terminada":
            self.datos["porcentaje"] = 100
        self.log(mensaje)


def listar() -> list[dict]:
    if not BUSQUEDAS.exists():
        return []
    salida = []
    for carpeta in sorted(BUSQUEDAS.iterdir(), reverse=True):
        if not carpeta.is_dir():
            continue
        params = leer_json(carpeta / "parametros.json", {}) or {}
        prog = leer_json(carpeta / "progreso.json", {}) or {}
        res = leer_json(carpeta / "resultado.json", None)
        resumen = (res or {}).get("resumen", {})
        salida.append(
            {
                "id": carpeta.name,
                "titulo": (res or {}).get("titulo") or params.get("nombre") or carpeta.name,
                "estado": prog.get("estado", "desconocido"),
                "porcentaje": prog.get("porcentaje", 0),
                "mensaje": prog.get("mensaje"),
                "inicio": prog.get("inicio"),
                "actualizado": prog.get("actualizado"),
                "total": resumen.get("visibles"),
                "con_resenas": resumen.get("con_resenas"),
                "sin_resenas": resumen.get("sin_resenas"),
                "parametros": params,
            }
        )
    return salida
