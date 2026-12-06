# Documentación técnica

Para quien quiera usarlo por consola, entender cómo funciona o modificarlo. La guía de instalación y uso está en el [README](../README.md).

## Línea de comandos

En Mac/Linux reemplazá `.venv\Scripts\python` por `.venv/bin/python`.

```powershell
# Una ciudad, con fechas, precio y requisitos
.venv\Scripts\python -m airbnb_agente buscar --lugar "Pinamar, Buenos Aires" `
    --desde 2027-01-10 --hasta 2027-01-17 --adultos 4 --precio-max 150 --moneda USD `
    --tipo entero --dormitorios 2 --servicios wifi,parrilla --detalles

# Con precio total de la estadía (7 noches, hasta 1150 USD en total)
.venv\Scripts\python -m airbnb_agente buscar --lugar "Pinamar" --desde 2027-01-10 --hasta 2027-01-17 `
    --precio-max 1150 --precio-total

# "Me da igual qué playa, pero cerca del mar": zona entera + distancia máxima a la costa
.venv\Scripts\python -m airbnb_agente buscar --zona costa_atlantica --cerca-playa 500 `
    --desde 2027-01-10 --hasta 2027-01-17 --adultos 2 --precio-max 120

# Alrededor de una dirección
.venv\Scripts\python -m airbnb_agente buscar --lugar "Av. Bunge 1000, Pinamar" --radio-km 1.5

# Desde un archivo de configuración
.venv\Scripts\python -m airbnb_agente buscar --config config\ejemplo_busqueda.json

.venv\Scripts\python -m airbnb_agente opciones   # servicios, tipos y zonas disponibles
.venv\Scripts\python -m airbnb_agente listar     # búsquedas guardadas
```

Todo lo que ejecutás por consola también aparece en el frontend.

## Parámetros

| Campo (JSON) | Flag CLI | Qué hace |
|---|---|---|
| `lugares` | `--lugar` (repetible) | Ciudades, barrios o direcciones |
| `zona` | `--zona` | Grupo de lugares de `config/zonas.json` (ej. `costa_atlantica`) |
| `radio_km` | `--radio-km` | Busca en un radio alrededor de cada lugar (geocodificado con OSM) |
| `limitar_a_zona` | `--sin-limitar-zona` (lo apaga) | Por defecto ubica cada lugar en el mapa y busca sólo en su área |
| `checkin`, `checkout` | `--desde`, `--hasta` | Fechas; Airbnb sólo devuelve lo disponible |
| `adultos`, `ninos`, `bebes`, `mascotas` | igual | Huéspedes |
| `precio_min`, `precio_max`, `moneda` | `--precio-min`, `--precio-max`, `--moneda` | Precio por noche (por defecto) o total |
| `precio_tipo` | `--precio-total` | `noche` o `total` (total de la estadía con tarifas; requiere fechas) |
| `tipo_alojamiento` | `--tipo` | `cualquiera`, `entero`, `privado` |
| `tipos_propiedad` | `--propiedad` | `casa`, `departamento`, `casa_huespedes`, `hotel` |
| `dormitorios_min`, `camas_min`, `banos_min` | `--dormitorios`, `--camas`, `--banos` | Mínimos |
| `servicios` | `--servicios` | `wifi`, `pileta`, `aire_acondicionado`, `parrilla`, `estacionamiento`... (ver `opciones`) |
| `frente_playa`, `frente_agua` | `--frente-playa`, `--frente-agua` | Etiquetas oficiales de Airbnb |
| `cerca_playa_m` | `--cerca-playa` | Distancia máxima real a una playa o a la costa (OpenStreetMap) |
| `distancia_playa` | `--distancia-playa` | Calcula la distancia aunque no filtres por ella |
| `rating_min`, `resenas_min` | `--rating-min`, `--resenas-min` | Sólo afectan a los que tienen reseñas |
| `incluir_sin_resenas` | `--solo-con-resenas` (lo apaga) | Mostrar o no los nuevos o sin reseñas |
| `palabras_clave` | `--palabras` | Tiene que aparecer alguna (título, descripción, servicios) |
| `favorito_huespedes`, `reserva_inmediata`, `cancelacion_flexible` | `--favoritos`, etc. | Filtros de Airbnb |
| `paginas_max` | `--paginas` | 1 a 15 páginas por lugar (18 anuncios c/u) |
| `exhaustivo` | `--exhaustivo` | Parte por rangos de precio para pasar el tope de ~270 por búsqueda |
| `detalles`, `detalles_max` | `--detalles`, `--detalles-max` | Entra a cada anuncio (los mejores primero) |
| `mostrar_navegador` | `--ver-navegador` | Ver el Chromium mientras trabaja |

## Cómo funciona

0. **Ubicación**: cada lugar se ubica con OpenStreetMap y se busca en Airbnb por **área de mapa**,
   no por texto. Así Airbnb no puede confundir un pueblo con otra ciudad (le pasaba con "Cariló", que
   lo tomaba como Buenos Aires). Lo que igual caiga fuera de las áreas (+2 km) se descarta.
1. **Búsqueda**: arma la URL de Airbnb con tus filtros, abre la página en Chromium y lee el JSON
   que Airbnb embebe (`data-deferred-state-0`). No depende del HTML visual, así que es bastante
   robusto. Pagina con los cursores que trae la misma respuesta.
2. **Modo exhaustivo**: Airbnb nunca muestra más de 15 páginas. Si una búsqueda llega al tope, se
   divide en rangos de precio hasta que cada uno entre completo.
3. **Distancia a la playa**: baja de OpenStreetMap (Overpass) las playas y la línea de costa de la
   zona, y calcula la distancia de cada alojamiento al punto más cercano. Queda cacheado en `data/cache`.
4. **Detalles**: entra a los mejores N anuncios y lee descripción, servicios, calificaciones por
   categoría, anfitrión, normas y las reseñas más recientes.
5. **Puntaje**: rating bayesiano (un 5,0 con 2 reseñas pesa menos que un 4,9 con 200), más precio
   relativo, *Favorito entre huéspedes*, superanfitrión y cercanía al mar o a la dirección.
6. Todo queda en `data/busquedas/<fecha>-<nombre>/` (`parametros.json`, `progreso.json`, `resultado.json`).

## Límites y consejos

- Airbnb muestra la **ubicación aproximada** de muchos anuncios (puede variar unos cientos de metros).
  La distancia al mar es una muy buena guía, no una medición exacta.
- Hay pausas de 1,5 a 3,5 s entre páginas para no saturar Airbnb. Una búsqueda de 1 lugar × 15 páginas
  tarda ~1 minuto, y con `detalles` se suman ~4-5 s por anuncio.
- Si Airbnb cambia la estructura de su página, el parser busca las claves de forma recursiva. Si algo
  se rompe, `tests/` tiene fixtures reales para ajustar rápido (`.venv\Scripts\python -m pytest`).
- Es para uso personal. Respetá los términos de Airbnb y no lo uses para scrapeo masivo.

## Estructura

```
airbnb_agente/
  __main__.py     CLI (buscar, web, opciones, listar)
  modelos.py      Parámetros de búsqueda (validación)
  filtros.py      IDs de servicios / tipos / etiquetas de Airbnb
  urls.py         Construcción de URLs
  navegador.py    Chromium con Playwright (pausas, reintentos)
  parser.py       Lectura del JSON de Airbnb (búsqueda y anuncio)
  geo.py          OpenStreetMap: geocodificación y distancia a la playa
  ranking.py      Puntaje
  buscador.py     Orquestador
  almacen.py      Guardado y progreso
  web/            Servidor FastAPI + frontend (HTML/CSS/JS sin build)
config/
  zonas.json      Zonas predefinidas (agregá las tuyas)
  ejemplo_busqueda.json
tests/            Tests con fixtures reales
```
