# 🏖️ Agente de alojamientos

**Busca alojamientos en Airbnb por vos, con todos los filtros que quieras, y te los muestra ordenados y separados entre los que tienen reseñas y los que no.**

Le decís a dónde querés ir, las fechas, cuánta gente son, cuánto querés gastar y qué tiene que tener la casa (pileta, parrilla, wifi, cerca del mar…). El programa abre un navegador por su cuenta, recorre Airbnb página por página y te arma una lista con fotos, precios y un link directo a cada anuncio.

Es **gratis**, funciona en tu propia compu y no necesita cuentas ni registros.

![Resultados de una búsqueda](docs/img/resultados.png)

---

## ¿Qué puede hacer?

- 🔎 **Buscar en varios lugares a la vez.** Por ejemplo "Pinamar, Cariló y Villa Gesell", o una zona entera como "Costa Atlántica" o "Costa de Uruguay".
- 🌊 **"Me da igual qué playa, pero cerca del mar".** Calcula la distancia real de cada casa a la playa y descarta las que quedan lejos.
- 📍 **Buscar alrededor de una dirección**, por ejemplo a 1,5 km de "Av. Bunge 1000, Pinamar".
- 💰 **Precio por noche o total de la estadía.** Si tenés un presupuesto total para la semana, lo ponés así y listo.
- 🏠 **Filtros de la casa:** dormitorios, camas y baños mínimos, casa entera o habitación, y servicios (wifi, aire, pileta, parrilla, estacionamiento…). Si viajás con mascotas, sólo aparecen los que las aceptan.
- ⭐ **Separa lo reseñado de lo nuevo.** Una pestaña "Con reseñas" y otra "Sin reseñas / nuevos" (a veces ahí hay buenas oportunidades).
- 🏆 **Ordena con criterio.** Un 4,9 con 200 reseñas queda por encima de un 5,0 con 2.
- 📋 **Detalles de cada anuncio:** descripción, todos los servicios, calificaciones por categoría y reseñas recientes.
- 🗺️ **Mapa** con todos los resultados.
- 👉 **Un click y vas directo al anuncio en Airbnb**, con tus fechas y huéspedes ya cargados.

---

## Qué necesitás

- Una compu con **Windows 10 u 11** (también anda en Mac, ver más abajo).
- Internet.
- Alrededor de **1 GB libre** de espacio.

Nada más. Si no tenés Python (el lenguaje en el que está hecho), el instalador lo baja solo.

---

## Instalación (una sola vez, ~5 minutos)

### 1. Descargá el programa

Entrá a **[Releases](../../releases/latest)** (está a la derecha en la página del repositorio) y en *Assets* bajá **Source code (zip)**.

> También sirve el botón verde **Code → Download ZIP** de la página principal.

### 2. Descomprimilo

Click derecho sobre el ZIP → **Extraer todo…** → elegí una carpeta, por ejemplo *Documentos*.

> ⚠️ No lo abras desde adentro del ZIP sin extraerlo: así no funciona.

### 3. Instalá

Entrá a la carpeta y hacé **doble click en `instalar.bat`**.

- Si aparece un cartel azul que dice **"Windows protegió tu PC"**, tocá **Más información → Ejecutar de todas formas**. Aparece porque el archivo viene de internet y no está firmado, es normal.
- Si te pide permiso para instalar Python, aceptá.
- Va a tardar unos minutos (baja un navegador Chromium de ~150 MB). Cuando diga **"Listo!"**, cerrá la ventana.

Te queda un acceso directo **"Agente de alojamientos"** en el escritorio.

### 4. Abrilo

Doble click en el acceso directo (o en `iniciar.bat`). Se abre una ventana negra y, al toque, el programa en tu navegador.

> **Dejá la ventana negra abierta** mientras lo usás. Cuando termines, la cerrás y listo.

---

## Cómo usarlo

![Pantalla de inicio](docs/img/inicio.png)

A la izquierda está el formulario. Completás lo que te importe (todo es opcional salvo el lugar) y apretás **"Salir a buscar"**.

### 01 · ¿Dónde?

- **Lugares o direcciones:** uno por línea. Mejor si los escribís completos, por ejemplo *"Cariló, Buenos Aires, Argentina"*.
- **…o una zona entera:** grupos de lugares ya armados (Costa Atlántica, Pinamar y alrededores, Costa de Uruguay, sur de Brasil, Patagonia, Sierras de Córdoba).
- **Radio:** si pusiste una dirección, busca sólo a esa distancia alrededor.
- **Buscar sólo dentro de cada lugar** (dejalo activado): ubica cada lugar en el mapa, así Airbnb no te mezcla resultados de otras ciudades.

### 02 · ¿Cuándo y quiénes?

Fechas de llegada y salida y cantidad de personas. Con fechas, **sólo aparecen los alojamientos disponibles** esos días.

### 03 · Precio

Elegís si el número es **por noche** o el **total de la estadía**. Abajo te muestra la cuenta, por ejemplo *"1.150 USD en 7 noches ≈ 164 USD por noche"*. El total ya incluye las tarifas de Airbnb.

### 04 · La casa

Casa entera o habitación, tipo (casa, departamento…) y **mínimos** de dormitorios, camas y baños. Si ponés "2 dormitorios" entran las de 2 o más.

En **Servicios** marcás lo que sí o sí tiene que tener. Ojo: tiene que tener **todos** los que marques. Si marcás muchos, salen pocos resultados.

### 05 · Mar y playa

- **Como máximo a … metros** de una playa o de la costa. Por ejemplo 800 m.
- **Frente a la playa:** sólo los que Airbnb marca así (más estricto).

### 06 · Reseñas y extras

Rating mínimo, cantidad mínima de reseñas, si querés ver también los nuevos, y **palabras clave** (por ejemplo *"vista al mar, quincho"*).

### 07 · ¿Qué tan a fondo?

- **Páginas por lugar:** más páginas, más resultados (y más tiempo).
- **Exhaustivo:** Airbnb muestra como mucho ~270 resultados por búsqueda. Esto la divide para traer todo.
- **Entrar a cada anuncio:** trae descripción, servicios y reseñas de los mejores. Es más lento (~5 segundos por anuncio).

### Los resultados

Mientras busca ves el progreso, y los resultados van apareciendo solos.

| Pestaña | Qué muestra |
|---|---|
| **Con reseñas** | Los que tienen calificación, ordenados por puntaje |
| **Sin reseñas / nuevos** | Recién publicados o con muy pocas reseñas |
| **Todos** | Todo junto |
| **Descartados** | Los que no cumplieron tus filtros, con el motivo |

Arriba de las tarjetas podés **filtrar y ordenar** (más barato, mejor rating, más cerca del mar…) sin volver a buscar.

![Sin reseñas](docs/img/sin_resenas.png)

- **Click en la foto o el título** → abre el anuncio en Airbnb.
- **Detalles** → descripción, calificaciones, servicios y de qué hablan las reseñas.
- **Mapa** → todos los resultados sobre el mapa, con el área donde se buscó.

| Detalles | Mapa |
|---|---|
| ![Detalles](docs/img/detalle.png) | ![Mapa](docs/img/mapa.png) |

Todas tus búsquedas quedan guardadas abajo a la izquierda. Podés **Repetir** una o usarla **como base** para otra.

---

## Ejemplos

- **Vacaciones en familia:** zona *Pinamar y alrededores*, 10 al 17 de enero, 4 adultos, precio **total** hasta 1.200 USD, casa entera, 2 dormitorios, parrilla, a 800 m del mar.
- **Escapada barata:** *Mar del Plata*, un fin de semana, 2 adultos, hasta 60 USD por noche, rating mínimo 4,7.
- **Cerca de un lugar puntual:** *"Avenida Bunge 1000, Pinamar, Argentina"* con radio de 1,5 km.

---

## Preguntas frecuentes

**¿Cuánto tarda?**
Una ciudad entera, ~1 minuto. Una zona con varias ciudades, unos minutos. Si activás "Entrar a cada anuncio", se suman ~5 segundos por anuncio.

**Me salieron muy pocos resultados.**
Seguramente hay muchos filtros a la vez. Lo que más recorta: muchos servicios marcados (sobre todo pileta), precio bajo en temporada alta y "frente a la playa". Sacá alguno y repetí.

**¿La distancia al mar es exacta?**
Es una muy buena guía, pero Airbnb muestra la ubicación aproximada de muchos alojamientos, así que puede variar unos cientos de metros.

**Dice "Airbnb no respondió" o no trae nada.**
Puede ser internet, o que Airbnb se puso estricto por un rato. Esperá unos minutos y apretá **Repetir**. No hagas muchas búsquedas gigantes seguidas.

**Cerré la ventana negra y dejó de andar.**
Es normal: esa ventana es el programa. Volvé a abrir el acceso directo.

**¿Cómo actualizo a una versión nueva?**
Bajá el ZIP nuevo, extraelo, y copiá la carpeta `data` de la versión vieja a la nueva (ahí están tus búsquedas guardadas). Después corré `instalar.bat` en la nueva.

**¿Cómo lo desinstalo?**
Borrá la carpeta y el acceso directo del escritorio.

**¿Mis búsquedas las ve alguien más?**
No. Todo queda en tu compu, en la carpeta `data`.

---

## En Mac

1. Descargá y descomprimí igual que en Windows.
2. Si no tenés Python 3.10 o superior, instalalo desde [python.org](https://www.python.org/downloads/).
3. Abrí la **Terminal**, arrastrá la carpeta adentro después de escribir `cd ` (con espacio) y apretá Enter.
4. Corré `bash instalar.sh` (una sola vez) y después `bash iniciar.sh` cada vez que lo quieras usar.

---

## Aviso

Es una herramienta para **uso personal**, para ahorrar tiempo al buscar alojamiento. No está hecha ni avalada por Airbnb. Usala con moderación (no la uses para descargar Airbnb masivamente) y siempre confirmá precio, disponibilidad y condiciones en el anuncio antes de reservar.

¿Te interesa cómo funciona por dentro o usarlo por consola? Mirá la [documentación técnica](docs/TECNICO.md).
