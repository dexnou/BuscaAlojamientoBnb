"""Parámetros de una búsqueda. Es lo mismo que se escribe en un JSON de config
o que manda el formulario del frontend."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from .filtros import ETIQUETAS, SERVICIOS, TIPOS_PROPIEDAD

RAIZ = Path(__file__).resolve().parent.parent
ARCHIVO_ZONAS = RAIZ / "config" / "zonas.json"


def cargar_zonas() -> dict:
    if ARCHIVO_ZONAS.exists():
        return json.loads(ARCHIVO_ZONAS.read_text(encoding="utf-8"))
    return {}


class Busqueda(BaseModel):
    nombre: str | None = Field(None, description="Nombre libre para identificar la búsqueda")

    # ¿Dónde?
    lugares: list[str] = Field(default_factory=list, description="Ciudades, barrios o direcciones")
    zona: str | None = Field(None, description="Zona predefinida de config/zonas.json")
    radio_km: float | None = Field(
        None, gt=0, le=50,
        description="Si se da, cada lugar se geocodifica y se busca en ese radio alrededor",
    )
    limitar_a_zona: bool = Field(
        True,
        description="Ubica cada lugar en el mapa y busca sólo dentro de su área "
        "(evita que Airbnb confunda el lugar con otro)",
    )

    # ¿Cuándo y quiénes?
    checkin: date | None = None
    checkout: date | None = None
    adultos: int = Field(2, ge=1, le=16)
    ninos: int = Field(0, ge=0, le=15)
    bebes: int = Field(0, ge=0, le=5)
    mascotas: int = Field(0, ge=0, le=5)

    # Precio: por noche o total de la estadía (según precio_tipo)
    precio_min: float | None = Field(None, ge=0)
    precio_max: float | None = Field(None, ge=0)
    precio_tipo: Literal["noche", "total"] = "noche"
    moneda: str = "USD"

    # La casa
    tipo_alojamiento: Literal["cualquiera", "entero", "privado"] = "cualquiera"
    tipos_propiedad: list[str] = Field(default_factory=list)
    dormitorios_min: int | None = Field(None, ge=0, le=20)
    camas_min: int | None = Field(None, ge=0, le=30)
    banos_min: int | None = Field(None, ge=0, le=20)
    servicios: list[str] = Field(default_factory=list)
    frente_playa: bool = False
    frente_agua: bool = False
    favorito_huespedes: bool = False
    reserva_inmediata: bool = False
    cancelacion_flexible: bool = False

    # Filtros propios (se aplican después de scrapear)
    cerca_playa_m: int | None = Field(
        None, gt=0, description="Distancia máxima a una playa o a la costa, en metros"
    )
    distancia_playa: bool = Field(
        False, description="Calcular la distancia a la playa aunque no se filtre por ella"
    )
    palabras_clave: list[str] = Field(default_factory=list)
    rating_min: float | None = Field(None, ge=0, le=5)
    resenas_min: int | None = Field(None, ge=0)
    incluir_sin_resenas: bool = True

    # Cuánto buscar
    paginas_max: int = Field(15, ge=1, le=15, description="Páginas por lugar (18 resultados c/u)")
    exhaustivo: bool = Field(
        False, description="Parte por rangos de precio para superar el tope de ~270 resultados"
    )
    detalles: bool = Field(False, description="Entra a cada anuncio: descripción, servicios, reseñas")
    detalles_max: int = Field(40, ge=1, le=500)

    # Técnicos
    dominio: str = "www.airbnb.com.ar"
    mostrar_navegador: bool = False

    @field_validator("moneda")
    @classmethod
    def _moneda(cls, v: str) -> str:
        return v.upper().strip()

    @field_validator("servicios")
    @classmethod
    def _servicios(cls, v: list[str]) -> list[str]:
        malos = [s for s in v if s not in SERVICIOS]
        if malos:
            raise ValueError(f"Servicios desconocidos: {malos}. Válidos: {sorted(SERVICIOS)}")
        return v

    @field_validator("tipos_propiedad")
    @classmethod
    def _tipos(cls, v: list[str]) -> list[str]:
        malos = [s for s in v if s not in TIPOS_PROPIEDAD]
        if malos:
            raise ValueError(f"Tipos desconocidos: {malos}. Válidos: {sorted(TIPOS_PROPIEDAD)}")
        return v

    @field_validator("lugares", "palabras_clave")
    @classmethod
    def _limpiar(cls, v: list[str]) -> list[str]:
        return [s.strip() for s in v if s and s.strip()]

    @model_validator(mode="after")
    def _coherencia(self) -> "Busqueda":
        if self.zona:
            zonas = cargar_zonas()
            if self.zona not in zonas:
                raise ValueError(f"Zona '{self.zona}' no existe. Disponibles: {sorted(zonas)}")
        if not self.lugares and not self.zona:
            raise ValueError("Indicá al menos un lugar o una zona")
        if (self.checkin is None) != (self.checkout is None):
            raise ValueError("Poné las dos fechas (checkin y checkout) o ninguna")
        if self.checkin and self.checkout and self.checkout <= self.checkin:
            raise ValueError("checkout tiene que ser posterior a checkin")
        if self.precio_min is not None and self.precio_max is not None and self.precio_min > self.precio_max:
            raise ValueError("precio_min es mayor que precio_max")
        if self.precio_tipo == "total" and not self.checkin:
            raise ValueError("Para buscar por precio total de la estadía necesito las fechas")
        return self

    # --- utilidades -------------------------------------------------------

    @property
    def noches(self) -> int | None:
        if self.checkin and self.checkout:
            return (self.checkout - self.checkin).days
        return None

    @property
    def precio_es_total(self) -> bool:
        return self.precio_tipo == "total" and bool(self.noches)

    def precio_comparable(self, a: dict) -> float | None:
        """Precio de un anuncio en la misma unidad que precio_min/precio_max."""
        if self.precio_es_total:
            if a.get("precio_total") is not None and a.get("noches_precio") == self.noches:
                return a["precio_total"]
            return a["precio_noche"] * self.noches if a.get("precio_noche") is not None else None
        return a.get("precio_noche")

    @property
    def huespedes(self) -> int:
        return self.adultos + self.ninos

    def lugares_resueltos(self) -> list[str]:
        """Lugares explícitos + los de la zona, sin repetir."""
        salida: list[str] = []
        if self.zona:
            salida.extend(cargar_zonas()[self.zona]["lugares"])
        salida.extend(self.lugares)
        vistos, unicos = set(), []
        for lugar in salida:
            k = lugar.lower()
            if k not in vistos:
                vistos.add(k)
                unicos.append(lugar)
        return unicos

    def titulo(self) -> str:
        if self.nombre:
            return self.nombre
        partes = [self.zona] if self.zona else []
        partes += self.lugares[:3]
        t = " + ".join(p for p in partes if p)
        if self.checkin:
            t += f" ({self.checkin:%d/%m}–{self.checkout:%d/%m})"
        return t


__all__ = ["Busqueda", "cargar_zonas", "ETIQUETAS", "RAIZ"]
