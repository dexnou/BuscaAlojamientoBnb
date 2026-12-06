"""Orquestador: recorre lugares, rangos de precio y páginas; después filtra,
calcula distancias, entra a los anuncios (opcional), puntúa y guarda."""

from __future__ import annotations

import math
import unicodedata
from collections import deque
from datetime import datetime
from pathlib import Path

from . import geo
from .almacen import CACHE, Progreso, escribir_json
from .filtros import TECHO_PARTICION
from .modelos import Busqueda
from .navegador import BloqueoError, Navegador
from .parser import extraer_busqueda, parsear_detalle, parsear_resultado
from .ranking import puntuar
from .urls import url_anuncio, url_busqueda

PAGINAS_TOPE = 15  # Airbnb no muestra más de 15 páginas por búsqueda
PROFUNDIDAD_MAX = 4


def _normalizar(t: str) -> str:
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode()
    return t.lower()


def _partir_rango(lo: float | None, hi: float | None, moneda: str, noches: int = 1) -> list[tuple] | None:
    """Divide un rango de precio en dos (noches > 1 si el rango es del total de la estadía)."""
    base = lo or 0
    if hi is None:
        techo = TECHO_PARTICION.get(moneda, 400) * noches
        corte = techo if base < techo else base * 2
        return [(lo, corte), (corte, None)]
    if hi - base < 2:
        return None
    medio = math.floor((base + hi) / 2)
    return [(lo, medio), (medio, hi)]


def clasificar(a: dict) -> str:
    if a.get("rating") is not None and (a.get("resenas") or 0) > 0:
        return "con_resenas"
    if a.get("es_nuevo") or a.get("estado_resenas") == "nuevo":
        return "nuevo"
    return "sin_resenas"


class Buscador:
    def __init__(self, b: Busqueda, carpeta: Path, prog: Progreso):
        self.b = b
        self.carpeta = carpeta
        self.prog = prog
        self.anuncios: dict[str, dict] = {}
        self.paginas = 0
        self.avisos: list[str] = []
        self.centros: dict[str, dict] = {}  # lugar -> resultado de geo.geocodificar
        self.areas: dict[str, tuple[float, float, float, float]] = {}  # lugar -> área donde se busca

    # ------------------------------------------------------------------
    def log(self, m: str) -> None:
        self.prog.log(m)

    def _agregar(self, crudos: list[dict], lugar: str) -> int:
        nuevos = 0
        for raw in crudos:
            a = parsear_resultado(raw, self.b.noches)
            if not a:
                continue
            if a["id"] in self.anuncios:
                previo = self.anuncios[a["id"]]
                if lugar not in previo["encontrado_en"]:
                    previo["encontrado_en"].append(lugar)
                continue
            a["url"] = url_anuncio(self.b, a["id"])
            a["moneda"] = self.b.moneda
            a["encontrado_en"] = [lugar]
            self.anuncios[a["id"]] = a
            nuevos += 1
        return nuevos

    def _bbox(self, lugar: str):
        return self.areas.get(lugar)

    def _ubicar_lugares(self, lugares: list[str]) -> None:
        """Ubica cada lugar con OpenStreetMap para buscar en Airbnb por área de mapa y no por
        texto: así Airbnb no puede confundir, por ejemplo, 'Cariló' con la Ciudad de Buenos Aires."""
        for lugar in lugares:
            c = geo.geocodificar(lugar, CACHE)
            if not c:
                self.avisos.append(
                    f"No pude ubicar '{lugar}' en el mapa: se buscó por texto y Airbnb podría "
                    "haber traído resultados de otro lugar. Probá escribirlo más completo."
                )
                self.log(f"  ⚠ {self.avisos[-1]}")
                continue
            self.centros[lugar] = c
            if self.b.radio_km:
                self.areas[lugar] = geo.bbox_alrededor(c["lat"], c["lng"], self.b.radio_km)
                detalle = f"radio {self.b.radio_km:g} km"
            else:
                self.areas[lugar] = geo.ajustar_area(c["bbox"])
                s, w, n, e = self.areas[lugar]
                alto = (n - s) * 111.32
                ancho = geo.haversine_m(c["lat"], w, c["lat"], e) / 1000
                detalle = f"área {ancho:.0f}×{alto:.0f} km"
            nombre = ", ".join(c["nombre"].split(", ")[:3])
            self.log(f"📍 {lugar} → {nombre} ({detalle})")

    # ------------------------------------------------------------------
    def _buscar_lugar(self, nav: Navegador, lugar: str, pct0: float, pct1: float) -> None:
        bandas = deque([(self.b.precio_min, self.b.precio_max, 0)])
        bbox = self._bbox(lugar)
        hechas = 0
        while bandas:
            lo, hi, prof = bandas.popleft()
            etiqueta = ""
            if lo is not None or hi is not None:
                unidad = f"precio total {self.b.noches} noches" if self.b.precio_es_total else "precio/noche"
                etiqueta = f" [{unidad} {lo or 0:g}–{hi if hi is not None else '∞'} {self.b.moneda}]"
            estado = nav.estado_de(url_busqueda(self.b, lugar, lo, hi, None, bbox))
            self.paginas += 1
            crudos, cursores = extraer_busqueda(estado)

            if self.b.exhaustivo and len(cursores) >= PAGINAS_TOPE and prof < PROFUNDIDAD_MAX:
                partes = _partir_rango(lo, hi, self.b.moneda, self.b.noches if self.b.precio_es_total else 1)
                if partes:
                    self.log(f"  ✂ {lugar}{etiqueta}: hay más de {PAGINAS_TOPE} páginas, divido por precio")
                    for p_lo, p_hi in partes:
                        bandas.append((p_lo, p_hi, prof + 1))
                    continue

            total_pags = min(max(len(cursores), 1), self.b.paginas_max)
            nuevos = self._agregar(crudos, lugar)
            self.log(f"  📄 {lugar}{etiqueta} pág 1/{total_pags}: {len(crudos)} anuncios ({nuevos} nuevos)")
            for n, cursor in enumerate(cursores[1:total_pags], start=2):
                frac = (hechas + n / total_pags) / (hechas + 1 + len(bandas))
                self.prog.avance(pct0 + (pct1 - pct0) * frac, f"{lugar}: página {n}/{total_pags}",
                                 encontrados=len(self.anuncios))
                estado = nav.estado_de(url_busqueda(self.b, lugar, lo, hi, cursor, bbox))
                self.paginas += 1
                crudos, _ = extraer_busqueda(estado)
                nuevos = self._agregar(crudos, lugar)
                self.log(f"  📄 {lugar}{etiqueta} pág {n}/{total_pags}: {len(crudos)} anuncios ({nuevos} nuevos)")
                if not crudos:
                    break
            hechas += 1
            self.guardar(parcial=True)

    # ------------------------------------------------------------------
    def _detalles(self, nav: Navegador, pct0: float, pct1: float) -> None:
        visibles = [a for a in self.anuncios.values() if not a.get("descartado")]
        con = sorted((a for a in visibles if clasificar(a) == "con_resenas"), key=lambda a: -a["puntaje"])
        sin = sorted((a for a in visibles if clasificar(a) != "con_resenas"), key=lambda a: -a["puntaje"])
        n = self.b.detalles_max
        cupo_sin = min(len(sin), max(n - len(con), math.ceil(n * 0.3)))
        elegidos = (con[: n - cupo_sin] + sin[:cupo_sin])[:n]
        self.log(f"🔎 Entrando a {len(elegidos)} anuncios para ver detalles y reseñas…")
        for i, a in enumerate(elegidos, 1):
            self.prog.avance(pct0 + (pct1 - pct0) * i / len(elegidos), f"Detalles {i}/{len(elegidos)}: {a['titulo']}")
            try:
                estado, resenas = nav.detalle_de(a["url"])
            except BloqueoError as e:
                self.log(f"  ⚠ No pude abrir {a['id']}: {e}")
                continue
            det = parsear_detalle(estado, resenas)
            if not det:
                self.log(f"  ⚠ {a['id']}: página sin datos de detalle")
                continue
            a["detalles"] = det
            if det.get("rating") and det.get("resenas"):
                a["rating"] = float(det["rating"])
                a["resenas"] = det["resenas"]
            elif det.get("resenas") is not None and not a.get("resenas"):
                a["resenas"] = det["resenas"]
            if det.get("es_nuevo"):
                a["es_nuevo"] = True
            if det.get("anfitrion", {}).get("superanfitrion"):
                a["superanfitrion"] = True
            if det.get("fotos") and len(det["fotos"]) > len(a.get("fotos") or []):
                a["fotos"] = det["fotos"][:30]
            self.log(f"  ✓ {i}/{len(elegidos)} {a['titulo']} — {len(det['servicios'])} servicios, "
                     f"{len(det['resenas_texto'])} reseñas leídas")
            if i % 5 == 0:
                self.guardar(parcial=True)

    # ------------------------------------------------------------------
    def _filtrar(self) -> None:
        b = self.b
        tol = 0.10
        claves = [_normalizar(k) for k in b.palabras_clave]
        for a in self.anuncios.values():
            a["estado_resenas"] = clasificar(a)
            motivos = []
            p = b.precio_comparable(a)
            if p is not None:
                if b.precio_max is not None and p > b.precio_max * (1 + tol):
                    motivos.append("precio por encima del máximo")
                if b.precio_min is not None and p < b.precio_min * (1 - tol):
                    motivos.append("precio por debajo del mínimo")
            if b.dormitorios_min and a.get("dormitorios") is not None and a["dormitorios"] < b.dormitorios_min:
                motivos.append("pocos dormitorios")
            if b.banos_min and a.get("banos") is not None and a["banos"] < b.banos_min:
                motivos.append("pocos baños")
            if a["estado_resenas"] == "con_resenas":
                if b.rating_min is not None and a["rating"] < b.rating_min:
                    motivos.append(f"rating menor a {b.rating_min}")
                if b.resenas_min is not None and a["resenas"] < b.resenas_min:
                    motivos.append(f"menos de {b.resenas_min} reseñas")
            elif not b.incluir_sin_resenas:
                motivos.append("sin reseñas")
            if b.cerca_playa_m:
                d = a.get("distancia_playa_m")
                if a.get("sin_playa_cerca") or (d is not None and d > b.cerca_playa_m):
                    motivos.append(f"a más de {b.cerca_playa_m} m de la playa")
            # Red de seguridad: descartar lo que quedó fuera de todas las áreas buscadas
            if self.areas and a.get("lat") is not None and all(l in self.areas for l in a["encontrado_en"]):
                if not any(geo.dentro_de(a["lat"], a["lng"], area, margen_km=2) for area in self.areas.values()):
                    motivos.append(f"fuera de la zona buscada ({a.get('ubicacion') or 'otro lugar'})")
            if b.radio_km and a.get("distancia_punto_m") is not None:
                if a["distancia_punto_m"] > b.radio_km * 1000 * 1.1:
                    motivos.append(f"fuera del radio de {b.radio_km:g} km")
            if claves:
                det = a.get("detalles") or {}
                texto = _normalizar(" ".join(
                    [a.get("titulo") or "", a.get("nombre") or "", det.get("descripcion") or ""]
                    + det.get("servicios", []) + det.get("destacados", [])
                ))
                if not any(k in texto for k in claves):
                    motivos.append("no menciona las palabras clave")
            a["descartado"] = motivos or None

    # ------------------------------------------------------------------
    def guardar(self, parcial: bool = False) -> dict:
        lista = sorted(self.anuncios.values(), key=lambda a: -(a.get("puntaje") or 0))
        for a in lista:
            a.setdefault("estado_resenas", clasificar(a))
        visibles = [a for a in lista if not a.get("descartado")]
        resumen = {
            "total": len(lista),
            "visibles": len(visibles),
            "descartados": len(lista) - len(visibles),
            "con_resenas": sum(a["estado_resenas"] == "con_resenas" for a in visibles),
            "nuevos": sum(a["estado_resenas"] == "nuevo" for a in visibles),
            "sin_resenas": sum(a["estado_resenas"] != "con_resenas" for a in visibles),
            "paginas_leidas": self.paginas,
            "lugares": self.b.lugares_resueltos(),
        }
        datos = {
            "titulo": self.b.titulo(),
            "parcial": parcial,
            "generado": datetime.now().isoformat(timespec="seconds"),
            "parametros": self.b.model_dump(mode="json"),
            "centros": {
                k: {"lat": v["lat"], "lng": v["lng"], "nombre": v["nombre"], "area": self.areas.get(k)}
                for k, v in self.centros.items()
            },
            "resumen": resumen,
            "avisos": self.avisos,
            "anuncios": lista,
        }
        escribir_json(self.carpeta / "resultado.json", datos)
        return datos

    # ------------------------------------------------------------------
    def ejecutar(self) -> dict:
        b = self.b
        lugares = b.lugares_resueltos()
        fin_busqueda = 65 if b.detalles else 85
        self.log(f"🏠 Búsqueda: {b.titulo()} — {len(lugares)} lugar(es)")

        if b.radio_km or b.limitar_a_zona:
            self._ubicar_lugares(lugares)

        fallas_seguidas = 0
        with Navegador(visible=b.mostrar_navegador, log=self.log) as nav:
            for i, lugar in enumerate(lugares):
                pct0 = fin_busqueda * i / len(lugares)
                pct1 = fin_busqueda * (i + 1) / len(lugares)
                self.prog.avance(pct0, f"Buscando en {lugar}", encontrados=len(self.anuncios))
                self.log(f"🔍 {lugar}")
                try:
                    self._buscar_lugar(nav, lugar, pct0, pct1)
                    fallas_seguidas = 0
                except BloqueoError as e:
                    fallas_seguidas += 1
                    self.avisos.append(f"Airbnb no respondió para '{lugar}': {e}")
                    self.log(f"  ⚠ {self.avisos[-1]}")
                    if fallas_seguidas >= 3:
                        self.avisos.append("Demasiadas fallas seguidas; corto la búsqueda (¿bloqueo temporal?)")
                        self.log(f"  ⛔ {self.avisos[-1]}")
                        break

            self.log(f"✅ {len(self.anuncios)} anuncios únicos en {self.paginas} páginas")
            todos = list(self.anuncios.values())

            if b.radio_km:
                for a in todos:
                    for lugar in a["encontrado_en"]:
                        c = self.centros.get(lugar)
                        if c and a.get("lat") is not None:
                            d = round(geo.haversine_m(c["lat"], c["lng"], a["lat"], a["lng"]))
                            a["distancia_punto_m"] = min(d, a.get("distancia_punto_m") or d)

            if b.cerca_playa_m or b.distancia_playa or b.frente_playa:
                self.prog.avance(fin_busqueda, "Calculando distancia a la playa")
                if not geo.calcular_distancias_playa(todos, CACHE, self.log):
                    self.avisos.append("Parte de las distancias a la playa no se pudieron calcular")

            puntuar(todos, b)
            self._filtrar()
            self.guardar(parcial=True)

            if b.detalles and todos:
                self._detalles(nav, fin_busqueda + 3, 98)
                puntuar(todos, b)
                self._filtrar()

        datos = self.guardar(parcial=False)
        r = datos["resumen"]
        self.prog.terminar(
            "terminada",
            f"Listo: {r['visibles']} alojamientos ({r['con_resenas']} con reseñas, "
            f"{r['sin_resenas']} sin reseñas o nuevos); {r['descartados']} descartados por filtros",
        )
        return datos


def ejecutar_busqueda(b: Busqueda, carpeta: Path, eco: bool = True) -> dict:
    prog = Progreso(carpeta, eco=eco)
    try:
        return Buscador(b, carpeta, prog).ejecutar()
    except KeyboardInterrupt:
        prog.terminar("cancelada", "Búsqueda cancelada")
        raise
    except Exception as e:
        prog.terminar("error", f"Error: {type(e).__name__}: {e}")
        raise
