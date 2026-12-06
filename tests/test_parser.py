"""Tests con fragmentos reales (recortados y anonimizados) de páginas de Airbnb."""

import json
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from airbnb_agente.buscador import _partir_rango, clasificar
from airbnb_agente.geo import _distancia, bbox_alrededor, haversine_m
from airbnb_agente.modelos import Busqueda
from airbnb_agente.parser import decodificar_id, extraer_busqueda, numero_es, parsear_detalle, parsear_resultado
from airbnb_agente.ranking import puntuar, rating_bayesiano
from airbnb_agente.urls import url_anuncio, url_busqueda

FIX = Path(__file__).parent / "fixtures"


def cargar(nombre):
    return json.loads((FIX / nombre).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- utilidades

@pytest.mark.parametrize("texto,esperado", [
    ("$ 1.169 USD", 1169.0),
    ("$ 967 USD", 967.0),
    ("$ 138,14 USD", 138.14),
    ("$ 1.234.567 ARS", 1234567.0),
    (None, None),
    ("sin número", None),
])
def test_numero_es(texto, esperado):
    assert numero_es(texto) == esperado


def test_decodificar_id():
    assert decodificar_id("RGVtYW5kU3RheUxpc3Rpbmc6MTU4NzE5NDQwMjgxNDg5MzQzMQ==") == "1587194402814893431"
    assert decodificar_id("12345") == "12345"
    assert decodificar_id(None) is None


# ---------------------------------------------------------------- búsqueda

def test_extraer_busqueda():
    crudos, cursores = extraer_busqueda(cargar("busqueda.json"))
    assert len(crudos) == 4
    assert len(cursores) == 3


def test_parsear_resultados():
    crudos, _ = extraer_busqueda(cargar("busqueda.json"))
    a = [parsear_resultado(c, noches=7) for c in crudos]

    assert a[0]["id"] == "1587194402814893431"
    assert a[0]["rating"] == 5.0 and a[0]["resenas"] == 13
    assert a[0]["estado_resenas"] == "con_resenas"
    assert a[0]["precio_total"] == 967
    assert a[0]["precio_noche"] == pytest.approx(138.14, abs=0.01)
    assert a[0]["favorito_huespedes"] is True
    assert a[0]["cancelacion_gratis"] is True
    assert a[0]["dormitorios"] == 1 and a[0]["camas"] == 2 and a[0]["banos"] == 1
    assert a[0]["lat"] == pytest.approx(-37.1049) and a[0]["fotos"]

    # sin rating visible (menos de 3 reseñas) y con descuento
    assert a[1]["estado_resenas"] == "sin_resenas"
    assert a[1]["rating"] is None
    assert a[1]["precio_total"] == 1169 and a[1]["precio_original"] == 1446

    assert a[2]["rating"] == pytest.approx(4.81) and a[2]["resenas"] == 27
    assert a[3]["estado_resenas"] == "nuevo"


# ---------------------------------------------------------------- detalle

def test_parsear_detalle():
    d = parsear_detalle(cargar("detalle.json"), [cargar("resenas.json")])
    assert "Relajate" in d["descripcion"]
    assert "<br" not in d["descripcion"]
    assert "Aire acondicionado" in d["servicios"]
    assert d["no_incluye"], "debería listar lo que no se ofrece"
    assert d["rating"] == 5 and d["resenas"] == 13
    assert {c["categoria"] for c in d["ratings_categoria"]} >= {"Limpieza", "Ubicación"}
    assert d["anfitrion"]["nombre"] == "Anfitrion"
    assert d["lat"] == pytest.approx(-37.1049)
    assert len(d["resenas_texto"]) == 2 and d["resenas_texto"][0]["rating"] == 5
    assert d["temas_resenas"][0]["tema"]
    assert d["fotos"]


def test_parsear_detalle_vacio():
    assert parsear_detalle({"niobeClientData": []}) == {}


# ---------------------------------------------------------------- parámetros y URLs

def test_busqueda_validaciones():
    with pytest.raises(ValueError):
        Busqueda()  # sin lugar ni zona
    with pytest.raises(ValueError):
        Busqueda(lugares=["Pinamar"], checkin=date(2027, 1, 10))  # falta checkout
    with pytest.raises(ValueError):
        Busqueda(lugares=["Pinamar"], servicios=["helipuerto"])
    with pytest.raises(ValueError):
        Busqueda(zona="no_existe")
    b = Busqueda(lugares=["Pinamar"], checkin=date(2027, 1, 10), checkout=date(2027, 1, 17))
    assert b.noches == 7


def test_zona_se_expande_sin_repetir():
    b = Busqueda(zona="pinamar_y_alrededores", lugares=["Pinamar, Buenos Aires, Argentina", "Mar Azul"])
    lugares = b.lugares_resueltos()
    assert lugares[0].startswith("Pinamar")
    assert sum(1 for l in lugares if l.lower().startswith("pinamar")) == 1
    assert lugares[-1] == "Mar Azul"


def test_url_busqueda():
    b = Busqueda(
        lugares=["Pinamar, Buenos Aires"], checkin=date(2027, 1, 10), checkout=date(2027, 1, 17),
        adultos=4, precio_max=150, dormitorios_min=2, servicios=["wifi", "pileta"],
        frente_playa=True, tipo_alojamiento="entero",
    )
    u = urlparse(url_busqueda(b, b.lugares[0], None, 150, cursor="abc"))
    q = parse_qs(u.query)
    assert u.path == "/s/Pinamar--Buenos-Aires/homes"
    assert q["checkin"] == ["2027-01-10"] and q["adults"] == ["4"]
    assert q["price_max"] == ["150"] and q["price_filter_input_type"] == ["0"]
    assert q["amenities[]"] == ["4", "7"]
    assert q["kg_and_tags[]"] == ["Tag:789"]
    assert q["room_types[]"] == ["Entire home/apt"]
    assert q["cursor"] == ["abc"]


def test_precio_total():
    with pytest.raises(ValueError):
        Busqueda(lugares=["X"], precio_max=1150, precio_tipo="total")  # sin fechas
    b = Busqueda(lugares=["X"], checkin=date(2027, 1, 10), checkout=date(2027, 1, 17),
                 precio_max=1150, precio_tipo="total")
    q = parse_qs(urlparse(url_busqueda(b, "X", None, 1150)).query)
    assert q["price_filter_input_type"] == ["2"] and q["price_filter_num_nights"] == ["7"]
    assert q["price_max"] == ["1150"]
    # compara contra el total real cuando Airbnb lo da para las mismas noches
    assert b.precio_comparable({"precio_total": 1100, "noches_precio": 7, "precio_noche": 157.14}) == 1100
    assert b.precio_comparable({"precio_total": 150, "noches_precio": 1, "precio_noche": 150}) == 1050
    assert Busqueda(lugares=["X"]).precio_comparable({"precio_noche": 90}) == 90
    assert _partir_rango(None, None, "USD", noches=7) == [(None, 2800), (2800, None)]


def test_url_busqueda_con_bbox():
    b = Busqueda(lugares=["X"])
    q = parse_qs(urlparse(url_busqueda(b, "X", bbox=(-37.2, -57.0, -37.0, -56.8))).query)
    assert q["search_by_map"] == ["true"] and q["sw_lat"] == ["-37.200000"]


def test_url_anuncio():
    b = Busqueda(lugares=["X"], checkin=date(2027, 1, 10), checkout=date(2027, 1, 17), adultos=3)
    u = url_anuncio(b, "123")
    assert u.startswith("https://www.airbnb.com.ar/rooms/123?")
    assert "check_in=2027-01-10" in u and "adults=3" in u


# ---------------------------------------------------------------- lógica

def test_partir_rango():
    assert _partir_rango(None, None, "USD") == [(None, 400), (400, None)]
    assert _partir_rango(400, None, "USD") == [(400, 800), (800, None)]
    assert _partir_rango(100, 200, "USD") == [(100, 150), (150, 200)]
    assert _partir_rango(100, 101, "USD") is None


def test_clasificar():
    assert clasificar({"rating": 4.9, "resenas": 10}) == "con_resenas"
    assert clasificar({"rating": None, "resenas": 0, "estado_resenas": "nuevo"}) == "nuevo"
    assert clasificar({"rating": None, "resenas": 2, "estado_resenas": "sin_resenas"}) == "sin_resenas"


def test_ranking_prefiere_muchas_resenas():
    assert rating_bayesiano(4.9, 200) > rating_bayesiano(5.0, 2)
    b = Busqueda(lugares=["X"])
    a = [{"rating": 4.95, "resenas": 150, "precio_noche": 100}, {"rating": 5.0, "resenas": 1, "precio_noche": 100}]
    puntuar(a, b)
    assert a[0]["puntaje"] > a[1]["puntaje"]


def test_areas():
    from airbnb_agente.geo import ajustar_area, dentro_de

    carilo = (-37.18, -56.92, -37.14, -56.88)  # ~4x3.5 km
    area = ajustar_area(carilo)
    assert area[0] < carilo[0] and area[2] > carilo[2]  # se agranda con margen
    assert dentro_de(-37.16, -56.90, area)
    assert not dentro_de(-34.58, -58.42, area, margen_km=2)  # Palermo, CABA
    # un punto chiquito se lleva al mínimo de 4 km
    s, w, n, e = ajustar_area((-37.1, -56.9, -37.1, -56.9), margen_km=0)
    assert (n - s) * 111.32 == pytest.approx(4, rel=0.01)
    # zoom del mapa acorde al área
    b = Busqueda(lugares=["X"])
    q = parse_qs(urlparse(url_busqueda(b, "X", bbox=area)).query)
    assert 12 <= int(q["zoom_level"][0]) <= 14


def test_geo():
    assert haversine_m(-37.1, -56.85, -37.1, -56.85) == 0
    assert 1100 < haversine_m(-37.1, -56.85, -37.11, -56.85) < 1120
    s, w, n, e = bbox_alrededor(-37.1, -56.85, 1)
    assert n - s == pytest.approx(2 / 111.32)
    # costa recta norte-sur en lng -56.84; un punto ~880 m al oeste
    lineas = [("costa", "", [(-37.2, -56.84), (-37.0, -56.84)])]
    d, tipo, _ = _distancia(-37.1, -56.85, lineas)
    assert tipo == "costa" and 850 < d < 900
