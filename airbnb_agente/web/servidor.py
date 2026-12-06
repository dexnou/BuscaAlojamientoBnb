"""Servidor local: sirve el frontend y lanza búsquedas como procesos aparte."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from .. import filtros
from ..almacen import BUSQUEDAS, escribir_json, leer_json, listar, nueva_carpeta
from ..modelos import RAIZ, Busqueda, cargar_zonas

ESTATICOS = Path(__file__).parent / "static"
app = FastAPI(title="Airbnb Agente")
app.mount("/static", StaticFiles(directory=ESTATICOS), name="static")

procesos: dict[str, subprocess.Popen] = {}
_RE_ID = re.compile(r"^[\w.-]+$")


def _carpeta(id_: str) -> Path:
    if not _RE_ID.match(id_) or not (BUSQUEDAS / id_).is_dir():
        raise HTTPException(404, "Búsqueda no encontrada")
    return BUSQUEDAS / id_


def _revisar_estado(id_: str, prog: dict) -> dict:
    """Marca como interrumpidas las búsquedas cuyo proceso ya no existe."""
    if prog.get("estado") != "ejecutando":
        return prog
    proc = procesos.get(id_)
    vivo = proc is not None and proc.poll() is None
    if vivo:
        return prog
    if proc is not None and proc.returncode not in (0, None):
        prog.update(estado="error", mensaje=f"El proceso terminó con código {proc.returncode} (ver consola.log)")
    elif time.time() - (prog.get("actualizado") or 0) > 150:
        prog.update(estado="interrumpida", mensaje="La búsqueda se interrumpió (¿se cerró el servidor?)")
    else:
        return prog
    escribir_json(BUSQUEDAS / id_ / "progreso.json", prog)
    return prog


def _lanzar(b: Busqueda) -> str:
    carpeta = nueva_carpeta(b)
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    consola = open(carpeta / "consola.log", "w", encoding="utf-8")
    procesos[carpeta.name] = subprocess.Popen(
        [sys.executable, "-m", "airbnb_agente", "buscar",
         "--config", str(carpeta / "parametros.json"), "--carpeta", str(carpeta)],
        cwd=RAIZ, stdout=consola, stderr=subprocess.STDOUT, creationflags=flags,
        env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"},
    )
    escribir_json(carpeta / "progreso.json", {
        "estado": "ejecutando", "mensaje": "Abriendo el navegador…", "porcentaje": 0,
        "encontrados": 0, "actualizado": time.time(), "log": [],
    })
    return carpeta.name


@app.get("/")
def inicio():
    return FileResponse(ESTATICOS / "index.html")


@app.get("/api/opciones")
def opciones():
    zonas = [{"clave": k, "descripcion": v["descripcion"], "lugares": v["lugares"]} for k, v in cargar_zonas().items()]
    return {**filtros.opciones(), "zonas": zonas}


@app.get("/api/busquedas")
def busquedas():
    out = []
    for s in listar():
        prog = _revisar_estado(s["id"], {"estado": s["estado"], "actualizado": s["actualizado"],
                                         "mensaje": s["mensaje"], "porcentaje": s["porcentaje"]})
        s.update(estado=prog["estado"], mensaje=prog.get("mensaje"))
        out.append(s)
    return out


@app.post("/api/busquedas")
def crear(datos: dict = Body(...)):
    try:
        b = Busqueda(**datos)
    except ValidationError as e:
        errores = [f"{'.'.join(str(x) for x in err['loc']) or 'general'}: {err['msg']}" for err in e.errors()]
        return JSONResponse({"errores": errores}, status_code=422)
    return {"id": _lanzar(b)}


@app.get("/api/busquedas/{id_}")
def ver(id_: str):
    carpeta = _carpeta(id_)
    prog = _revisar_estado(id_, leer_json(carpeta / "progreso.json", {}) or {})
    return {
        "id": id_,
        "progreso": prog,
        "parametros": leer_json(carpeta / "parametros.json", {}),
        "resultado": leer_json(carpeta / "resultado.json", None),
    }


@app.get("/api/busquedas/{id_}/progreso")
def ver_progreso(id_: str):
    carpeta = _carpeta(id_)
    return _revisar_estado(id_, leer_json(carpeta / "progreso.json", {}) or {})


@app.post("/api/busquedas/{id_}/cancelar")
def cancelar(id_: str):
    carpeta = _carpeta(id_)
    proc = procesos.get(id_)
    if proc and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
    prog = leer_json(carpeta / "progreso.json", {}) or {}
    if prog.get("estado") == "ejecutando":
        prog.update(estado="cancelada", mensaje="Cancelada por el usuario")
        escribir_json(carpeta / "progreso.json", prog)
    return {"ok": True}


@app.post("/api/busquedas/{id_}/repetir")
def repetir(id_: str):
    params = leer_json(_carpeta(id_) / "parametros.json", {}) or {}
    return crear(params)


@app.delete("/api/busquedas/{id_}")
def borrar(id_: str):
    carpeta = _carpeta(id_)
    cancelar(id_)
    shutil.rmtree(carpeta, ignore_errors=True)
    procesos.pop(id_, None)
    return {"ok": True}
