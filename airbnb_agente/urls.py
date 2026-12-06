"""Construcción de URLs de Airbnb."""

from __future__ import annotations

import math
from urllib.parse import quote, urlencode

from .filtros import ETIQUETAS, SERVICIOS, TIPOS_ALOJAMIENTO, TIPOS_PROPIEDAD
from .modelos import Busqueda


def _slug_lugar(lugar: str) -> str:
    # "Pinamar, Buenos Aires" -> "Pinamar--Buenos-Aires" (formato de Airbnb)
    partes = [p.strip().replace(" ", "-") for p in lugar.split(",") if p.strip()]
    return quote("--".join(partes), safe="-")


def url_busqueda(
    b: Busqueda,
    lugar: str,
    precio_min: float | None = None,
    precio_max: float | None = None,
    cursor: str | None = None,
    bbox: tuple[float, float, float, float] | None = None,
) -> str:
    """bbox = (sw_lat, sw_lng, ne_lat, ne_lng)."""
    p: list[tuple[str, str]] = [
        ("refinement_paths[]", "/homes"),
        ("query", lugar),
        ("adults", str(b.adultos)),
        ("currency", b.moneda),
    ]
    if b.ninos:
        p.append(("children", str(b.ninos)))
    if b.bebes:
        p.append(("infants", str(b.bebes)))
    if b.mascotas:
        p.append(("pets", str(b.mascotas)))
    if b.checkin and b.checkout:
        p += [("checkin", b.checkin.isoformat()), ("checkout", b.checkout.isoformat())]

    if precio_min is not None or precio_max is not None:
        # price_filter_input_type: 0 = por noche, 2 = total de la estadía
        p.append(("price_filter_input_type", "2" if b.precio_es_total else "0"))
        if b.noches:
            p.append(("price_filter_num_nights", str(b.noches)))
        if precio_min is not None:
            p.append(("price_min", str(int(precio_min))))
        if precio_max is not None:
            p.append(("price_max", str(int(precio_max))))

    tipo = TIPOS_ALOJAMIENTO.get(b.tipo_alojamiento)
    if tipo:
        p.append(("room_types[]", tipo))
    for t in b.tipos_propiedad:
        p.append(("l2_property_type_ids[]", str(TIPOS_PROPIEDAD[t][0])))
    if b.dormitorios_min:
        p.append(("min_bedrooms", str(b.dormitorios_min)))
    if b.camas_min:
        p.append(("min_beds", str(b.camas_min)))
    if b.banos_min:
        p.append(("min_bathrooms", str(b.banos_min)))
    for s in b.servicios:
        p.append(("amenities[]", str(SERVICIOS[s][0])))
    if b.frente_playa:
        p.append(("kg_and_tags[]", ETIQUETAS["frente_playa"][0]))
    if b.frente_agua:
        p.append(("kg_and_tags[]", ETIQUETAS["frente_agua"][0]))
    if b.favorito_huespedes:
        p.append(("guest_favorite", "true"))
    if b.reserva_inmediata:
        p.append(("ib", "true"))
    if b.cancelacion_flexible:
        p.append(("flexible_cancellation", "true"))

    if bbox:
        sw_lat, sw_lng, ne_lat, ne_lng = bbox
        # zoom acorde al tamaño del área (como si movieras el mapa de Airbnb)
        extension = max(ne_lng - sw_lng, (ne_lat - sw_lat) * 1.3, 0.001)
        zoom = max(8, min(16, round(math.log2(360 / extension))))
        p += [
            ("search_by_map", "true"),
            ("search_type", "user_map_move"),
            ("sw_lat", f"{sw_lat:.6f}"),
            ("sw_lng", f"{sw_lng:.6f}"),
            ("ne_lat", f"{ne_lat:.6f}"),
            ("ne_lng", f"{ne_lng:.6f}"),
            ("zoom_level", str(zoom)),
        ]
    if cursor:
        p.append(("cursor", cursor))

    return f"https://{b.dominio}/s/{_slug_lugar(lugar)}/homes?{urlencode(p)}"


def url_anuncio(b: Busqueda, listing_id: str) -> str:
    p: list[tuple[str, str]] = [("adults", str(b.adultos))]
    if b.ninos:
        p.append(("children", str(b.ninos)))
    if b.bebes:
        p.append(("infants", str(b.bebes)))
    if b.mascotas:
        p.append(("pets", str(b.mascotas)))
    if b.checkin and b.checkout:
        p += [("check_in", b.checkin.isoformat()), ("check_out", b.checkout.isoformat())]
    p.append(("currency", b.moneda))
    return f"https://{b.dominio}/rooms/{listing_id}?{urlencode(p)}"
