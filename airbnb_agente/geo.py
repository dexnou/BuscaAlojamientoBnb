"""Geografía gratuita con OpenStreetMap:

- Geocodificar una dirección (Nominatim) para buscar en un radio.
- Calcular la distancia de cada alojamiento a la playa/costa más cercana (Overpass).
"""

from __future__ import annotations

import hashlib
import json
import math
import time
from pathlib import Path
from typing import Callable, Iterable

import httpx

UA = {"User-Agent": "airbnb-agente/1.0 (uso personal)"}
OVERPASS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]
CELDA_GRADOS = 0.5  # tamaño de cada consulta a Overpass
MARGEN_GRADOS = 0.04  # ~4 km extra alrededor de cada celda


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def bbox_alrededor(lat: float, lng: float, radio_km: float) -> tuple[float, float, float, float]:
    dlat = radio_km / 111.32
    dlng = radio_km / (111.32 * max(math.cos(math.radians(lat)), 0.01))
    return (lat - dlat, lng - dlng, lat + dlat, lng + dlng)


# --------------------------------------------------------------------------
# Geocodificación
# --------------------------------------------------------------------------


def geocodificar(texto: str, cache_dir: Path) -> dict | None:
    """Ubica un lugar con OpenStreetMap.

    Devuelve {"lat", "lng", "nombre", "tipo", "bbox": (sur, oeste, norte, este)} o None.
    """
    cache_dir.mkdir(parents=True, exist_ok=True)
    archivo = cache_dir / f"geo2_{hashlib.md5(texto.lower().encode()).hexdigest()}.json"
    if archivo.exists():
        d = json.loads(archivo.read_text(encoding="utf-8"))
        if d:
            d["bbox"] = tuple(d["bbox"])
        return d
    try:
        r = httpx.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": texto, "format": "json", "limit": 1},
            headers=UA,
            timeout=30,
        )
        r.raise_for_status()
        datos = r.json()
    except Exception:
        return None  # sin cachear: puede ser un problema de red pasajero
    res = None
    if datos:
        x = datos[0]
        s, n, w, e = (float(v) for v in x["boundingbox"])
        res = {
            "lat": float(x["lat"]),
            "lng": float(x["lon"]),
            "nombre": x.get("display_name", texto),
            "tipo": x.get("addresstype") or x.get("type"),
            "bbox": (s, w, n, e),
        }
    archivo.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    time.sleep(1)  # política de uso de Nominatim: 1 consulta por segundo
    return res


def ajustar_area(
    bbox: tuple[float, float, float, float], margen_km: float = 1.0, min_km: float = 4.0, max_km: float = 60.0
) -> tuple[float, float, float, float]:
    """Agranda un poco el área (los alojamientos de borde) y la mantiene en un tamaño razonable."""
    s, w, n, e = bbox
    clat, clng = (s + n) / 2, (w + e) / 2
    k = 111.32 * max(math.cos(math.radians(clat)), 0.01)
    alto = (n - s) * 111.32 + 2 * margen_km
    ancho = (e - w) * k + 2 * margen_km
    alto = min(max(alto, min_km), max_km)
    ancho = min(max(ancho, min_km), max_km)
    dlat, dlng = alto / 2 / 111.32, ancho / 2 / k
    return (clat - dlat, clng - dlng, clat + dlat, clng + dlng)


def dentro_de(lat: float, lng: float, bbox: tuple[float, float, float, float], margen_km: float = 0.0) -> bool:
    s, w, n, e = bbox
    dlat = margen_km / 111.32
    dlng = margen_km / (111.32 * max(math.cos(math.radians(lat)), 0.01))
    return s - dlat <= lat <= n + dlat and w - dlng <= lng <= e + dlng


# --------------------------------------------------------------------------
# Distancia a la playa
# --------------------------------------------------------------------------


def _consulta_overpass(bbox: tuple[float, float, float, float]) -> str:
    s, w, n, e = bbox
    b = f"({s:.4f},{w:.4f},{n:.4f},{e:.4f})"
    return f"[out:json][timeout:120];(nwr[natural=beach]{b};way[natural=coastline]{b};);out geom;"


def _descargar_overpass(consulta: str, log: Callable[[str], None]) -> dict | None:
    for url in OVERPASS:
        for intento in range(2):
            try:
                r = httpx.post(url, data={"data": consulta}, headers=UA, timeout=180)
                if r.status_code == 200:
                    return r.json()
                if r.status_code in (429, 504):
                    time.sleep(10 * (intento + 1))
                    continue
                break
            except Exception as e:
                log(f"  ⚠ Overpass {url.split('/')[2]}: {type(e).__name__}")
                break
    return None


def _lineas(elementos: Iterable[dict]) -> list[tuple[str, str, list[tuple[float, float]]]]:
    """(tipo, nombre, [puntos]) para cada playa o tramo de costa."""
    out = []
    for el in elementos:
        tags = el.get("tags") or {}
        tipo = "costa" if tags.get("natural") == "coastline" else "playa"
        nombre = tags.get("name") or ""
        if el["type"] == "node":
            out.append((tipo, nombre, [(el["lat"], el["lon"])]))
        elif el.get("geometry"):
            out.append((tipo, nombre, [(p["lat"], p["lon"]) for p in el["geometry"] if p]))
        for m in el.get("members") or []:
            if m.get("geometry"):
                out.append((tipo, nombre, [(p["lat"], p["lon"]) for p in m["geometry"] if p]))
    return out


def _dist_punto_segmento(px, py, ax, ay, bx, by) -> float:
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _distancia(lat: float, lng: float, lineas) -> tuple[float | None, str, str]:
    """Distancia mínima (m) del punto a cualquier playa o costa."""
    kx = 111_320 * math.cos(math.radians(lat))
    ky = 110_540
    mejor, mejor_tipo, mejor_nombre = None, "", ""
    for tipo, nombre, pts in lineas:
        xy = [((p[1] - lng) * kx, (p[0] - lat) * ky) for p in pts]
        if len(xy) == 1:
            d = math.hypot(*xy[0])
        else:
            d = min(_dist_punto_segmento(0, 0, *xy[i], *xy[i + 1]) for i in range(len(xy) - 1))
        if mejor is None or d < mejor:
            mejor, mejor_tipo, mejor_nombre = d, tipo, nombre
    return (round(mejor) if mejor is not None else None), mejor_tipo, mejor_nombre


def calcular_distancias_playa(
    anuncios: list[dict], cache_dir: Path, log: Callable[[str], None] = print
) -> bool:
    """Completa 'distancia_playa_m' y 'playa_cercana' en cada anuncio. Devuelve False si falló."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    celdas: dict[tuple[int, int], list[dict]] = {}
    for a in anuncios:
        if a.get("lat") is None or a.get("lng") is None:
            continue
        clave = (math.floor(a["lat"] / CELDA_GRADOS), math.floor(a["lng"] / CELDA_GRADOS))
        celdas.setdefault(clave, []).append(a)

    ok = True
    for i, (clave, grupo) in enumerate(celdas.items(), 1):
        s = clave[0] * CELDA_GRADOS - MARGEN_GRADOS
        w = clave[1] * CELDA_GRADOS - MARGEN_GRADOS
        bbox = (s, w, s + CELDA_GRADOS + 2 * MARGEN_GRADOS, w + CELDA_GRADOS + 2 * MARGEN_GRADOS)
        archivo = cache_dir / f"playas_{clave[0]}_{clave[1]}.json"
        if archivo.exists():
            datos = json.loads(archivo.read_text(encoding="utf-8"))
        else:
            log(f"  🌊 Bajando playas/costa de OpenStreetMap (zona {i}/{len(celdas)}, puede tardar ~1 min)…")
            datos = _descargar_overpass(_consulta_overpass(bbox), log)
            if datos is None:
                ok = False
                log("  ⚠ No se pudo consultar OpenStreetMap; esa zona queda sin distancia a la playa")
                continue
            archivo.write_text(json.dumps(datos), encoding="utf-8")
        lineas = _lineas(datos.get("elements") or [])
        for a in grupo:
            if not lineas:
                # No hay ninguna playa ni costa en la celda (+4 km de margen)
                a["distancia_playa_m"] = None
                a["sin_playa_cerca"] = True
                continue
            d, tipo, nombre = _distancia(a["lat"], a["lng"], lineas)
            a["distancia_playa_m"] = d
            a["playa_cercana"] = nombre or ("costa" if tipo == "costa" else "playa")
    return ok
