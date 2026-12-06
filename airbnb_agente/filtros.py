"""Catálogo de filtros de Airbnb.

Los IDs se sacaron del panel de filtros que Airbnb embebe en la propia página de
búsqueda (diciembre 2026). Si Airbnb los cambia, se actualizan acá.
"""

# clave amigable -> (id de Airbnb, etiqueta)
SERVICIOS: dict[str, tuple[int, str]] = {
    "wifi": (4, "Wifi"),
    "cocina": (8, "Cocina"),
    "lavarropas": (33, "Lavarropas"),
    "secarropas": (34, "Secarropas"),
    "aire_acondicionado": (5, "Aire acondicionado"),
    "calefaccion": (30, "Calefacción"),
    "zona_trabajo": (47, "Zona de trabajo"),
    "tv": (58, "Televisor"),
    "secador_pelo": (45, "Secador de pelo"),
    "plancha": (46, "Plancha"),
    "pileta": (7, "Pileta"),
    "jacuzzi": (25, "Jacuzzi"),
    "estacionamiento": (9, "Estacionamiento gratis"),
    "cargador_ev": (97, "Cargador para autos eléctricos"),
    "cuna": (286, "Cuna"),
    "cama_king": (1000, "Cama king"),
    "gimnasio": (15, "Gimnasio"),
    "parrilla": (99, "Parrilla"),
    "desayuno": (16, "Desayuno"),
    "chimenea": (27, "Chimenea interior"),
    "fumar": (11, "Se permite fumar"),
    "detector_humo": (35, "Detector de humo"),
    "detector_co": (36, "Detector de monóxido de carbono"),
    "self_checkin": (51, "Check-in sin anfitrión"),
    "sin_escalones": (110, "Acceso sin escalones"),
}

# Etiquetas de categoría (parámetro kg_and_tags)
ETIQUETAS: dict[str, tuple[str, str]] = {
    "frente_playa": ("Tag:789", "Frente a la playa"),
    "frente_agua": ("Tag:686", "Frente al agua"),
}

TIPOS_PROPIEDAD: dict[str, tuple[int, str]] = {
    "casa": (1, "Casa"),
    "casa_huespedes": (2, "Casa de huéspedes"),
    "departamento": (3, "Departamento"),
    "hotel": (4, "Hotel"),
}

TIPOS_ALOJAMIENTO: dict[str, str | None] = {
    "cualquiera": None,
    "entero": "Entire home/apt",
    "privado": "Private room",
}

MONEDAS = ["USD", "ARS", "EUR", "BRL", "UYU", "CLP"]

# Precio por noche a partir del cual se parte la búsqueda en modo exhaustivo
# (Airbnb muestra como máximo ~15 páginas / 270 resultados por búsqueda).
TECHO_PARTICION = {
    "USD": 400,
    "EUR": 400,
    "ARS": 500_000,
    "BRL": 2_000,
    "UYU": 16_000,
    "CLP": 400_000,
}


def opciones() -> dict:
    """Todo lo que el frontend necesita para armar el formulario."""
    return {
        "servicios": [{"clave": k, "etiqueta": v[1]} for k, v in SERVICIOS.items()],
        "etiquetas": [{"clave": k, "etiqueta": v[1]} for k, v in ETIQUETAS.items()],
        "tipos_propiedad": [{"clave": k, "etiqueta": v[1]} for k, v in TIPOS_PROPIEDAD.items()],
        "tipos_alojamiento": list(TIPOS_ALOJAMIENTO.keys()),
        "monedas": MONEDAS,
    }
