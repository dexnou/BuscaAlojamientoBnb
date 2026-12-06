"""Parseo del JSON que Airbnb embebe en sus páginas (script#data-deferred-state-0).

Se busca por nombre de clave de forma recursiva para que pequeños cambios de
estructura de Airbnb no rompan todo.
"""

from __future__ import annotations

import base64
import html
import re
from typing import Any, Iterator

# --------------------------------------------------------------------------
# Utilidades genéricas
# --------------------------------------------------------------------------


def iterar_claves(obj: Any, clave: str) -> Iterator[Any]:
    """Recorre el JSON y devuelve cada valor cuyo nombre de clave coincide."""
    pila = [obj]
    while pila:
        o = pila.pop()
        if isinstance(o, dict):
            for k, v in o.items():
                if k == clave:
                    yield v
                if isinstance(v, (dict, list)):
                    pila.append(v)
        elif isinstance(o, list):
            pila.extend(x for x in o if isinstance(x, (dict, list)))


def primera(obj: Any, clave: str, default: Any = None) -> Any:
    for v in iterar_claves(obj, clave):
        if v is not None:
            return v
    return default


def g(obj: Any, *ruta: str | int, default: Any = None) -> Any:
    """Acceso seguro anidado: g(d, 'a', 'b', 0, 'c')."""
    for paso in ruta:
        if isinstance(obj, dict) and isinstance(paso, str):
            obj = obj.get(paso)
        elif isinstance(obj, list) and isinstance(paso, int) and -len(obj) <= paso < len(obj):
            obj = obj[paso]
        else:
            return default
        if obj is None:
            return default
    return obj


def ugc(obj: Any) -> str | None:
    """Texto de un objeto UGCText de Airbnb."""
    if obj is None:
        return None
    if isinstance(obj, str):
        return obj
    for k in ("localizedStringWithTranslationPreference", "localizedString", "source", "text", "localizedContent"):
        v = obj.get(k) if isinstance(obj, dict) else None
        if isinstance(v, str):
            return v
    if isinstance(obj, dict):
        for k in ("content", "ugcContent"):
            if k in obj:
                return ugc(obj[k])
    return None


def numero_es(texto: str | None) -> float | None:
    """'$ 1.169,50 USD' -> 1169.5 (formato es-AR)."""
    if not texto:
        return None
    m = re.search(r"\d[\d.\s ]*(?:,\d+)?", texto)
    if not m:
        return None
    crudo = re.sub(r"[\s .]", "", m.group(0)).replace(",", ".")
    try:
        return float(crudo)
    except ValueError:
        return None


def decodificar_id(id_b64: str | None) -> str | None:
    """'RGVtYW5kU3RheUxpc3Rpbmc6MTU4...' -> '1587194402814893431'."""
    if not id_b64:
        return None
    if id_b64.isdigit():
        return id_b64
    try:
        crudo = base64.b64decode(id_b64 + "=" * (-len(id_b64) % 4)).decode("utf-8")
        return crudo.rsplit(":", 1)[-1]
    except Exception:
        return None


def html_a_texto(s: str | None) -> str | None:
    if not s:
        return s
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"</?(p|div|li)[^>]*>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)
    return re.sub(r"\n{3,}", "\n\n", s).strip()


# --------------------------------------------------------------------------
# Página de búsqueda
# --------------------------------------------------------------------------


def extraer_busqueda(estado: dict) -> tuple[list[dict], list[str]]:
    """Devuelve (resultados crudos, cursores de página)."""
    stays = primera(estado, "staysSearch") or {}
    resultados = g(stays, "results", "searchResults", default=None)
    if resultados is None:
        resultados = primera(estado, "searchResults", [])
    cursores = g(stays, "results", "paginationInfo", "pageCursors", default=None)
    if cursores is None:
        cursores = g(primera(estado, "paginationInfo", {}), "pageCursors", default=[]) or []
    return resultados or [], cursores


_RE_RATING = re.compile(r"(\d+(?:[.,]\d+)?)\s*\((\d[\d.]*)\)")


def _parsear_rating(raw: dict) -> tuple[float | None, int, str]:
    """Devuelve (rating, cantidad de reseñas, estado)."""
    loc = raw.get("avgRatingLocalized")
    if loc:
        m = _RE_RATING.search(loc)
        if m:
            return float(m.group(1).replace(",", ".")), int(m.group(2).replace(".", "")), "con_resenas"
        if loc.strip().lower() in ("nuevo", "new", "nueva"):
            return None, 0, "nuevo"
    a11y = raw.get("avgRatingA11yLabel") or ""
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*de\s*5[.,]?\s*(\d[\d.]*)", a11y)
    if m:
        return float(m.group(1).replace(",", ".")), int(m.group(2).replace(".", "")), "con_resenas"
    if "nuevo" in a11y.lower():
        return None, 0, "nuevo"
    # Sin rating visible: Airbnb lo oculta cuando hay menos de 3 reseñas
    return None, 0, "sin_resenas"


_RE_CANT = r"(\d+(?:\s?[.,]\s?\d+)?)"


def _parsear_ambientes(lineas: list[str]) -> dict:
    out: dict[str, float | None] = {"dormitorios": None, "camas": None, "banos": None, "huespedes": None}
    for linea in lineas:
        t = linea.lower()
        if "monoambiente" in t or "estudio" in t:
            out["dormitorios"] = 0
            continue
        m = re.search(_RE_CANT, t)
        if not m:
            continue
        n = float(re.sub(r"\s", "", m.group(1)).replace(",", "."))
        if "dormitorio" in t or "habitaci" in t or "bedroom" in t:
            out["dormitorios"] = n
        elif "cama" in t or "bed" in t:
            out["camas"] = n
        elif "baño" in t or "bath" in t:
            out["banos"] = n
        elif "huésped" in t or "huesped" in t or "guest" in t:
            out["huespedes"] = n
    if "baño compartido" in " ".join(lineas).lower():
        out["bano_compartido"] = True
    return out


def _parsear_precio(raw: dict, noches: int | None) -> dict:
    linea = g(raw, "structuredDisplayPrice", "primaryLine", default={}) or {}
    actual = linea.get("discountedPrice") or linea.get("price")
    original = linea.get("originalPrice")
    calif = (linea.get("qualifier") or "").replace(" ", " ")
    total = numero_es(actual)
    m = re.search(r"(\d+)\s*noches?", calif)
    n_precio = int(m.group(1)) if m else (1 if "noche" in calif else noches)
    por_noche = None
    if total is not None:
        por_noche = round(total / n_precio, 2) if n_precio else total
    return {
        "precio_total": total,
        "precio_original": numero_es(original),
        "precio_noche": por_noche,
        "precio_texto": (linea.get("accessibilityLabel") or "").replace(" ", " ") or None,
        "noches_precio": n_precio,
    }


def parsear_resultado(raw: dict, noches: int | None = None) -> dict | None:
    """Convierte un StaySearchResult crudo en un dict limpio."""
    dsl = raw.get("demandStayListing") or g(raw, "listing") or {}
    lid = decodificar_id(dsl.get("id")) or decodificar_id(g(raw, "listing", "id"))
    if not lid:
        return None
    coord = g(dsl, "location", "coordinate", default={}) or {}
    rating, n_resenas, estado = _parsear_rating(raw)
    badges = [(b.get("text") or "").replace(" ", " ") for b in raw.get("badges") or [] if b.get("text")]
    tipos_badge = [g(b, "loggingContext", "badgeType", default="") for b in raw.get("badges") or []]
    pagos = [p.get("type") for p in raw.get("paymentMessages") or []]
    lineas = [x.get("body") or "" for x in g(raw, "structuredContent", "primaryLine", default=[]) or []]
    fotos = [p.get("picture") for p in raw.get("contextualPictures") or [] if p.get("picture")]

    d = {
        "id": lid,
        "titulo": raw.get("title"),
        "nombre": ugc(raw.get("nameLocalized")) or raw.get("subtitle") or ugc(g(dsl, "description", "name")),
        "ubicacion": raw.get("eyebrowLocation"),
        "lat": coord.get("latitude"),
        "lng": coord.get("longitude"),
        "rating": rating,
        "resenas": n_resenas,
        "estado_resenas": estado,
        "badges": badges,
        "favorito_huespedes": any("GUEST_FAVORITE" in (t or "") for t in tipos_badge)
        or any("favorito" in b.lower() for b in badges),
        "superanfitrion": any("superanfitri" in b.lower() or "superhost" in b.lower() for b in badges),
        "cancelacion_gratis": "FREE_CANCELLATION_HIGHLIGHT" in pagos,
        "ambientes_texto": [x for x in lineas if x],
        "fotos": fotos,
    }
    d.update(_parsear_ambientes(lineas))
    d.update(_parsear_precio(raw, noches))
    return d


# --------------------------------------------------------------------------
# Página de un anuncio
# --------------------------------------------------------------------------


def parsear_detalle(estado: dict, resenas_api: list[dict] | None = None) -> dict:
    nodo = None
    for cand in iterar_claves(estado, "node"):
        if isinstance(cand, dict) and "pdpPresentation" in cand:
            nodo = cand
            break
    if nodo is None:
        return {}
    p = nodo.get("pdpPresentation") or {}

    servicios, no_incluye = [], []
    for grupo in g(p, "amenities", "seeAllAmenitiesGroups", default=[]) or []:
        for a in grupo.get("amenities") or []:
            titulo = (a.get("title") or "").strip()
            if not titulo:
                continue
            (servicios if a.get("available", True) else no_incluye).append(titulo)

    calidad = p.get("quality") or {}
    stats = g(calidad, "listingRatingStats", "overallRatingStats", default={}) or {}
    cat_ratings = [
        {"categoria": c.get("label"), "valor": numero_es(c.get("localizedRating"))}
        for c in calidad.get("categoryRatings") or []
    ]
    host = g(p, "hostInfo", "passportData", default={}) or {}
    host_stats = {s.get("type"): s.get("value") for s in host.get("stats") or []}
    host_lista = [
        f"{s.get('value')} {(s.get('label') or '').lower()}".replace(" ", " ").strip()
        for s in host.get("stats") or []
        if s.get("value")
    ]
    hostinfo = p.get("hostInfo") or {}
    loc = p.get("location") or {}

    destacados = []
    for h in p.get("highlights") or []:
        t = ugc(h.get("headline"))
        if t:
            destacados.append(t)

    reglas = []
    for grp in g(p, "rules", "groupItems", default=[]) or []:
        for it in grp.get("items") or []:
            if it.get("title"):
                reglas.append(it["title"].replace(" ", " "))

    seguridad = []
    for grp in g(p, "safetyAndProperty", "groupItems", default=[]) or []:
        for it in grp.get("items") or []:
            if it.get("title"):
                seguridad.append(it["title"].replace(" ", " "))

    descripcion = ugc(g(p, "descriptions", "longDescriptionHtml"))
    fotos = []
    for e in g(p, "heroMedia", "edges", default=[]) or []:
        uri = g(e, "node", "image", "uri")
        if uri:
            fotos.append(uri)
    for f in iterar_claves(nodo.get("contextualizedMedia") or {}, "baseUrl"):
        if isinstance(f, str) and "muscache" in f and f not in fotos:
            fotos.append(f)

    cant = stats.get("ratingCount")
    detalle = {
        "titulo_completo": g(p, "overview", "title") or ugc(g(p, "title")),
        "resumen": [x.replace(" ", " ") for x in g(p, "overview", "items", default=[]) or []],
        "descripcion": html_a_texto(descripcion),
        "servicios": servicios,
        "no_incluye": no_incluye,
        "rating": stats.get("ratingAverage"),
        "resenas": int(cant) if cant not in (None, "") and str(cant).isdigit() else None,
        "es_nuevo": bool(calidad.get("isNewListing") or nodo.get("isNewListing")),
        "pocas_resenas": calidad.get("hasFewReviews"),
        "percentil": calidad.get("qualityScorePercentileBucket"),
        "ratings_categoria": cat_ratings,
        "destacados": destacados,
        "anfitrion": {
            "nombre": host.get("name"),
            "superanfitrion": host.get("isSuperhost"),
            "verificado": host.get("isVerified"),
            "resenas": host_stats.get("REVIEW_COUNT"),
            "estadisticas": host_lista,
            "anios": g(host, "timeAsUser", "years"),
            "meses": g(host, "timeAsUser", "months"),
            "respuesta": (hostinfo.get("responseRateText") or "").replace(" ", " ") or None,
            "tiempo_respuesta": hostinfo.get("responseTimeText"),
            "foto": host.get("profilePictureUrl"),
        },
        "ubicacion_texto": loc.get("subtitle"),
        "ubicacion_exacta": loc.get("isExactLocation"),
        "lat": loc.get("latitude"),
        "lng": loc.get("longitude"),
        "capacidad": p.get("personCapacity") or nodo.get("personCapacity"),
        "tipo_propiedad": nodo.get("propertyType"),
        "reglas": reglas,
        "seguridad": seguridad,
        "fotos": fotos,
        "resenas_texto": [],
        "temas_resenas": [],
    }

    for rapi in resenas_api or []:
        bloque = g(rapi, "data", "presentation", "stayProductDetailPage", "reviews", default={}) or {}
        for r in bloque.get("reviews") or []:
            texto = r.get("comments") or ugc(g(r, "localizedCommentV2", "comments"))
            if not texto:
                continue
            detalle["resenas_texto"].append(
                {
                    "texto": html_a_texto(texto),
                    "rating": r.get("rating"),
                    "fecha": (r.get("localizedDate") or "").replace(" ", " "),
                    "creada": r.get("createdAt"),
                    "autor": g(r, "reviewer", "firstName"),
                }
            )
        for tag in g(bloque, "metadata", "reviewTags", default=[]) or []:
            nombre = tag.get("localizedName")
            if nombre and nombre not in [t["tema"] for t in detalle["temas_resenas"]]:
                detalle["temas_resenas"].append(
                    {"tema": nombre, "cantidad": tag.get("count"), "resumen": ugc(tag.get("summary"))}
                )
    return detalle
