"""Puntaje para ordenar alojamientos (0-100)."""

from __future__ import annotations

from .modelos import Busqueda

PRIOR_RATING = 4.6  # rating "promedio" de Airbnb
PESO_PRIOR = 8  # cuántas reseñas "imaginarias" pesa el promedio


def rating_bayesiano(rating: float | None, resenas: int) -> float:
    """Un 5.0 con 2 reseñas vale menos que un 4.9 con 200."""
    if rating is None or not resenas:
        return PRIOR_RATING - 0.25
    return (resenas * rating + PESO_PRIOR * PRIOR_RATING) / (resenas + PESO_PRIOR)


def puntuar(anuncios: list[dict], b: Busqueda) -> None:
    precios = sorted(a["precio_noche"] for a in anuncios if a.get("precio_noche"))

    def pct_precio(p: float | None) -> float:
        if p is None or not precios:
            return 0.5
        menores = sum(1 for x in precios if x < p)
        return menores / max(len(precios) - 1, 1)

    for a in anuncios:
        bayes = rating_bayesiano(a.get("rating"), a.get("resenas") or 0)
        calidad = max(0.0, min(1.0, (bayes - 4.0) / 1.0))  # 4.0 -> 0, 5.0 -> 1
        puntaje = 60 * calidad
        puntaje += 15 * (1 - pct_precio(a.get("precio_noche")))  # más barato, más puntos
        if a.get("favorito_huespedes"):
            puntaje += 8
        if a.get("superanfitrion"):
            puntaje += 4
        if a.get("cancelacion_gratis"):
            puntaje += 3
        d = a.get("distancia_playa_m")
        if b.cerca_playa_m and d is not None:
            puntaje += 10 * max(0.0, 1 - d / b.cerca_playa_m)
        elif b.radio_km and a.get("distancia_punto_m") is not None:
            puntaje += 10 * max(0.0, 1 - a["distancia_punto_m"] / (b.radio_km * 1000))
        a["rating_ajustado"] = round(bayes, 3)
        a["puntaje"] = round(min(puntaje, 100), 1)
